import frappe
from frappe import _
from frappe.utils import date_diff, getdate, today


def execute(filters=None):
	filters = frappe._dict(filters or {})
	f = {"status": "Ready"}
	if filters.get("company"):
		f["company"] = filters.company
	orders = frappe.get_list("Laundry Order", filters=f, fields=["name", "customer", "customer_name", "ready_on", "total", "sales_invoice"], order_by="ready_on asc", limit_page_length=0)
	data = [{"order": o.name, "customer": o.customer_name, "ready_on": o.ready_on, "days_waiting": date_diff(today(), getdate(o.ready_on)) if o.ready_on else None,
	         "total": o.total, "sales_invoice": o.sales_invoice} for o in orders]
	columns = [
		{"label": _("Order"), "fieldname": "order", "fieldtype": "Link", "options": "Laundry Order", "width": 140},
		{"label": _("Customer"), "fieldname": "customer", "fieldtype": "Data", "width": 180},
		{"label": _("Ready On"), "fieldname": "ready_on", "fieldtype": "Datetime", "width": 150},
		{"label": _("Days Waiting"), "fieldname": "days_waiting", "fieldtype": "Int", "width": 100},
		{"label": _("Total"), "fieldname": "total", "fieldtype": "Currency", "width": 110},
		{"label": _("Sales Invoice"), "fieldname": "sales_invoice", "fieldtype": "Link", "options": "Sales Invoice", "width": 150},
	]
	return columns, data
