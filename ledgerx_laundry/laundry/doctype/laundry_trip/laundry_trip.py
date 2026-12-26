import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime

from ledgerx_laundry.engine.orders import trip_status
from ledgerx_laundry.utils.roles import MANAGERS, has_any


class LaundryTrip(Document):
	def validate(self):
		before = self.get_doc_before_save()
		was = {r.name: r.status for r in (before.stops if before else [])}
		rows_before = {r.name: r for r in (before.stops if before else [])}
		verified = self.flags.get("handover_verification") or {}
		for r in self.stops:
			old = was.get(r.name)
			if r.status != "Pending" and not r.done_on:
				r.done_on = now_datetime()
			if r.status == "Pending":
				r.done_on = None
				r.verified_by = None
			if old in ("Done", "Failed") and r.status != old:
				frappe.throw(_("A completed stop cannot be changed"))
			if old in ("Done", "Failed"):
				prev = rows_before[r.name]
				for field in ("order", "kind", "recipient_name", "note", "proof_photo"):
					if (r.get(field) or "") != (prev.get(field) or ""):
						# the evidence of a finished handover cannot be rewritten afterwards (the Handover record keeps its own copy)
						frappe.throw(_("A completed stop cannot be changed"))
			if r.status == "Failed" and old != "Failed" and not (r.note or "").strip():
				frappe.throw(_("A reason is required to mark a stop as failed"))
			if r.status == "Done" and old != "Done":
				source = verified.get(r.name)
				if source in ("Handover Code", "Manager Override"):
					r.verified_by = source
				elif has_any(MANAGERS):
					r.verified_by = "Back Office"
				else:
					# a driver typing the form directly must not skip the customer's code
					frappe.throw(_("Use the staff portal to confirm this handover"))
			if not frappe.has_permission("Laundry Order", "read", r.order):
				frappe.throw(_("Row {0}: you do not have access to order {1}").format(r.idx, r.order))
			if old != r.status and r.status in ("Done", "Pending") \
					and frappe.db.get_value("Laundry Order", r.order, "cancelled"):
				# a cancelled order keeps its pending stop until staff fail it; it is never completed or re-planned
				frappe.throw(_("Order {0} is cancelled").format(r.order))
		self.employee = _employee_of(self.driver)
		self.status = trip_status([r.status for r in self.stops])
		self._was_status = was
		self._finished_deliveries = [
			r.name for r in self.stops
			if r.kind == "Delivery" and r.status == "Done" and was.get(r.name) != "Done"
		]

	def on_update(self):
		"""A done delivery hands over the order's ready pieces; every finished stop leaves handover evidence."""
		from ledgerx_laundry.service import move_pieces

		for stop_name in getattr(self, "_finished_deliveries", []):
			r = next(row for row in self.stops if row.name == stop_name)
			doc = frappe.get_doc("Laundry Order", r.order)
			if doc.status == "Delivered":
				continue
			res = move_pieces(r.order, [x.tag for x in doc.items], "Delivered",
				note=_("Delivered on trip {0}").format(self.name), only_from="Ready")
			if not res["moved"]:
				frappe.throw(_("Order {0} has no ready pieces to deliver").format(r.order))
		self._record_handovers()

	def _record_handovers(self):
		was = getattr(self, "_was_status", {})
		now = now_datetime()
		for r in self.stops:
			if r.status == "Pending" or was.get(r.name) == r.status:
				continue
			if r.status == "Done" and r.kind == "Pickup":
				order = frappe.db.get_value("Laundry Order", r.order, ["picked_up_on"], as_dict=True) or {}
				if not order.get("picked_up_on"):
					frappe.db.set_value("Laundry Order", r.order, "picked_up_on", r.done_on or now, update_modified=False)
			if frappe.db.exists("Laundry Handover", {"trip": self.name, "trip_stop": r.name}):
				continue
			order = frappe.db.get_value("Laundry Order", r.order, ["customer", "customer_name"], as_dict=True) or {}
			frappe.get_doc({
				"doctype": "Laundry Handover", "order": r.order, "trip": self.name, "trip_stop": r.name,
				"customer": order.get("customer"), "customer_name": order.get("customer_name"),
				"kind": r.kind, "result": r.status, "happened_at": r.done_on or now,
				"handed_by": frappe.session.user, "received_by": (r.recipient_name or "").strip() or None,
				"verified_by": r.verified_by if r.status == "Done" else None,
				"proof_photo": r.proof_photo, "note": (r.note or "").strip() or None,
			}).insert(ignore_permissions=True)


def _employee_of(user):
	"""The HR record of the driver, when HR is installed and the user has one."""
	if not user or not frappe.db.exists("DocType", "Employee"):
		return None
	return frappe.db.get_value("Employee", {"user_id": user, "status": "Active"})
