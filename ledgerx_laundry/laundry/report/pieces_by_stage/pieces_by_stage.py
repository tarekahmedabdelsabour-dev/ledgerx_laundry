import frappe
from frappe import _

from ledgerx_laundry.engine.stages import STAGES


def execute(filters=None):
	filters = frappe._dict(filters or {})
	f = {"status": ["in", ["Received", "In Progress", "Has Problem", "Ready"]]}
	if filters.get("company"):
		f["company"] = filters.company
	orders = frappe.get_list("Laundry Order", filters=f, fields=["name", "customer_name", "promised_on"], limit_page_length=0)
	by = {o.name: o for o in orders}
	rows = frappe.get_all("Laundry Order Item", filters={"parenttype": "Laundry Order", "parent": ["in", list(by) or [""]], "stage": ["!=", "Delivered"]},
	                      fields=["parent", "tag", "service", "stage", "category"], order_by="parent, idx", limit_page_length=0)
	order = {s: i for i, s in enumerate(STAGES)}
	rows.sort(key=lambda r: (order.get(r.stage, 99), r.parent, r.tag or ""))
	data = [{"stage": _(r.stage), "tag": r.tag, "order": r.parent, "customer": by[r.parent].customer_name, "service": r.service,
	         "promised_on": by[r.parent].promised_on} for r in rows]
	columns = [
		{"label": _("Stage"), "fieldname": "stage", "fieldtype": "Data", "width": 120},
		{"label": _("Tag"), "fieldname": "tag", "fieldtype": "Data", "width": 150},
		{"label": _("Order"), "fieldname": "order", "fieldtype": "Link", "options": "Laundry Order", "width": 140},
		{"label": _("Customer"), "fieldname": "customer", "fieldtype": "Data", "width": 170},
		{"label": _("Service"), "fieldname": "service", "fieldtype": "Link", "options": "Laundry Service", "width": 170},
		{"label": _("Promised On"), "fieldname": "promised_on", "fieldtype": "Datetime", "width": 150},
	]
	return columns, data
