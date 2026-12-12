"""Number cards and charts for a workspace home page (generated files, no data of its own).
Used by gen_desk.py. Every card and chart counts or sums records the viewer may already read."""
import json
import os

OWNER = {"owner": "Administrator", "modified_by": "Administrator", "docstatus": 0}


def _dump(path, data):
	os.makedirs(os.path.dirname(path), exist_ok=True)
	with open(path, "w", encoding="utf-8") as fh:
		json.dump(data, fh, indent=1, ensure_ascii=False)
		fh.write("\n")
	init = os.path.join(os.path.dirname(os.path.dirname(path)), "__init__.py")
	if not os.path.exists(init):
		open(init, "w").close()


def _slug(name):
	return "".join(c.lower() if c.isalnum() else "_" for c in name).strip("_")


def build(module_dir, module, stamp, prefix, cards, charts):
	"""cards: (name, doctype, filters[list of [field, op, value]]); charts: dicts with name, doctype, kind, ...
	Writes the standard documents under module_dir and returns (content blocks, workspace number-card rows, workspace chart rows)."""
	blocks, nc_rows, ch_rows = [], [], []
	for i, (name, doctype, flt) in enumerate(cards):
		_dump(os.path.join(module_dir, "number_card", _slug(name), _slug(name) + ".json"), {
			**OWNER, "creation": stamp, "modified": stamp, "doctype": "Number Card", "document_type": doctype, "dynamic_filters_json": "[]",
			"filters_json": json.dumps([[doctype, f, op, v] for f, op, v in flt]), "function": "Count", "idx": 0, "is_public": 1, "is_standard": 1,
			"label": name, "module": module, "name": name, "show_percentage_stats": 1, "stats_time_interval": "Weekly", "type": "Document Type"})
		nc_rows.append({"number_card_name": name, "label": name})
		blocks.append({"id": f"{prefix}_nc_{i}", "type": "number_card", "data": {"number_card_name": name, "col": 3}})
	for i, c in enumerate(charts):
		d = {**OWNER, "creation": stamp, "modified": stamp, "doctype": "Dashboard Chart", "chart_name": c["name"], "name": c["name"],
		     "document_type": c["doctype"], "filters_json": "[]", "idx": 0, "is_public": 1, "is_standard": 1, "module": module,
		     "type": c["type"], "roles": []}
		if c["kind"] == "group":
			d.update({"chart_type": "Group By", "group_by_type": "Count", "group_by_based_on": c["by"], "number_of_groups": 12, "timeseries": 0})
		else:
			d.update({"chart_type": c["kind"], "based_on": c["date"], "timeseries": 1, "timespan": c["timespan"], "time_interval": c["interval"]})
			if c["kind"] == "Sum":
				d["value_based_on"] = c["value"]
		_dump(os.path.join(module_dir, "dashboard_chart", _slug(c["name"]), _slug(c["name"]) + ".json"), d)
		ch_rows.append({"chart_name": c["name"], "label": c["name"]})
		blocks.append({"id": f"{prefix}_ch_{i}", "type": "chart", "data": {"chart_name": c["name"], "col": c.get("col", 6)}})
	return blocks, nc_rows, ch_rows
