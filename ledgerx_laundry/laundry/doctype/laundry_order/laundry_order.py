import secrets

import frappe
from frappe import _
from frappe.model.document import Document

from ledgerx_laundry.engine.handovers import new_code
from ledgerx_laundry.engine.orders import locked_changes, order_status, package_changes
from ledgerx_laundry.engine.packages import package_state
from ledgerx_laundry.engine.pricing import area, line_amount, order_totals
from ledgerx_laundry.engine.stages import next_tag_number, tag_code
from ledgerx_laundry.utils.links import LINKABLE
from ledgerx_laundry.utils.roles import MANAGERS, has_any

CODE_FIELDS = ("pickup_code", "delivery_code")
LOCK_FIELDS = ("pickup_failures", "pickup_locked_until", "delivery_failures", "delivery_locked_until")
SYSTEM_FIELDS = ("cancelled", "sales_invoice", "package_pieces_used", "ready_on", "picked_up_on", "delivered_on", "channel", *LOCK_FIELDS, *CODE_FIELDS)


class LaundryOrder(Document):
	def validate(self):
		if not self.company:
			self.company = frappe.db.get_single_value("Laundry Settings", "company")
		before = self.get_doc_before_save()
		self._protect(before)
		self._codes(before)
		self._guard_stages(before)
		self._rows(before)
		self._tags()
		self._links()
		self._discount_rule(before)
		self._totals(before)
		self._lock_when_invoiced(before)
		self._package(before)
		self.status = order_status([r.stage for r in self.items], self.cancelled)
		if self.status == "Ready" and not self.ready_on:
			self.ready_on = frappe.utils.now_datetime()
		elif self.status not in ("Ready", "Delivered"):
			self.ready_on = None
		if self.status == "Delivered":
			if not self.delivered_on:
				self.delivered_on = frappe.utils.now_datetime()
		else:
			self.delivered_on = None

	def on_trash(self):
		"""Deleting an order gives its package pieces back; a submitted invoice must be cancelled first."""
		if self.sales_invoice and frappe.db.get_value("Sales Invoice", self.sales_invoice, "docstatus") == 1:
			frappe.throw(_("Cancel the submitted invoice first"))
		self._apply_package_changes(package_changes(self.customer_package, self.package_pieces_used or 0, None, 0))

	def _protect(self, before):
		"""Fields the system owns cannot be set by a form edit or an API write."""
		if self.flags.cancelling:
			return
		for f in SYSTEM_FIELDS:
			if f in CODE_FIELDS:
				continue  # Password fields are kept or replaced in _codes()
			if f == "channel" and before is None:
				self.set(f, "Portal" if self.flags.get("portal_order") else "Desk")
				continue
			self.set(f, before.get(f) if before else None)
		if before is None:
			self.events = []
			for r in self.items:
				r.tag = None
		else:
			old = {r.name: r.tag for r in before.items}
			for r in self.items:
				r.tag = old.get(r.name)

	def _codes(self, before):
		"""The two handover codes belong to the system: a new order always gets fresh ones,
		and an edit can never type a new code."""
		if before is None:
			for f in CODE_FIELDS:
				self.set(f, new_code(secrets.randbelow))
			return
		for f in CODE_FIELDS:
			# a dummy value keeps _save_passwords from overwriting or removing the stored code
			self.set(f, before.get(f) or "*" * 4)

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
		old = {r.name: r for r in (before.items if before else [])}
		for r in self.items:
			o = old.get(r.name)
			s = frappe.get_cached_doc("Laundry Service", r.service)
			if o is None:
				if not s.enabled:
					frappe.throw(_("Row {0}: service {1} is switched off").format(r.idx, r.service))
				r.category, r.pricing_method = s.category, s.pricing_method
				if r.rate is None or (not r.rate and not has_any(MANAGERS)):
					r.rate = s.rate
				if float(r.rate or 0) != float(s.rate) and not has_any(MANAGERS):
					frappe.throw(_("Row {0}: only a manager can change a price").format(r.idx))
			else:
				# a saved row keeps its own category, method and price: a later change to the service never re-prices it
				r.category, r.pricing_method = o.category, o.pricing_method
				if float(r.rate or 0) != float(o.rate or 0) and not has_any(MANAGERS):
					frappe.throw(_("Row {0}: only a manager can change a price").format(r.idx))
			try:
				r.area = area(r.length, r.width) if r.pricing_method == "Per Square Metre" else 0
				r.amount = 0 if r.from_package else line_amount(r.pricing_method, r.qty, r.rate, r.kilos, r.length, r.width)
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

	def _links(self):
		"""Links to other documents: only known kinds, once each, and only ones the user may open."""
		seen = set()
		for r in self.links:
			if r.reference_doctype not in LINKABLE or not frappe.db.exists("DocType", r.reference_doctype):
				frappe.throw(_("Row {0}: {1} cannot be linked to an order").format(r.idx, r.reference_doctype))
			key = (r.reference_doctype, r.reference_name)
			if key in seen:
				frappe.throw(_("Row {0}: {1} {2} is listed twice").format(r.idx, r.reference_doctype, r.reference_name))
			seen.add(key)
			if not frappe.has_permission(r.reference_doctype, "read", r.reference_name):
				frappe.throw(_("Row {0}: you do not have access to {1} {2}").format(r.idx, r.reference_doctype, r.reference_name))

	def _discount_rule(self, before):
		"""Checked on what was typed, before any cap lowers it."""
		old = float(before.discount or 0) if before else 0
		if float(self.discount or 0) != old and not has_any(MANAGERS):
			frappe.throw(_("Only a manager can give a discount"))

	def _totals(self, before):
		if before and before.sales_invoice:
			# the invoice already carries these amounts: a later change to the express percentage must not move them
			for f in ("subtotal", "express_amount", "discount", "delivery_fee", "total"):
				self.set(f, before.get(f))
			return
		pct = frappe.db.get_single_value("Laundry Settings", "express_percentage")
		try:
			t = order_totals([r.amount for r in self.items], self.express, pct, self.discount, self.delivery_fee)
		except ValueError as e:
			frappe.throw(_(str(e)))
		self.subtotal, self.express_amount, self.discount, self.delivery_fee, self.total = t["subtotal"], t["express"], t["discount"], t["delivery_fee"], t["total"]

	def _lock_when_invoiced(self, before):
		if not (before and before.sales_invoice):
			return
		if self.customer != before.customer:
			frappe.throw(_("This order is already invoiced: its prices cannot change"))
		pack = lambda d: {"rows": [(r.service, r.qty, float(r.rate or 0), r.kilos or 0, r.length or 0, r.width or 0, r.from_package) for r in d.items],  # noqa: E731
		                  "discount": float(d.discount or 0), "delivery_fee": float(d.delivery_fee or 0), "express": int(d.express or 0)}
		if locked_changes(pack(before), pack(self)):
			frappe.throw(_("This order is already invoiced: its prices cannot change"))

	def _package(self, before):
		used = 0 if self.cancelled else sum(int(float(r.qty)) for r in self.items if r.from_package)
		if used and not self.customer_package:
			frappe.throw(_("Choose the customer's package first"))
		if not self.customer_package:
			used = 0
		old_pkg, old_used = (before.customer_package, before.package_pieces_used or 0) if before else (None, 0)
		self._apply_package_changes(package_changes(old_pkg, old_used, self.customer_package, used), self.customer)
		self.package_pieces_used = used

	def _apply_package_changes(self, changes, customer=None):
		today = frappe.utils.getdate()
		for name, delta in changes:
			pkg = frappe.db.get_value("Laundry Customer Package", name, ["customer", "pieces_left", "pieces_total", "expires_on", "state"], as_dict=True, for_update=True)
			if not pkg:
				continue
			if delta > 0:
				if customer and pkg.customer != customer:
					frappe.throw(_("This package belongs to another customer"))
				if pkg.state != "Active" or (pkg.expires_on and pkg.expires_on < today):
					frappe.throw(_("This package is not active"))
			left = min(int(pkg.pieces_total), int(pkg.pieces_left) - delta)
			if left < 0:
				frappe.throw(_("The package has only {0} pieces left").format(pkg.pieces_left))
			frappe.db.set_value("Laundry Customer Package", name, {"pieces_left": left, "state": package_state(left, pkg.expires_on and frappe.utils.getdate(pkg.expires_on), today)}, update_modified=False)
