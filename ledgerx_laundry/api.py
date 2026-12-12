import json

import frappe
from frappe import _
from frappe.utils import flt

from ledgerx_laundry.engine.orders import invoice_lines
from ledgerx_laundry.service import move_pieces
from ledgerx_laundry.utils.links import customer_name_from_crm, raven_channel_name
from ledgerx_laundry.utils.roles import COUNTER, MANAGERS, PLANT, has_any


def _need(roles):
	if not has_any(roles):
		frappe.throw(_("You do not have permission for this"), frappe.PermissionError)


def _tags(v):
	v = json.loads(v) if isinstance(v, str) else v
	return [str(t).strip() for t in (v or []) if str(t).strip()]


@frappe.whitelist(methods=["POST"])
def move_pieces_api(order, tags, to_stage, note=None):
	_need(PLANT + ("Laundry Cashier",))
	frappe.has_permission("Laundry Order", "read", order, throw=True)
	frappe.db.get_value("Laundry Order", order, "name", for_update=True)
	return move_pieces(order, _tags(tags), to_stage, note=note)


@frappe.whitelist(methods=["POST"])
def scan_tag(tag, to_stage, note=None):
	"""A tag is 'ORDER-NN': find its order and move that one piece."""
	_need(PLANT + ("Laundry Cashier",))
	tag = (tag or "").strip()
	order = frappe.db.get_value("Laundry Order Item", {"tag": tag, "parenttype": "Laundry Order"}, "parent")
	if not order:
		frappe.throw(_("No piece has the tag {0}").format(tag))
	frappe.has_permission("Laundry Order", "read", order, throw=True)
	frappe.db.get_value("Laundry Order", order, "name", for_update=True)
	res = move_pieces(order, [tag], to_stage, note=note)
	if not res["moved"]:
		frappe.throw(_("Piece {0} is already in that stage").format(tag))
	return res


def _backlink(field, value):
	return {field: value} if frappe.get_meta("Sales Invoice").has_field(field) else {}


def _settings_item(field, label):
	item = frappe.db.get_single_value("Laundry Settings", field)
	if not item:
		frappe.throw(_("Set {0} in Laundry Settings first").format(_(label)))
	return item


@frappe.whitelist(methods=["POST"])
def create_invoice(order):
	"""One draft Sales Invoice per order; never twice."""
	_need(COUNTER)
	frappe.has_permission("Laundry Order", "write", order, throw=True)
	doc = frappe.get_doc("Laundry Order", order, for_update=True)
	if doc.cancelled:
		frappe.throw(_("Order {0} is cancelled").format(order))
	if doc.sales_invoice:
		frappe.throw(_("Order {0} already has an invoice").format(order))
	rows = []
	for r in doc.items:
		item = frappe.db.get_value("Laundry Service", r.service, "item")
		rows.append({"from_package": r.from_package, "item": item, "method": r.pricing_method, "qty": flt(r.qty), "kilos": flt(r.kilos),
		             "area": flt(r.area), "rate": flt(r.rate), "tags": [r.tag]})
	try:
		lines = invoice_lines(rows)
	except ValueError as e:
		frappe.throw(_(str(e)))
	if doc.express and flt(doc.express_amount):
		lines.append({"item_code": _settings_item("express_item", "Express Item"), "qty": 1, "rate": flt(doc.express_amount), "description": _("Express surcharge")})
	if flt(doc.delivery_fee):
		lines.append({"item_code": _settings_item("delivery_item", "Delivery Item"), "qty": 1, "rate": flt(doc.delivery_fee), "description": _("Delivery fee")})
	if not lines:
		frappe.throw(_("Nothing to invoice: every piece is paid from a package"))
	inv = frappe.get_doc({"doctype": "Sales Invoice", "customer": doc.customer, "company": doc.company, "posting_date": frappe.utils.today(),
	                      "discount_amount": flt(doc.discount), "items": lines, "remarks": doc.name,
	                      **_backlink("laundry_order", doc.name)})
	inv.insert(ignore_permissions=True)  # the role and the order permission were checked above
	doc.db_set("sales_invoice", inv.name)
	return {"invoice": inv.name}


@frappe.whitelist(methods=["POST"])
def invoice_package(customer_package):
	"""A draft invoice for a sold package, once."""
	_need(COUNTER)
	frappe.has_permission("Laundry Customer Package", "write", customer_package, throw=True)
	p = frappe.get_doc("Laundry Customer Package", customer_package, for_update=True)
	if p.sales_invoice:
		frappe.throw(_("This package already has an invoice"))
	company = frappe.db.get_single_value("Laundry Settings", "company")
	if not company:
		frappe.throw(_("Set the company in Laundry Settings first"))
	inv = frappe.get_doc({"doctype": "Sales Invoice", "customer": p.customer, "company": company, "posting_date": frappe.utils.today(),
	                      "items": [{"item_code": _settings_item("package_item", "Package Item"), "qty": 1, "rate": flt(p.price), "description": p.package}],
	                      **_backlink("laundry_customer_package", p.name)})
	inv.insert(ignore_permissions=True)
	p.db_set("sales_invoice", inv.name)
	return {"invoice": inv.name}


@frappe.whitelist(methods=["POST"])
def cancel_order(order):
	"""Cancel an order that has not left the shop; pieces taken from a package go back."""
	_need(COUNTER)
	frappe.has_permission("Laundry Order", "write", order, throw=True)
	doc = frappe.get_doc("Laundry Order", order, for_update=True)
	if doc.cancelled:
		return {"order": order}
	if any(r.stage == "Delivered" for r in doc.items):
		frappe.throw(_("Delivered pieces cannot be cancelled"))
	if doc.sales_invoice and frappe.db.get_value("Sales Invoice", doc.sales_invoice, "docstatus") == 1:
		frappe.throw(_("Cancel the submitted invoice first"))
	if doc.sales_invoice and frappe.db.get_value("Sales Invoice", doc.sales_invoice, "docstatus") == 0:
		draft = doc.sales_invoice
		doc.db_set("sales_invoice", None)
		doc.sales_invoice = None
		frappe.delete_doc("Sales Invoice", draft, ignore_permissions=True)  # a cancelled order leaves no draft to bill
	doc.flags.cancelling = True
	doc.cancelled = 1  # the order's own save gives package pieces back
	doc.save()
	return {"order": order}


@frappe.whitelist(methods=["POST"])
def customer_from_crm(deal):
	"""The customer for a CRM deal, created once if it does not exist yet. The order itself is still filled in by hand."""
	_need(COUNTER)
	if "crm" not in frappe.get_installed_apps() or not frappe.db.exists("DocType", "CRM Deal"):
		frappe.throw(_("Frappe CRM is not installed"))
	frappe.has_permission("CRM Deal", "read", deal, throw=True)
	row = frappe.db.get_value("CRM Deal", deal, ["organization", "lead_name", "first_name", "last_name"], as_dict=True) or {}
	name = customer_name_from_crm(row)
	if not name:
		frappe.throw(_("The CRM deal has no organization or contact name to create a customer from"))
	customer = frappe.db.get_value("Customer", {"customer_name": name})
	if customer:
		return {"customer": customer, "created": 0}
	frappe.has_permission("Customer", "create", throw=True)
	return {"customer": frappe.get_doc({"doctype": "Customer", "customer_name": name, "customer_type": "Company"}).insert().name, "created": 1}


@frappe.whitelist(methods=["POST"])
def open_order_chat(order):
	"""A private Raven room for the order (created once); only people who can open the order are added."""
	if "raven" not in frappe.get_installed_apps():
		frappe.throw(_("Raven is not installed"))
	frappe.has_permission("Laundry Order", "read", order, throw=True)
	doc = frappe.get_doc("Laundry Order", order)
	channel = frappe.db.get_value("Raven Channel", {"linked_doctype": "Laundry Order", "linked_document": order})
	if not channel:
		workspace = frappe.db.get_value("Raven Workspace", {}, "name") if frappe.db.exists("DocType", "Raven Workspace") else None
		ch = frappe.get_doc({"doctype": "Raven Channel", "channel_name": raven_channel_name(order), "type": "Private", "channel_description": doc.customer_name,
		                     "linked_doctype": "Laundry Order", "linked_document": order, "workspace": workspace})
		ch.insert(ignore_permissions=True)
		channel = ch.name
	for user in {doc.owner, frappe.session.user} - {None}:
		if not frappe.db.get_value("User", user, "enabled") or not frappe.has_permission("Laundry Order", "read", order, user=user):
			continue
		if not frappe.db.exists("Raven Channel Member", {"channel_id": channel, "user_id": user}):
			frappe.get_doc({"doctype": "Raven Channel Member", "channel_id": channel, "user_id": user}).insert(ignore_permissions=True)
	return {"channel": channel, "workspace": frappe.db.get_value("Raven Channel", channel, "workspace")}
