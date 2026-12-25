from urllib.parse import urlencode

import frappe


def prepare_page(context):
	"""Shared context for the standalone customer and staff portal pages."""
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = f"/login?{urlencode({'redirect-to': frappe.request.path})}"
		raise frappe.Redirect

	session = getattr(frappe.local, "session", None)
	data = getattr(session, "data", None) or {}
	if not data.get("csrf_token"):
		frappe.sessions.get_csrf_token()
		frappe.db.commit()  # the token is written to the session on first use

	translations = {}
	try:
		from frappe.translate import get_translations_from_apps

		translations = get_translations_from_apps("ar", apps=["ledgerx_laundry"]) or {}
	except Exception:
		translations = {}

	context.no_cache = 1
	context.portal_i18n = translations
	return context
