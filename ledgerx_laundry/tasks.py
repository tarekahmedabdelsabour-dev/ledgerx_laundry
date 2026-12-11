import frappe
from frappe import _
from frappe.utils import add_days, getdate, now_datetime, today

OPEN = ("Received", "In Progress", "Has Problem", "Ready")


def todo_key(kind, ref):
	safe = "".join(ch for ch in str(ref) if ch.isalnum() or ch in "-_")
	return f"[lnd:{kind}:{safe}]"


def daily():
	"""Each reminder is independent: one failing never stops the other."""
	if not frappe.db.get_single_value("Laundry Settings", "reminders_enabled"):
		return
	for fn in (remind_ready_not_collected, remind_promised_passed):
		try:
			fn()
		except Exception:
			frappe.log_error(title=f"ledgerx_laundry daily task failed: {fn.__name__}")


def _target(order):
	"""The order's creator if still enabled, else the first enabled Laundry Manager."""
	owner = frappe.db.get_value("Laundry Order", order, "owner")
	if owner and frappe.db.get_value("User", owner, "enabled"):
		return owner
	for u in frappe.get_all("Has Role", filters={"role": "Laundry Manager", "parenttype": "User"}, pluck="parent"):
		if frappe.db.get_value("User", u, "enabled"):
			return u
	return None


def _todo(order, kind, text):
	user = _target(order)
	if not user:
		return
	marker = todo_key(kind, order)
	if frappe.db.exists("ToDo", {"reference_type": "Laundry Order", "reference_name": order, "description": ["like", f"%{marker}%"]}):  # once per order, even if the ToDo was closed
		return
	frappe.get_doc({"doctype": "ToDo", "allocated_to": user, "reference_type": "Laundry Order", "reference_name": order,
	                "description": f"{text} {marker}", "date": today(), "status": "Open"}).insert(ignore_permissions=True)


def remind_ready_not_collected():
	"""Only when the owner typed a number of days: nothing is assumed."""
	days = int(frappe.db.get_single_value("Laundry Settings", "collect_alert_days") or 0)
	if days <= 0:
		return
	limit = add_days(now_datetime(), -days)
	for o in frappe.get_all("Laundry Order", filters={"status": "Ready", "ready_on": ["<=", limit]}, fields=["name", "customer_name"]):
		try:
			_todo(o.name, "collect", _("Order {0} ({1}) has been ready for {2} days and is not collected").format(o.name, o.customer_name, days))
		except Exception:
			frappe.log_error(title="ledgerx_laundry reminder failed for one order")


def remind_promised_passed():
	for o in frappe.get_all("Laundry Order", filters={"status": ["in", list(OPEN[:3])], "promised_on": ["<", now_datetime()]}, fields=["name", "customer_name"]):
		try:
			_todo(o.name, "late", _("Order {0} ({1}) is past its promised time and is not ready").format(o.name, o.customer_name))
		except Exception:
			frappe.log_error(title="ledgerx_laundry reminder failed for one order")
