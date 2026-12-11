import frappe

MANAGERS = ("Laundry Admin", "Laundry Manager", "System Manager")
COUNTER = MANAGERS + ("Laundry Cashier",)
PLANT = MANAGERS + ("Laundry Operator",)


def has_any(roles):
	return frappe.session.user == "Administrator" or bool(set(frappe.get_roles()) & set(roles))
