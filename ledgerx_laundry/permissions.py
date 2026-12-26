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


# A driver works from the staff portal and needs an order only while it is on one of their trips.
# Without this the Driver role could read every customer's phone, addresses and notes through the REST API.
_SEES_ALL = set(MANAGERS) | {"Laundry Cashier", "Laundry Operator"}


def _sees_all(user):
	return user == "Administrator" or bool(set(frappe.get_roles(user)) & _SEES_ALL)


def order_query(user=None):
	user = user or frappe.session.user
	if _sees_all(user):
		return ""
	return (
		"`tabLaundry Order`.name in (select ts.`order` from `tabLaundry Trip Stop` ts "
		"inner join `tabLaundry Trip` t on t.name = ts.parent "
		f"where t.driver = {frappe.db.escape(user)})"
	)


def order_has_permission(doc, user=None, permission_type=None):
	user = user or frappe.session.user
	if _sees_all(user):
		return True
	if not getattr(doc, "name", None):
		return False
	return bool(frappe.db.sql(
		"select 1 from `tabLaundry Trip Stop` ts inner join `tabLaundry Trip` t on t.name = ts.parent "
		"where ts.`order` = %s and t.driver = %s limit 1",
		(doc.name, user),
	))


def handover_query(user=None):
	user = user or frappe.session.user
	if _sees_all(user):
		return ""
	return (
		"`tabLaundry Handover`.trip in (select name from `tabLaundry Trip` "
		f"where driver = {frappe.db.escape(user)})"
	)


def handover_has_permission(doc, user=None, permission_type=None):
	user = user or frappe.session.user
	if _sees_all(user):
		return True
	return bool(doc.trip) and frappe.db.get_value("Laundry Trip", doc.trip, "driver") == user
