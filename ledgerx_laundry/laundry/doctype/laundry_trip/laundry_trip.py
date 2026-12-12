import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime

from ledgerx_laundry.engine.orders import trip_status


class LaundryTrip(Document):
	def validate(self):
		before = self.get_doc_before_save()
		was = {r.name: r.status for r in (before.stops if before else [])}
		for r in self.stops:
			if r.status != "Pending" and not r.done_on:
				r.done_on = now_datetime()
			if r.status == "Pending":
				r.done_on = None
			if not frappe.has_permission("Laundry Order", "read", r.order):
				frappe.throw(_("Row {0}: you do not have access to order {1}").format(r.idx, r.order))
			if r.status == "Pending" and frappe.db.get_value("Laundry Order", r.order, "cancelled"):
				frappe.throw(_("Order {0} is cancelled").format(r.order))
		self.employee = _employee_of(self.driver)
		self.status = trip_status([r.status for r in self.stops])
		self._finished_deliveries = [r.order for r in self.stops if r.kind == "Delivery" and r.status == "Done" and was.get(r.name) != "Done"]

	def on_update(self):
		"""A delivery stop that is done hands over the order's ready pieces."""
		from ledgerx_laundry.service import move_pieces

		for order in getattr(self, "_finished_deliveries", []):
			doc = frappe.get_doc("Laundry Order", order)
			if doc.status == "Delivered":
				continue
			res = move_pieces(order, [r.tag for r in doc.items], "Delivered", note=_("Delivered on trip {0}").format(self.name), only_from="Ready")
			if not res["moved"]:
				frappe.throw(_("Order {0} has no ready pieces to deliver").format(order))


def _employee_of(user):
	"""The HR record of the driver, when HR is installed and the user has one."""
	if not user or not frappe.db.exists("DocType", "Employee"):
		return None
	return frappe.db.get_value("Employee", {"user_id": user, "status": "Active"})
