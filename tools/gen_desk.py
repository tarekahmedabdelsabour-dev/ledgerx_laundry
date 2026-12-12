"""Writes the workspace, sidebar, dock and icon files for the Laundry tile (route /desk/laundry).
Run from the repo root: python3 tools/gen_desk.py"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "ledgerx_laundry")
STAMP = "2026-12-12 07:00:00.000000"
APP, MODULE, TITLE = "ledgerx_laundry", "Laundry", "Laundry"

# (label, link_to, link_type, icon, report_ref_doctype)
ITEMS = [
	("Laundry Order", "Laundry Order", "DocType", "shirt", None),
	("Laundry Trip", "Laundry Trip", "DocType", "truck", None),
	("Laundry Customer Package", "Laundry Customer Package", "DocType", "ticket", None),
	("Pieces by Stage", "Pieces by Stage", "Report", "layers", "Laundry Order"),
	("Ready Not Collected", "Ready Not Collected", "Report", "clock", "Laundry Order"),
	("Laundry Service", "Laundry Service", "DocType", "tag", None),
	("Laundry Package", "Laundry Package", "DocType", "package", None),
	("Laundry Settings", "Laundry Settings", "DocType", "settings", None),
]


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dash  # noqa: E402

CARDS = [('Laundry Orders Received', 'Laundry Order', [('status', '=', 'Received')]), ('Laundry Orders In Progress', 'Laundry Order', [('status', '=', 'In Progress')]), ('Laundry Orders Ready', 'Laundry Order', [('status', '=', 'Ready')]), ('Laundry Orders With Problems', 'Laundry Order', [('status', '=', 'Has Problem')])]
CHARTS = [{'name': 'Laundry Orders by Status', 'doctype': 'Laundry Order', 'kind': 'group', 'by': 'status', 'type': 'Donut'}, {'name': 'Laundry Orders per Day', 'doctype': 'Laundry Order', 'kind': 'Count', 'date': 'received_on', 'timespan': 'Last Month', 'interval': 'Daily', 'type': 'Bar'}, {'name': 'Laundry Sales per Week', 'doctype': 'Laundry Order', 'kind': 'Sum', 'date': 'received_on', 'value': 'total', 'timespan': 'Last Quarter', 'interval': 'Weekly', 'type': 'Line', 'col': 12}]


def dump(path, data):
	os.makedirs(os.path.dirname(path), exist_ok=True)
	with open(path, "w", encoding="utf-8") as fh:
		json.dump(data, fh, indent=1, ensure_ascii=False)
		fh.write("\n")


def shortcuts():
	out = []
	for label, link, kind, _icon, ref in ITEMS:
		s = {"label": label, "link_to": link, "type": kind}
		if kind == "DocType":
			s["doc_view"] = "List"
		else:
			s["report_ref_doctype"] = ref
		out.append(s)
	return out


content = [{"id": "ln_header", "type": "header", "data": {"text": '<span class="h4"><b>Laundry</b></span>', "col": 12}}]
dash_blocks, nc_rows, ch_rows = dash.build(os.path.join(PKG, "laundry"), MODULE, STAMP, "ln", CARDS, CHARTS)
content.extend(dash_blocks)
for i, (label, *_rest) in enumerate(ITEMS):
	content.append({"id": f"ln_sc_{i}", "type": "shortcut", "data": {"shortcut_name": label, "col": 3}})

dump(os.path.join(PKG, "laundry", "workspace", "laundry", "laundry.json"), {
	"charts": ch_rows, "content": json.dumps(content), "creation": STAMP, "custom_blocks": [], "docstatus": 0, "doctype": "Workspace",
	"for_user": "", "hide_custom": 1, "icon": "shirt", "idx": 1, "is_hidden": 0, "label": TITLE, "title": TITLE, "type": "Workspace", "standard": 1, "links": [],
	"modified": STAMP, "modified_by": "Administrator", "module": MODULE, "name": TITLE, "number_cards": nc_rows,
	"owner": "Administrator", "parent_page": "", "public": 1, "quick_lists": [], "roles": [], "sequence_id": 32.0,
	"shortcuts": shortcuts(),
})

items = [{"child": 0, "collapsible": 1, "doctype": "Sidebar Item", "icon": "house", "idx": 1, "indent": 0, "keep_closed": 0,
          "label": "Home", "link_to": TITLE, "link_type": "Workspace", "parentfield": "items", "parenttype": "Sidebar",
          "show_arrow": 0, "type": "Link"}]
for n, (label, link, kind, icon, _ref) in enumerate(ITEMS, start=2):
	items.append({"child": 0, "collapsible": 1, "doctype": "Sidebar Item", "icon": icon, "idx": n, "indent": 0, "keep_closed": 0,
	              "label": label, "link_to": link, "link_type": kind, "parentfield": "items", "parenttype": "Sidebar",
	              "show_arrow": 0, "type": "Link"})
dump(os.path.join(PKG, "sidebar", "laundry", "laundry.json"), {
	"app": APP, "doctype": "Sidebar", "header_icon": "shirt", "items": items, "module": MODULE, "name": TITLE,
	"standard": 1, "title": TITLE,
})

dump(os.path.join(PKG, "dock", APP, APP + ".json"), {
	"app": APP, "creation": STAMP, "docstatus": 0, "doctype": "Dock", "idx": 0,
	"items": [{"added": 0, "hidden": 0, "icon": "shirt-soft", "link_to": TITLE, "link_type": "Sidebar", "title": TITLE}],
	"modified": STAMP, "modified_by": "Administrator", "name": APP, "owner": "Administrator", "standard": 1,
})

os.makedirs(os.path.join(PKG, "public", "icons"), exist_ok=True)
with open(os.path.join(PKG, "public", "icons", "module-icons.svg"), "w", encoding="utf-8") as fh:
	fh.write('''<?xml version="1.0" encoding="UTF-8"?>
<svg id="ledgerx-laundry-symbols" aria-hidden="true" style="display: none;" class="icon" xmlns="http://www.w3.org/2000/svg">
	<style>.lx-l{fill:var(--duotone-light,#cbd5e1);stroke:none}.lx-d{fill:none;stroke:var(--duotone-dark,#475569);stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round}</style>
	<symbol id="icon-shirt-soft" viewBox="0 0 24 24"><rect x="2" y="3" width="20" height="18" rx="5" class="lx-l"/><path d="M8 4l-5 3 2 4 3-1v10h8V10l3 1 2-4-5-3a4 4 0 01-8 0z" class="lx-d"/></symbol>
</svg>
''')
