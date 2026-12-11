"""Piece stages and tags (pure)."""
import re

FLOWS = {
	"Clothes": ["Received", "Sorting", "Washing", "Drying", "Ironing", "Quality Check", "Ready", "Delivered"],
	"Household": ["Received", "Sorting", "Washing", "Drying", "Ironing", "Quality Check", "Ready", "Delivered"],
	"Carpet": ["Received", "Washing", "Drying", "Finishing", "Quality Check", "Ready", "Delivered"],
}
OPTIONAL = {"Sorting", "Drying", "Ironing", "Finishing", "Quality Check"}
RESTART = {"Received", "Sorting", "Washing"}  # a piece that had a problem starts again from the front
REWASH_FROM = {"Quality Check", "Ready"}
STAGES = ["Received", "Sorting", "Washing", "Drying", "Ironing", "Finishing", "Quality Check", "Ready", "Delivered", "Problem"]
ALL_STAGES = sorted({s for f in FLOWS.values() for s in f} | {"Problem"})


def can_move(category, frm, to):
	flow = FLOWS.get(category)
	if not flow or frm == to:
		return False
	if frm == "Delivered":
		return False
	if to == "Problem":
		return frm in flow
	if frm == "Problem":
		return to in flow and to in RESTART
	if frm not in flow or to not in flow:
		return False
	i, j = flow.index(frm), flow.index(to)
	if j < i:
		return to == "Washing" and frm in REWASH_FROM
	return all(s in OPTIONAL for s in flow[i + 1:j])


def tag_code(order, n):
	return f"{order}-{int(n):02d}"


def next_tag_number(tags):
	"""One more than the highest number used so far, so a removed row's tag is never given to another piece."""
	best = 0
	for t in tags or ():
		m = re.search(r"-(\d+)$", str(t))
		if m:
			best = max(best, int(m.group(1)))
	return best + 1
