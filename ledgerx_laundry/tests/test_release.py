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
	assert 'version__ = "0.1.0"' in _src("__init__.py")
