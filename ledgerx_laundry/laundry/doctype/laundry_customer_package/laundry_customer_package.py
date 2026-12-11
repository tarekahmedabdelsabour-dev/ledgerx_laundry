import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, flt, getdate

from ledgerx_laundry.engine.packages import package_state


class LaundryCustomerPackage(Document):
	def validate(self):
		before = self.get_doc_before_save()
		if before is None:
			pkg = frappe.get_doc("Laundry Package", self.package)
			if not pkg.enabled:
				frappe.throw(_("This package is switched off"))
			self.pieces_total = self.pieces_left = int(pkg.pieces)
			self.price = pkg.price
			self.expires_on = add_days(getdate(), int(pkg.valid_days)) if pkg.valid_days else None
		else:
			for f in ("customer", "package", "expires_on", "sales_invoice"):
				if str(self.get(f) or "") != str(before.get(f) or ""):
					frappe.throw(_("A package cannot be changed after it is sold"))
			for f in ("pieces_total", "pieces_left", "price"):
				if flt(self.get(f)) != flt(before.get(f)):
					frappe.throw(_("A package cannot be changed after it is sold"))
		self.state = package_state(self.pieces_left, self.expires_on and getdate(self.expires_on), getdate())
