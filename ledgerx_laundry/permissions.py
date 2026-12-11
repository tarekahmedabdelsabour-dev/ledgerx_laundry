import frappe

from ledgerx_laundry.utils.roles import MANAGERS, has_any


def trip_query(user=None):
	"""A driver sees only the trips assigned to them; managers and cashiers see all."""
	user = user or frappe.session.user
	if user == "Administrator" or set(frappe.get_roles(user)) & (set(MANAGERS) | {"Laundry Cashier", "Laundry Operator"}):
		return ""
	return f"`tabLaundry Trip`.driver = {frappe.db.escape(user)}"


def trip_has_permission(doc, user=None, permission_type=None):
	user = user or frappe.session.user
	if user == "Administrator" or set(frappe.get_roles(user)) & (set(MANAGERS) | {"Laundry Cashier", "Laundry Operator"}):
		return True
	return doc.driver == user
