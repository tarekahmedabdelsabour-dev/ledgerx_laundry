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
		self.status = trip_status([r.status for r in self.stops])
		self._finished_deliveries = [r.order for r in self.stops if r.kind == "Delivery" and r.status == "Done" and was.get(r.name) != "Done"]

	def on_update(self):
		"""A delivery stop that is done hands over the order's ready pieces."""
		from ledgerx_laundry.service import move_pieces

		for order in getattr(self, "_finished_deliveries", []):
			tags = [r.tag for r in frappe.get_doc("Laundry Order", order).items]
			move_pieces(order, tags, "Delivered", note=_("Delivered on trip {0}").format(self.name), only_from="Ready")
