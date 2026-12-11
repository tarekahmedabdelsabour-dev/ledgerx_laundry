"""Moving pieces (used by the scan action and by a finished delivery stop)."""
import frappe
from frappe import _
from frappe.utils import now_datetime

from ledgerx_laundry.engine.orders import order_status
from ledgerx_laundry.engine.stages import can_move


def move_pieces(order, tags, to_stage, note=None, only_from=None):
	"""Move the given pieces of one order. Every piece is checked against its flow; one bad piece stops the whole move.

	only_from: move only pieces currently in that stage (others are left as they are)."""
	doc = frappe.get_doc("Laundry Order", order)
	if doc.cancelled:
		frappe.throw(_("Order {0} is cancelled").format(order))
	rows = {r.tag: r for r in doc.items}
	picked = []
	for t in tags:
		r = rows.get(t)
		if not r:
			frappe.throw(_("Tag {0} is not in order {1}").format(t, order))
		if only_from and r.stage != only_from:
			continue
		if not can_move(r.category, r.stage, to_stage):
			frappe.throw(_("Piece {0} cannot move from {1} to {2}").format(t, _(r.stage), _(to_stage)))
		picked.append(r)
	now = now_datetime()
	for r in picked:
		doc.append("events", {"tag": r.tag, "from_stage": r.stage, "to_stage": to_stage, "moved_by": frappe.session.user, "moved_on": now, "note": note})
		r.stage = to_stage
	doc.status = order_status([r.stage for r in doc.items], doc.cancelled)
	doc.ready_on = now if doc.status == "Ready" and not doc.ready_on else (doc.ready_on if doc.status in ("Ready", "Delivered") else None)
	doc.flags.stage_move = True  # the only way a stage may change
	doc.save(ignore_permissions=True)
	return {"order": order, "moved": len(picked), "status": doc.status}
