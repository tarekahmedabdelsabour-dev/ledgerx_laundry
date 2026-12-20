"""Scanner handler: the scanner app asks every installed module "is this code yours?".
Read-only. Moving pieces between stages stays on the laundry screen."""
import frappe
from frappe import _

from ledgerx_laundry.engine.scan_codes import parse


def handle(code):
	parsed = parse(code)
	if not parsed:
		return None
	kind, value = parsed
	piece = None
	if kind == "tag":
		row = frappe.db.get_value("Laundry Order Item", {"tag": value, "parenttype": "Laundry Order"}, ["parent", "description", "stage"], as_dict=True)
		if not row:
			return None
		order, piece = row.parent, row
	else:
		order = value
	head = frappe.db.get_value("Laundry Order", order, ["customer_name", "status", "promised_on"], as_dict=True)
	if not head:
		return None
	lines = [{"label": _("Order"), "value": order}, {"label": _("Customer"), "value": head.customer_name or ""}, {"label": _("Status"), "value": _(head.status or "")}]
	if piece:
		lines = [{"label": _("Piece"), "value": value}, {"label": _("Service"), "value": piece.description or ""}, {"label": _("Stage"), "value": _(piece.stage or "")}] + lines
	if head.promised_on:
		lines.append({"label": _("Promised On"), "value": str(head.promised_on)[:16]})
	return {"kind": "Laundry", "title": value, "lines": lines, "open": {"doctype": "Laundry Order", "name": order}}
