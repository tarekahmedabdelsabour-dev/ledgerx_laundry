import frappe
from frappe import _
from frappe.model.document import Document

from ledgerx_laundry.engine.orders import locked_changes, order_status, package_delta
from ledgerx_laundry.engine.pricing import area, line_amount, order_totals
from ledgerx_laundry.engine.stages import next_tag_number, tag_code
from ledgerx_laundry.utils.roles import MANAGERS, has_any


class LaundryOrder(Document):
	def validate(self):
		if not self.company:
			self.company = frappe.db.get_single_value("Laundry Settings", "company")
		before = self.get_doc_before_save()
		self._guard_stages(before)
		self._rows(before)
		self._tags()
		self._totals(before)
		self._discount_rule(before)
		self._lock_when_invoiced(before)
		self._package()
		self.status = order_status([r.stage for r in self.items], self.cancelled)
		if self.status == "Ready" and not self.ready_on:
			self.ready_on = frappe.utils.now_datetime()
		elif self.status not in ("Ready", "Delivered"):
			self.ready_on = None

	def _guard_stages(self, before):
		"""A stage changes only through the scan action, never by editing the form or an API write."""
		old = {r.name: r for r in (before.items if before else [])}
		if self.flags.stage_move:
			return
		for r in self.items:
			o = old.get(r.name)
			if o is None:
				r.stage = "Received"
			elif o.stage != r.stage:
				frappe.throw(_("Row {0}: move a piece with the scan action, not by editing it").format(r.idx))
		for n, o in old.items():
			if n not in {r.name for r in self.items} and o.stage != "Received":
				frappe.throw(_("Piece {0} is already being processed and cannot be removed").format(o.tag))
		if before:
			self.events = before.events  # the history cannot be edited

	def _rows(self, before):
		if not self.items:
			frappe.throw(_("Add at least one piece"))
		for r in self.items:
			s = frappe.get_cached_doc("Laundry Service", r.service)
			if not s.enabled and not (before and any(o.name == r.name for o in before.items)):
				frappe.throw(_("Row {0}: service {1} is switched off").format(r.idx, r.service))
			r.category, r.pricing_method = s.category, s.pricing_method
			if r.rate is None or (not r.rate and not has_any(MANAGERS)):
				r.rate = s.rate
			if float(r.rate or 0) != float(s.rate) and not has_any(MANAGERS):
				frappe.throw(_("Row {0}: only a manager can change a price").format(r.idx))
			try:
				r.area = area(r.length, r.width) if s.pricing_method == "Per Square Metre" else 0
				r.amount = 0 if r.from_package else line_amount(s.pricing_method, r.qty, r.rate, r.kilos, r.length, r.width)
			except ValueError as e:
				frappe.throw(_("Row {0}: {1}").format(r.idx, _(str(e))))
			if r.from_package and (not float(r.qty or 0) or float(r.qty) != int(float(r.qty))):
				frappe.throw(_("Row {0}: package pieces must be a whole number").format(r.idx))

	def _tags(self):
		n = next_tag_number([r.tag for r in self.items if r.tag] + [e.tag for e in self.events])
		for r in self.items:
			if not r.tag:
				r.tag = tag_code(self.name, n)
				n += 1
				self.append("events", {"tag": r.tag, "from_stage": "", "to_stage": "Received", "moved_by": frappe.session.user, "moved_on": frappe.utils.now_datetime()})

	def _totals(self, before):
		pct = frappe.db.get_single_value("Laundry Settings", "express_percentage")
		t = order_totals([r.amount for r in self.items], self.express, pct, self.discount, self.delivery_fee)
		self.subtotal, self.express_amount, self.discount, self.delivery_fee, self.total = t["subtotal"], t["express"], t["discount"], t["delivery_fee"], t["total"]

	def _discount_rule(self, before):
		old = float(before.discount or 0) if before else 0
		if float(self.discount or 0) != old and not has_any(MANAGERS):
			frappe.throw(_("Only a manager can give a discount"))

	def _lock_when_invoiced(self, before):
		if not (before and before.sales_invoice):
			return
		pack = lambda d: {"rows": [(r.service, r.qty, float(r.rate or 0), r.kilos or 0, r.length or 0, r.width or 0, r.from_package) for r in d.items],  # noqa: E731
		                  "discount": float(d.discount or 0), "delivery_fee": float(d.delivery_fee or 0), "express": int(d.express or 0)}
		if locked_changes(pack(before), pack(self)):
			frappe.throw(_("This order is already invoiced: its prices cannot change"))

	def _package(self):
		used = 0 if self.cancelled else sum(int(float(r.qty)) for r in self.items if r.from_package)
		if used and not self.customer_package:
			frappe.throw(_("Choose the customer's package first"))
		if not self.customer_package:
			return
		delta = package_delta(used, self.package_pieces_used or 0)
		if delta:
			pkg = frappe.db.get_value("Laundry Customer Package", self.customer_package, ["customer", "pieces_left", "pieces_total", "expires_on", "state"], as_dict=True, for_update=True)
			if pkg.customer != self.customer:
				frappe.throw(_("This package belongs to another customer"))
			if delta > 0 and (pkg.state != "Active" or (pkg.expires_on and pkg.expires_on < frappe.utils.getdate())):
				frappe.throw(_("This package is not active"))
			left = min(int(pkg.pieces_total), int(pkg.pieces_left) - delta)
			if left < 0:
				frappe.throw(_("The package has only {0} pieces left").format(pkg.pieces_left))
			from ledgerx_laundry.engine.packages import package_state

			frappe.db.set_value("Laundry Customer Package", self.customer_package,
			                    {"pieces_left": left, "state": package_state(left, pkg.expires_on, frappe.utils.getdate())}, update_modified=False)
		self.package_pieces_used = used
