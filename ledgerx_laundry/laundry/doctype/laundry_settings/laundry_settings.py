import frappe
from frappe import _
from frappe.model.document import Document


class LaundrySettings(Document):
	def validate(self):
		if (self.express_percentage or 0) < 0 or (self.collect_alert_days or 0) < 0:
			frappe.throw(_("A value cannot be negative"))
