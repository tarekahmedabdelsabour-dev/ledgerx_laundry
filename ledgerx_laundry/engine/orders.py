"""Order-level rules (pure)."""


def order_status(stages, cancelled):
	if cancelled:
		return "Cancelled"
	if not stages:
		return "Draft"
	if "Problem" in stages:
		return "Has Problem"
	if all(s == "Delivered" for s in stages):
		return "Delivered"
	if all(s in ("Ready", "Delivered") for s in stages):
		return "Ready"
	if all(s == "Received" for s in stages):
		return "Received"
	return "In Progress"


def invoice_lines(rows):
	"""One invoice line per priced row, in the unit it was priced in. Pieces paid from a package are not billed."""
	out = []
	for r in rows:
		if r.get("from_package"):
			continue
		if not r.get("item"):
			raise ValueError("a service has no invoice item")
		m = r["method"]
		qty = r["qty"] if m == "Per Piece" else r["kilos"] if m == "Per Kilo" else round(r["qty"] * r["area"], 3)
		tags = ", ".join(r.get("tags") or ())
		out.append({"item_code": r["item"], "qty": qty, "rate": r["rate"], "description": tags})
	return out


def package_delta(used_now, charged_before):
	"""Pieces to take from the package (positive) or give back (negative)."""
	return int(used_now) - int(charged_before)


def locked_changes(old, new):
	"""Names of what changed in an invoiced order's money (rows, express, discount, delivery)."""
	out = []
	if old["rows"] != new["rows"]:
		out.append("rows")
	for k in ("discount", "delivery_fee", "express"):
		if old[k] != new[k]:
			out.append(k)
	return out


def trip_status(stop_statuses):
	if not stop_statuses or all(s == "Pending" for s in stop_statuses):
		return "Planned"
	if all(s in ("Done", "Failed") for s in stop_statuses):
		return "Done"
	return "In Progress"
