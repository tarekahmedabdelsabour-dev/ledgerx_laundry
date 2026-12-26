"""Customer and staff portal endpoints for /laundry and /laundry-staff.

Every endpoint is POST only and expects a logged-in website session. Customers only
touch the orders of the Customer record they are linked to; staff only touch the
trips the existing Laundry Trip permission hooks allow them to see. Handover codes
are generated and checked here; they are never sent to a staff endpoint.
"""
import json
import os
import time

import frappe
from frappe import _
from frappe.utils import cint, flt, now_datetime

from ledgerx_laundry.engine import handovers
from ledgerx_laundry.engine import portal as rules
from ledgerx_laundry.utils.roles import MANAGERS, has_any

CODE_FIELD = {"Pickup": "pickup_code", "Delivery": "delivery_code"}
# wrong-code counter and lock, kept on the order (it is the order's code being guessed) in the database,
# so a cache flush or a re-planned stop never gives the guesser a clean slate
LOCK_FIELDS = {
	"Pickup": ("pickup_failures", "pickup_locked_until"),
	"Delivery": ("delivery_failures", "delivery_locked_until"),
}

BLOCK_MESSAGES = {
	"already_closed": "This stop is already closed",
	"cancelled": "Order {0} is cancelled",
	"already_picked": "This order has already been picked up",
	"closed": "This order is closed",
	"already_delivered": "This order has already been delivered",
	"not_ready": "The pieces of order {0} are not ready yet",
	"unknown_kind": "Unknown stop type",
}


# --------------------------------------------------------------------------- shared helpers


def _settings():
	return frappe.get_cached_doc("Laundry Settings")


def _brand(settings):
	return (settings.portal_brand_name or "").strip() or "LedgerX Laundry"


def _currency(settings):
	if not settings.company:
		return None
	return frappe.get_cached_value("Company", settings.company, "default_currency")


def _logged_in():
	user = frappe.session.user
	if not user or user == "Guest":
		frappe.throw(_("Please log in to continue"), frappe.PermissionError)
	return user


def _flag(settings, field, default=1):
	"""An unticked check is 0, a ticked one 1; a field an old saved Settings record never stored keeps its default."""
	value = settings.get(field)
	return default if value is None else cint(value)


def _portal_ready():
	settings = _settings()
	if not _flag(settings, "portal_enabled"):
		frappe.throw(_("The customer portal is switched off"), frappe.PermissionError)
	return settings


def _value_error(error):
	"""Engine errors are plain English keys; the Arabic CSV translates them at runtime."""
	frappe.throw(_(str(error)))


def _dt(value):
	if not value:
		return None
	if hasattr(value, "strftime"):
		return value.strftime("%Y-%m-%d %H:%M")
	return str(value)[:16]


def _date(value):
	if not value:
		return None
	if hasattr(value, "strftime"):
		return value.strftime("%Y-%m-%d")
	return str(value)[:10]


def _lines(value):
	if isinstance(value, str):
		try:
			value = json.loads(value)
		except (TypeError, ValueError):
			value = []
	return value if isinstance(value, list) else []


# --------------------------------------------------------------------------- customer identity


def _portal_user_customers(user):
	"""Active customers that list this website user in their Portal Users table."""
	parents = frappe.get_all(
		"Portal User",
		filters={"user": user, "parenttype": "Customer"},
		pluck="parent",
		order_by="creation asc",
		limit=20,
	)
	return [
		name for name in parents
		if frappe.db.exists("Customer", name) and not cint(frappe.db.get_value("Customer", name, "disabled"))
	]


def _contact_customers(user):
	"""Fallback for customers linked through a Contact (Contact.user or Contact Email)."""
	contact = frappe.db.get_value("Contact", {"user": user}, "name")
	if not contact:
		contact = frappe.db.get_value("Contact Email", {"email_id": user, "parenttype": "Contact"}, "parent")
	if not contact:
		return []
	names = frappe.get_all(
		"Dynamic Link",
		filters={"parenttype": "Contact", "parent": contact, "link_doctype": "Customer"},
		pluck="link_name",
		order_by="creation asc",
		limit=20,
	)
	return [
		name for name in names
		if frappe.db.exists("Customer", name) and not cint(frappe.db.get_value("Customer", name, "disabled"))
	]


def _linked_customers(user):
	"""Every Customer this website user is linked to, disabled ones included."""
	names = []
	parents = frappe.get_all(
		"Portal User", filters={"user": user, "parenttype": "Customer"}, pluck="parent", limit=20,
	)
	names.extend(n for n in parents if frappe.db.exists("Customer", n))
	contact = frappe.db.get_value("Contact", {"user": user}, "name") or frappe.db.get_value(
		"Contact Email", {"email_id": user, "parenttype": "Contact"}, "parent",
	)
	if contact:
		links = frappe.get_all(
			"Dynamic Link",
			filters={"parenttype": "Contact", "parent": contact, "link_doctype": "Customer"},
			pluck="link_name", limit=20,
		)
		names.extend(n for n in links if frappe.db.exists("Customer", n))
	return names


def _customer_names(user):
	"""Every active customer this website user is linked to, portal user table first."""
	seen = []
	for name in _portal_user_customers(user) + _contact_customers(user):
		if name not in seen:
			seen.append(name)
	return seen


def _customer_for(user):
	names = _customer_names(user)
	return names[0] if names else None


def _first_leaf(doctype):
	rows = frappe.get_all(doctype, filters={"is_group": 0}, pluck="name", order_by="lft asc", limit=1)
	return rows[0] if rows else None


def _unique_customer_name(base):
	base = rules.clean_text(base, 120) or "Customer"
	if not frappe.db.exists("Customer", {"customer_name": base}):
		return base
	for n in range(2, 100):
		candidate = f"{base} {n}"
		if not frappe.db.exists("Customer", {"customer_name": candidate}):
			return candidate
	return f"{base} {frappe.generate_hash(length=6)}"


def _display_name(user):
	row = frappe.db.get_value("User", user, ["full_name", "first_name", "last_name"], as_dict=True) or {}
	name = rules.clean_text(row.get("full_name"), 120)
	if not name:
		parts = [row.get("first_name"), row.get("last_name")]
		name = rules.clean_text(" ".join(p for p in parts if p), 120)
	return name or rules.clean_text(str(user).split("@")[0], 120) or "Customer"


def _ensure_customer(user):
	"""The Customer record for this website user; creates one once when enabled in Laundry Settings."""
	customer = _customer_for(user)
	if customer:
		return customer
	settings = _settings()
	if not _flag(settings, "portal_auto_create_customer"):
		return None
	# only self-service website accounts are created automatically; desk users stay out
	if frappe.db.get_value("User", user, "user_type") != "Website User":
		return None
	if _linked_customers(user):
		return None  # the account already has a Customer that is switched off: never hand out a fresh clean one
	with frappe.db.advisory_lock("ledgerx_laundry_portal_customer", timeout=10):
		customer = _customer_for(user)
		if customer:
			return customer
		if _linked_customers(user):
			return None
		row = {
			"doctype": "Customer",
			"customer_name": _unique_customer_name(_display_name(user)),
			"customer_type": "Individual",
			"portal_users": [{"user": user}],
		}
		group = frappe.db.get_single_value("Selling Settings", "customer_group") or _first_leaf("Customer Group")
		if group:
			row["customer_group"] = group
		territory = frappe.db.get_single_value("Selling Settings", "territory") or _first_leaf("Territory")
		if territory:
			row["territory"] = territory
		doc = frappe.get_doc(row)
		doc.insert(ignore_permissions=True)
		frappe.db.commit()  # while the lock is held, so a parallel request sees this customer instead of creating a second one
		return doc.name


def _profile(user, customer, settings):
	info = frappe.db.get_value("User", user, ["full_name", "email", "phone", "mobile_no"], as_dict=True) or {}
	phone = info.get("mobile_no") or info.get("phone") or ""
	if customer and not phone:
		phone = frappe.db.get_value("Customer", customer, "mobile_no") or ""
	return {
		"user": user,
		"full_name": info.get("full_name") or user,
		"email": info.get("email") or user,
		"phone": phone,
		"customer": customer,
		"customer_name": frappe.db.get_value("Customer", customer, "customer_name") if customer else None,
		"brand": _brand(settings),
		"currency": _currency(settings),
		"delivery_fee": flt(settings.portal_delivery_fee or 0),
		"fulfillments": list(rules.FULFILLMENTS),
	}


def _service_rows():
	return frappe.get_all(
		"Laundry Service",
		filters={"enabled": 1},
		fields=["name", "service_name", "category", "pricing_method", "rate"],
		order_by="category asc, service_name asc",
	)


def _service_list():
	return [
		{
			"name": r.name,
			"label": r.service_name or r.name,
			"category": r.category,
			"method": r.pricing_method,
			"rate": flt(r.rate),
		}
		for r in _service_rows() if r.name
	]


def _services_map():
	return {
		r.name: {
			"pricing_method": r.pricing_method,
			"rate": flt(r.rate),
			"category": r.category,
			"enabled": 1,
		}
		for r in _service_rows() if r.name
	}


def _quote(settings, fulfillment, lines):
	try:
		return rules.quote(
			_lines(lines),
			_services_map(),
			str(fulfillment or "").strip(),
			flt(settings.portal_delivery_fee or 0),
		)
	except ValueError as e:
		_value_error(e)


# --------------------------------------------------------------------------- customer endpoints


@frappe.whitelist(methods=["POST"])
def portal_profile():
	settings = _portal_ready()
	user = _logged_in()
	customer = _ensure_customer(user)
	return _profile(user, customer, settings)


@frappe.whitelist(methods=["POST"])
def portal_services():
	settings = _portal_ready()
	_logged_in()
	return {
		"services": _service_list(),
		"brand": _brand(settings),
		"currency": _currency(settings),
		"delivery_fee": flt(settings.portal_delivery_fee or 0),
		"fulfillments": list(rules.FULFILLMENTS),
	}


@frappe.whitelist(methods=["POST"])
def portal_quote(fulfillment=None, lines=None):
	settings = _portal_ready()
	_logged_in()
	return _quote(settings, fulfillment, lines)


@frappe.whitelist(methods=["POST"])
def portal_create_order(fulfillment=None, contact_phone=None, lines=None, pickup_address=None,
                        delivery_address=None, note=None):
	settings = _portal_ready()
	user = _logged_in()
	customer = _ensure_customer(user)
	if not customer:
		frappe.throw(_("Your account is not linked to a customer yet. Please contact the branch."))
	company = settings.company
	if not company:
		frappe.throw(_("Set the company in Laundry Settings first"))
	fulfillment = str(fulfillment or "").strip()
	try:
		if fulfillment not in rules.FULFILLMENTS:
			raise ValueError("Choose how you will hand over the pieces")
		q = rules.quote(
			_lines(lines),
			_services_map(),
			fulfillment,
			flt(settings.portal_delivery_fee or 0),
		)
		phone = rules.clean_phone(contact_phone)
		home = rules.is_home(fulfillment)
		pickup = rules.clean_text(pickup_address, 500) if home else ""
		delivery = rules.clean_text(delivery_address, 500) if home else ""
		if home and len(pickup) < 5:
			raise ValueError("Enter the pickup address")
		if home and len(delivery) < 5:
			raise ValueError("Enter the delivery address")
	except ValueError as e:
		_value_error(e)
	doc = frappe.get_doc({
		"doctype": "Laundry Order",
		"customer": customer,
		"customer_name": frappe.db.get_value("Customer", customer, "customer_name") or customer,
		"company": company,
		"contact_phone": phone,
		"source": rules.source_for(fulfillment),
		"fulfillment": fulfillment,
		"pickup_address": pickup or None,
		"delivery_address": delivery or None,
		"delivery_fee": q["delivery_fee"],
		"customer_note": rules.clean_text(note, 500) or None,
		"items": [
			{
				"service": r["service"],
				"description": r.get("description"),
				"qty": r["qty"],
				"kilos": r.get("kilos"),
				"length": r.get("length"),
				"width": r.get("width"),
				"rate": r["rate"],
				"from_package": 0,
			}
			for r in q["rows"]
		],
	})
	doc.flags.portal_order = True  # the order controller marks the channel Portal from this flag
	doc.insert(ignore_permissions=True)
	return _order_detail(doc, reveal=True)


@frappe.whitelist(methods=["POST"])
def portal_orders():
	settings = _portal_ready()
	user = _logged_in()
	customers = _customer_names(user)
	if not customers:
		customers = [c for c in [_ensure_customer(user)] if c]
	if not customers:
		return {"orders": [], "customer": None, "customer_name": None, "brand": _brand(settings)}
	rows = frappe.get_all(
		"Laundry Order",
		filters={"customer": ["in", customers]},
		fields=[
			"name", "status", "cancelled", "channel", "fulfillment", "received_on", "promised_on",
			"ready_on", "delivered_on", "picked_up_on", "total", "sales_invoice",
		],
		order_by="creation desc",
		limit=100,
	)
	names = [r.name for r in rows]
	stages_by_order = {}
	if names:
		for item in frappe.get_all(
			"Laundry Order Item",
			filters={"parenttype": "Laundry Order", "parent": ["in", names]},
			fields=["parent", "stage"],
			limit=100000,
		):
			stages_by_order.setdefault(item.parent, []).append(item.stage)
	orders = []
	for r in rows:
		stages = stages_by_order.get(r.name, [])
		orders.append({
			"order": r.name,
			"status": r.status,
			"cancelled": bool(r.cancelled),
			"channel": r.channel,
			"fulfillment": r.fulfillment,
			"received_on": _dt(r.received_on),
			"promised_on": _dt(r.promised_on),
			"ready_on": _dt(r.ready_on),
			"delivered_on": _dt(r.delivered_on),
			"total": flt(r.total),
			"pieces": len(stages),
			"pieces_delivered": sum(1 for s in stages if s == "Delivered"),
			"can_cancel": rules.can_cancel(
				r.channel, bool(r.cancelled), bool(r.sales_invoice), stages, bool(r.picked_up_on)
			),
		})
	customer = customers[0]
	return {
		"orders": orders,
		"customer": customer,
		"customer_name": frappe.db.get_value("Customer", customer, "customer_name"),
		"brand": _brand(settings),
	}


def _own_order(order, customers):
	"""The order name if it exists and belongs to one of these customers, otherwise a clear error."""
	order = str(order or "").strip()
	owner = frappe.db.get_value("Laundry Order", order, "customer") if order else None
	if not owner or owner not in customers:
		frappe.throw(_("Order {0} was not found").format(order))  # the same answer, so order numbers cannot be probed
	return order


@frappe.whitelist(methods=["POST"])
def portal_order(order=None):
	_portal_ready()
	user = _logged_in()
	order = _own_order(order, _customer_names(user))
	doc = frappe.get_doc("Laundry Order", order)
	return _order_detail(doc, reveal=True)


@frappe.whitelist(methods=["POST"])
def portal_cancel_order(order=None):
	_portal_ready()
	user = _logged_in()
	order = _own_order(order, _customer_names(user))
	frappe.db.get_value("Laundry Order", order, "name", for_update=True)  # decide under a row lock
	doc = frappe.get_doc("Laundry Order", order)
	if not rules.can_cancel(
		doc.channel, bool(doc.cancelled), bool(doc.sales_invoice),
		[r.stage for r in doc.items], bool(doc.picked_up_on),
	):
		frappe.throw(_("This order can no longer be cancelled"))
	doc.flags.cancelling = True
	doc.cancelled = 1
	doc.save(ignore_permissions=True)
	return {"order": order, "cancelled": True, "status": doc.status}


def _order_detail(doc, reveal=False):
	settings = _settings()
	codes = {"pickup_code": None, "delivery_code": None}
	if reveal:
		show = rules.reveal(doc.fulfillment, doc.status, bool(doc.cancelled), bool(doc.picked_up_on))
		if show["pickup_code"]:
			codes["pickup_code"] = doc.get_password("pickup_code", raise_exception=False)
		if show["delivery_code"]:
			codes["delivery_code"] = doc.get_password("delivery_code", raise_exception=False)
	return {
		"order": doc.name,
		"status": doc.status,
		"cancelled": bool(doc.cancelled),
		"channel": doc.channel,
		"fulfillment": doc.fulfillment,
		"source": doc.source,
		"received_on": _dt(doc.received_on),
		"promised_on": _dt(doc.promised_on),
		"ready_on": _dt(doc.ready_on),
		"picked_up_on": _dt(doc.picked_up_on),
		"delivered_on": _dt(doc.delivered_on),
		"contact_phone": doc.contact_phone,
		"pickup_address": doc.pickup_address,
		"delivery_address": doc.delivery_address,
		"customer_note": doc.customer_note,
		"items": [
			{
				"tag": r.tag,
				"service": r.service,
				"description": r.description,
				"category": r.category,
				"pricing_method": r.pricing_method,
				"qty": flt(r.qty),
				"kilos": flt(r.kilos),
				"length": flt(r.length),
				"width": flt(r.width),
				"area": flt(r.area),
				"rate": flt(r.rate),
				"amount": flt(r.amount),
				"stage": r.stage,
			}
			for r in doc.items
		],
		"subtotal": flt(doc.subtotal),
		"express_amount": flt(doc.express_amount),
		"discount": flt(doc.discount),
		"delivery_fee": flt(doc.delivery_fee),
		"total": flt(doc.total),
		"codes": codes,
		"can_cancel": rules.can_cancel(
			doc.channel, bool(doc.cancelled), bool(doc.sales_invoice),
			[r.stage for r in doc.items], bool(doc.picked_up_on),
		),
		"brand": _brand(settings),
		"currency": _currency(settings),
	}


# --------------------------------------------------------------------------- staff endpoints


def _staff():
	"""Returns (user, is_manager). Only a driver or a laundry manager may open the staff portal."""
	user = _logged_in()
	roles = set(frappe.get_roles(user))
	if user != "Administrator" and not (has_any(MANAGERS) or "Laundry Driver" in roles):
		frappe.throw(_("You do not have permission for this"), frappe.PermissionError)
	return user, bool(has_any(MANAGERS))


def _own_trip(trip, user, is_manager):
	"""A driver works only their own trips, even when they also hold a role that may read every trip."""
	if is_manager:
		return
	if frappe.db.get_value("Laundry Trip", trip, "driver") != user:
		frappe.throw(_("You do not have permission for this"), frappe.PermissionError)


def _block(blocker, order):
	message = BLOCK_MESSAGES.get(blocker) or "This stop cannot be updated"
	text = _(message).format(order) if "{0}" in message else _(message)
	frappe.throw(text)


def _orders_by_name(names):
	names = [n for n in names if n]
	if not names:
		return {}
	rows = frappe.get_all(
		"Laundry Order",
		filters={"name": ["in", names]},
		fields=[
			"name", "customer_name", "status", "cancelled", "fulfillment", "contact_phone",
			"pickup_address", "delivery_address",
		],
	)
	items = frappe.get_all(
		"Laundry Order Item",
		filters={"parenttype": "Laundry Order", "parent": ["in", names]},
		fields=["parent", "stage"],
		limit=100000,
	)
	by_parent = {}
	for item in items:
		by_parent.setdefault(item.parent, []).append(item.stage)
	out = {}
	for r in rows:
		stages = by_parent.get(r.name, [])
		r["pieces"] = len(stages)
		r["pieces_ready"] = sum(1 for s in stages if s in ("Ready", "Delivered"))
		out[r.name] = r
	return out


def _stop_payload(stop, order):
	address = stop.address or (
		order.get("pickup_address") if stop.kind == "Pickup" else order.get("delivery_address")
	) or ""
	return {
		"name": stop.name,
		"idx": stop.idx,
		"order": stop.order,
		"kind": stop.kind,
		"address": address,
		"window": stop.window,
		"status": stop.status,
		"done_on": _dt(stop.done_on),
		"recipient_name": stop.recipient_name,
		"verified_by": stop.verified_by,
		"proof_photo": stop.proof_photo,
		"note": stop.note,
		"order_status": order.get("status"),
		"order_cancelled": bool(order.get("cancelled")),
		"customer_name": order.get("customer_name"),
		"fulfillment": order.get("fulfillment"),
		"contact_phone": order.get("contact_phone"),
		"pieces": order.get("pieces", 0),
		"pieces_ready": order.get("pieces_ready", 0),
	}


def _counts(stops):
	return {
		"total": len(stops),
		"done": sum(1 for s in stops if s["status"] == "Done"),
		"failed": sum(1 for s in stops if s["status"] == "Failed"),
		"pending": sum(1 for s in stops if s["status"] == "Pending"),
	}


def _trip_payload(trip, user=None, is_manager=False):
	doc = frappe.get_doc("Laundry Trip", trip)
	orders = _orders_by_name({s.order for s in doc.stops})
	stops = [_stop_payload(s, orders.get(s.order) or {}) for s in doc.stops]
	return {
		"trip": {
			"name": doc.name,
			"trip_date": _date(doc.trip_date),
			"status": doc.status,
			"driver": doc.driver,
			"driver_name": frappe.db.get_value("User", doc.driver, "full_name") if doc.driver else None,
			"vehicle": doc.vehicle,
		},
		"stops": stops,
		"counts": _counts(stops),
		"is_manager": bool(is_manager),
	}


@frappe.whitelist(methods=["POST"])
def staff_dashboard(show_all=0):
	user, is_manager = _staff()
	settings = _settings()
	filters = {}
	if not is_manager:
		filters["driver"] = user  # a driver only ever sees the trips assigned to them
	if not cint(show_all):
		filters["status"] = ["!=", "Done"]
	trips = frappe.get_all(
		"Laundry Trip",
		filters=filters,
		fields=["name", "trip_date", "driver", "status", "vehicle"],
		order_by="trip_date desc, creation desc",
		limit=100,
	)
	names = [t.name for t in trips]
	stops_by_trip = {name: [] for name in names}
	if names:
		rows = frappe.get_all(
			"Laundry Trip Stop",
			filters={"parenttype": "Laundry Trip", "parent": ["in", names]},
			fields=[
				"name", "parent", "idx", "order", "kind", "address", "window", "status", "done_on",
				"recipient_name", "verified_by", "proof_photo", "note",
			],
			order_by="parent asc, idx asc",
			limit=10000,
		)
		orders = _orders_by_name({r.order for r in rows})
		for r in rows:
			stops_by_trip.setdefault(r.parent, []).append(_stop_payload(r, orders.get(r.order) or {}))
	drivers = {t.driver for t in trips if t.driver}
	driver_names = {}
	if drivers:
		for u in frappe.get_all("User", filters={"name": ["in", list(drivers)]}, fields=["name", "full_name"]):
			driver_names[u.name] = u.full_name
	out = []
	for t in trips:
		stops = stops_by_trip.get(t.name, [])
		out.append({
			"name": t.name,
			"trip_date": _date(t.trip_date),
			"status": t.status,
			"driver": t.driver,
			"driver_name": driver_names.get(t.driver),
			"vehicle": t.vehicle,
			"stops": stops,
			"counts": _counts(stops),
		})
	return {
		"trips": out,
		"is_manager": is_manager,
		"user": user,
		"full_name": frappe.db.get_value("User", user, "full_name") or user,
		"brand": _brand(settings),
		"currency": _currency(settings),
	}


@frappe.whitelist(methods=["POST"])
def staff_trip(trip=None):
	user, is_manager = _staff()
	trip = str(trip or "").strip()
	if not trip or not frappe.db.exists("Laundry Trip", trip):
		frappe.throw(_("This trip was not found"))
	frappe.has_permission("Laundry Trip", "read", trip, throw=True)
	_own_trip(trip, user, is_manager)
	return _trip_payload(trip, user, is_manager)


def _proof_photo(value, user, trip):
	"""The proof photo must be an image the driver uploaded privately for this trip."""
	url = rules.clean_text(value, 500)
	if not url:
		return None
	if not url.startswith("/private/files/"):
		frappe.throw(_("The proof photo is not valid"))
	file = frappe.db.get_value(
		"File", {"file_url": url}, ["name", "attached_to_doctype", "attached_to_name"], as_dict=True,
	)
	if not file or not frappe.has_permission("File", "read", file.name, user=user):
		frappe.throw(_("The proof photo is not valid"))
	if (file.attached_to_doctype or file.attached_to_name) and (
		file.attached_to_doctype != "Laundry Trip" or file.attached_to_name != trip
	):
		frappe.throw(_("The proof photo is not valid"))
	if os.path.splitext(url.split("?")[0])[1].lower() not in (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".heic"):
		frappe.throw(_("The proof photo must be an image"))
	return url


@frappe.whitelist(methods=["POST"])
def staff_complete_stop(trip=None, stop=None, code=None, recipient_name=None, proof_photo=None,
                        override_reason=None, note=None):
	user, is_manager = _staff()
	trip = str(trip or "").strip()
	if not trip or not frappe.db.exists("Laundry Trip", trip):
		frappe.throw(_("This trip was not found"))
	frappe.has_permission("Laundry Trip", "write", trip, throw=True)
	_own_trip(trip, user, is_manager)
	doc = frappe.get_doc("Laundry Trip", trip, for_update=True)
	row = next((r for r in doc.stops if r.name == stop), None)
	if not row:
		frappe.throw(_("This stop is not part of the trip"))
	order_row = frappe.db.get_value(
		"Laundry Order", row.order,
		["name", "status", "cancelled", "picked_up_on", "fulfillment",
		 "pickup_failures", "pickup_locked_until", "delivery_failures", "delivery_locked_until"],
		as_dict=True, for_update=True,
	)
	if not order_row:
		frappe.throw(_("Order {0} was not found").format(row.order))
	blocker = handovers.stop_blocker(
		row.kind, row.status, order_row.status,
		cancelled=bool(order_row.cancelled), picked_up=bool(order_row.picked_up_on),
	)
	if blocker:
		_block(blocker, order_row.name)
	reason = rules.clean_text(override_reason, 300)
	note_text = rules.clean_text(note, 300)
	recipient = rules.clean_text(recipient_name, 140)
	if is_manager and reason and len(reason) < 3:
		frappe.throw(_("Enter the reason for the override"))
	if is_manager and reason:
		verified = "Manager Override"
		override_note = _("Manager override: {0}").format(reason)
		note_text = " / ".join(x for x in (note_text, override_note) if x)
	else:
		verified = "Handover Code"
		if row.kind not in CODE_FIELD:
			_block("unknown_kind", order_row.name)
		fails_field, until_field = LOCK_FIELDS[row.kind]
		state = {"fails": order_row.get(fails_field), "until": order_row.get(until_field)}
		wait = handovers.throttled_for(state, time.time())
		if wait:
			frappe.throw(_("Too many wrong codes. Try again in {0} minutes").format(max(1, (wait + 59) // 60)))
		order_doc = frappe.get_doc("Laundry Order", order_row.name)
		expected = order_doc.get_password(CODE_FIELD[row.kind], raise_exception=False) or ""
		if not expected:
			frappe.throw(_("This order has no handover code; a manager must confirm this handover"))
		if not handovers.code_matches(code, expected):
			state = handovers.record_failure(state, time.time())
			frappe.db.set_value(
				"Laundry Order", order_row.name, {fails_field: state["fails"], until_field: state["until"]},
				update_modified=False,
			)
			doc.add_comment("Comment", _("Wrong {0} code for order {1} entered by {2}").format(
				_(row.kind), order_row.name, user))  # who and when, never the code that was typed
			frappe.db.commit()  # the failed request is rolled back; the counter and the audit line must not be
			frappe.throw(_("The handover code is not correct"))
		frappe.db.set_value(
			"Laundry Order", order_row.name, {fails_field: 0, until_field: 0}, update_modified=False,
		)
	photo = _proof_photo(proof_photo, user, trip)
	if recipient:
		row.recipient_name = recipient
	if note_text:
		row.note = note_text
	if photo:
		row.proof_photo = photo
	row.status = "Done"
	row.done_on = now_datetime()
	doc.flags.handover_verification = {row.name: verified}
	doc.save()
	return _trip_payload(trip, user, is_manager)


@frappe.whitelist(methods=["POST"])
def staff_fail_stop(trip=None, stop=None, reason=None, proof_photo=None):
	user, is_manager = _staff()
	trip = str(trip or "").strip()
	if not trip or not frappe.db.exists("Laundry Trip", trip):
		frappe.throw(_("This trip was not found"))
	frappe.has_permission("Laundry Trip", "write", trip, throw=True)
	_own_trip(trip, user, is_manager)
	reason = rules.clean_text(reason, 300)
	if len(reason) < 3:
		frappe.throw(_("Enter the reason for failing this stop"))
	doc = frappe.get_doc("Laundry Trip", trip, for_update=True)
	row = next((r for r in doc.stops if r.name == stop), None)
	if not row:
		frappe.throw(_("This stop is not part of the trip"))
	order_row = frappe.db.get_value(
		"Laundry Order", row.order, ["name", "status", "cancelled", "picked_up_on"],
		as_dict=True, for_update=True,
	)
	if not order_row:
		frappe.throw(_("Order {0} was not found").format(row.order))
	blocker = handovers.fail_blocker(row.kind, row.status, picked_up=bool(order_row.picked_up_on))
	if blocker:
		_block(blocker, order_row.name)
	photo = _proof_photo(proof_photo, user, trip)
	row.status = "Failed"
	row.done_on = now_datetime()
	row.note = reason
	if photo:
		row.proof_photo = photo
	doc.save()
	return _trip_payload(trip, user, is_manager)
