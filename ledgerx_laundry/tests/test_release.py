import ast
import csv
import glob
import json
import os
import re

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _src(*p):
	with open(os.path.join(PKG, *p), encoding="utf-8") as fh:
		return fh.read()


def _arabic():
	with open(os.path.join(PKG, "translations", "ar.csv"), encoding="utf-8", newline="") as fh:
		return {r[0] for r in csv.reader(fh) if len(r) >= 2 and r[1].strip()}


def _fn(name, file="api.py"):
	return next(n for n in ast.parse(_src(file)).body if isinstance(n, ast.FunctionDef) and n.name == name)


def test_every_doctype_string_has_arabic():
	ar, missing = _arabic(), set()
	for path in glob.glob(os.path.join(PKG, "trade", "doctype", "*", "*.json")):
		doc = json.load(open(path, encoding="utf-8"))
		strings = {doc["name"]}
		for f in doc["fields"]:
			for k in ("label", "description"):
				if f.get(k):
					strings.add(f[k])
			if f["fieldtype"] == "Select":
				strings.update(o for o in (f.get("options") or "").split("\n") if o)
		missing |= {s for s in strings if s not in ar}
	assert not missing, sorted(missing)


def test_every_message_in_code_has_arabic():
	ar, missing = _arabic(), set()
	for path in glob.glob(os.path.join(PKG, "**", "*.py"), recursive=True):
		if "/tests/" in path or "/seed/" in path:
			continue
		for node in ast.walk(ast.parse(open(path, encoding="utf-8").read())):
			if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "_" and node.args \
					and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
				if node.args[0].value not in ar:
					missing.add(node.args[0].value)
	for path in glob.glob(os.path.join(PKG, "**", "*.js"), recursive=True):
		missing |= {m for m in re.findall(r'__\("([^"]+)"', open(path, encoding="utf-8").read()) if m not in ar}
	assert not missing, sorted(missing)


def test_every_write_endpoint_is_post():
	for name in ("move_pieces_api", "scan_tag", "create_invoice", "invoice_package", "cancel_order"):
		assert "POST" in ast.unparse(_fn(name).decorator_list[0]), name


def test_every_endpoint_checks_the_role_and_the_record():
	for name in ("move_pieces_api", "scan_tag", "create_invoice", "invoice_package", "cancel_order"):
		body = ast.unparse(_fn(name))
		assert "_need(" in body and "has_permission(" in body, name


def test_invoicing_locks_the_order_and_stays_a_draft():
	for name in ("create_invoice", "invoice_package"):
		node = _fn(name)
		body = ast.unparse(node)
		assert "for_update=True" in body, name
		calls = {n.func.attr for n in ast.walk(node) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
		assert "submit" not in calls and "insert" in calls, name


def test_no_price_percentage_or_turnaround_is_hard_coded():
	for path in glob.glob(os.path.join(PKG, "**", "*.py"), recursive=True):
		if "/tests/" in path:
			continue
		for node in ast.walk(ast.parse(open(path, encoding="utf-8").read())):
			if isinstance(node, ast.Name) and re.search(r"(PRICE|RATE|EXPRESS|SURCHARGE|TURNAROUND|DISCOUNT)_?(PCT|PERCENT|AMOUNT)?$", node.id):
				raise AssertionError((path, node.id))


def test_daily_task_isolates_each_reminder():
	body = ast.unparse(_fn("daily", "tasks.py"))
	assert "try" in body and "log_error" in body


def test_stages_change_only_through_the_move_flag():
	src = _src("laundry", "doctype", "laundry_order", "laundry_order.py")
	assert "flags.stage_move" in src and "move a piece with the scan action" in src
	assert "flags.stage_move = True" in _src("service.py")


def test_package_pieces_are_taken_under_a_row_lock_and_never_below_zero():
	src = _src("laundry", "doctype", "laundry_order", "laundry_order.py")
	assert "for_update=True" in src and "if left < 0" in src


def test_version_bumped():
	assert 'version__ = "0.3.0"' in _src("__init__.py")


def test_a_saved_row_keeps_its_own_price_and_flow():
	src = _src("laundry", "doctype", "laundry_order", "laundry_order.py")
	assert "o.category, o.pricing_method" in src and "float(o.rate or 0)" in src


def test_system_fields_cannot_be_written_from_a_form_or_the_api():
	src = _src("laundry", "doctype", "laundry_order", "laundry_order.py")
	assert 'SYSTEM_FIELDS = ("cancelled", "sales_invoice", "package_pieces_used", "ready_on")' in src
	assert "r.tag = old.get(r.name)" in src and "flags.cancelling" in src
	assert "flags.cancelling = True" in _src("api.py")


def test_deleting_an_order_gives_its_package_pieces_back():
	assert "def on_trash" in _src("laundry", "doctype", "laundry_order", "laundry_order.py")


def test_an_invoiced_order_keeps_the_amounts_on_its_invoice():
	src = _src("laundry", "doctype", "laundry_order", "laundry_order.py")
	assert 'for f in ("subtotal", "express_amount", "discount", "delivery_fee", "total")' in src


def test_the_discount_permission_is_checked_before_totals_cap_it():
	src = _src("laundry", "doctype", "laundry_order", "laundry_order.py")
	assert src.index("self._discount_rule(before)") < src.index("self._totals(before)")


def test_cancelling_removes_the_draft_invoice():
	body = ast.unparse(_fn("cancel_order"))
	assert "delete_doc('Sales Invoice'" in body


def test_a_driver_sees_only_their_own_trips():
	assert "ledgerx_laundry.permissions.trip_query" in _src("hooks.py")


def test_every_workspace_has_the_fields_frappe_16_needs_to_show_its_home_page():
	for path in glob.glob(os.path.join(PKG, "**", "workspace", "*", "*.json"), recursive=True):
		d = json.load(open(path, encoding="utf-8"))
		assert d.get("title") == d.get("label") == d.get("name"), path
		assert d.get("type") == "Workspace" and d.get("standard") == 1, path


def test_every_dashboard_block_has_its_card_or_chart_file_and_arabic_name():
	ar = _arabic()
	for path in glob.glob(os.path.join(PKG, "**", "workspace", "*", "*.json"), recursive=True):
		ws = json.load(open(path, encoding="utf-8"))
		module_dir = os.path.dirname(os.path.dirname(os.path.dirname(path)))
		blocks = json.loads(ws["content"])
		kinds = {"number_card": ("number_card", "number_card_name", "Number Card"), "chart": ("dashboard_chart", "chart_name", "Dashboard Chart")}
		for b in blocks:
			if b["type"] not in kinds:
				continue
			folder, key, doctype = kinds[b["type"]]
			name = b["data"][key]
			slug = "".join(c.lower() if c.isalnum() else "_" for c in name).strip("_")
			doc = json.load(open(os.path.join(module_dir, folder, slug, slug + ".json"), encoding="utf-8"))
			assert doc["doctype"] == doctype and doc["name"] == name and doc["is_standard"] == 1 and doc["is_public"] == 1, name
			assert name in ar, name
			if doctype == "Dashboard Chart" and doc["chart_type"] == "Group By":
				assert doc["number_of_groups"] > 0, name
		assert {r["number_card_name"] for r in ws["number_cards"]} == {b["data"]["number_card_name"] for b in blocks if b["type"] == "number_card"}
		assert {r["chart_name"] for r in ws["charts"]} == {b["data"]["chart_name"] for b in blocks if b["type"] == "chart"}


def test_linking_is_limited_to_known_documents_and_checks_access():
	src = _src("laundry", "doctype", "laundry_order", "laundry_order.py")
	assert "r.reference_doctype not in LINKABLE" in src and "has_permission(r.reference_doctype" in src and "self._links()" in src


def test_crm_and_chat_endpoints_are_posts_with_permission_checks():
	for name in ("customer_from_crm", "open_order_chat"):
		node = _fn(name)
		assert "POST" in ast.unparse(node.decorator_list[0]), name
		assert "has_permission(" in ast.unparse(node), name


def test_the_invoice_shows_its_order_and_package():
	assert 'fieldname": "laundry_order"' in _src("install.py") and 'fieldname": "laundry_customer_package"' in _src("install.py")
	assert "ensure_custom_fields" in _src("install.py").split("STEPS =")[1]
	body = _src("api.py")
	assert '_backlink("laundry_order"' in body and '_backlink("laundry_customer_package"' in body


def test_a_driver_is_tied_to_the_hr_record_and_calendars_exist():
	assert "_employee_of(self.driver)" in _src("laundry", "doctype", "laundry_trip", "laundry_trip.py")
	for rel in (("laundry_order", "laundry_order_calendar.js"), ("laundry_trip", "laundry_trip_calendar.js")):
		assert os.path.exists(os.path.join(PKG, "laundry", "doctype", *rel))


def test_every_sidebar_label_has_arabic():
	ar = _arabic()
	for path in glob.glob(os.path.join(PKG, "**", "sidebar", "*", "*.json"), recursive=True):
		for item in json.load(open(path, encoding="utf-8")).get("items", []):
			label = item.get("label")
			assert label == "Home" or label in ar, label


def test_scan_handler_is_registered_read_only_and_translated():
	assert 'ledgerx_scan_handlers = ["ledgerx_laundry.scan.handle"]' in _src("hooks.py")
	src = _src("scan.py")
	for bad in ("insert(", "save(", "set_value", "db.sql", "ignore_permissions", "submit("):
		assert bad not in src, bad
	rows = {r[0] for r in csv.reader(open(os.path.join(PKG, "translations", "ar.csv"), encoding="utf-8")) if r}
	for s in re.findall(r'_\("([^"]+)"\)', src):
		assert s in rows, s
