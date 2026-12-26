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
	for path in glob.glob(os.path.join(PKG, "laundry", "doctype", "*", "*.json")):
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
	assert 'version__ = "0.4.1"' in _src("__init__.py")


def test_a_saved_row_keeps_its_own_price_and_flow():
	src = _src("laundry", "doctype", "laundry_order", "laundry_order.py")
	assert "o.category, o.pricing_method" in src and "float(o.rate or 0)" in src


def test_system_fields_cannot_be_written_from_a_form_or_the_api():
	src = _src("laundry", "doctype", "laundry_order", "laundry_order.py")
	assert 'CODE_FIELDS = ("pickup_code", "delivery_code")' in src
	assert 'SYSTEM_FIELDS = ("cancelled", "sales_invoice", "package_pieces_used", "ready_on", "picked_up_on", "delivered_on", "channel", *LOCK_FIELDS, *CODE_FIELDS)' in src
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


# ---- customer and staff portal
PORTAL = "portal.py"
CUSTOMER_ENDPOINTS = (
	"portal_profile", "portal_services", "portal_quote", "portal_create_order",
	"portal_orders", "portal_order", "portal_cancel_order",
)
STAFF_ENDPOINTS = ("staff_dashboard", "staff_trip", "staff_complete_stop", "staff_fail_stop")


def _norm(node):
	return ast.unparse(node).replace('"', "'")


def test_portal_endpoints_are_all_post_only():
	tree = ast.parse(_src(PORTAL))
	exposed = [
		n for n in tree.body if isinstance(n, ast.FunctionDef)
		and any("whitelist" in _norm(d) for d in n.decorator_list)
	]
	assert {n.name for n in exposed} == set(CUSTOMER_ENDPOINTS) | set(STAFF_ENDPOINTS)
	for node in exposed:
		decorator = node.decorator_list[0]
		methods = next((k.value for k in decorator.keywords if k.arg == "methods"), None)
		assert isinstance(methods, ast.List) and [e.value for e in methods.elts] == ["POST"], node.name


def test_customer_portal_keeps_ownership_prices_and_cancel_rules_on_the_server():
	create = _fn("portal_create_order", PORTAL)
	body = _norm(create)
	assert "rules.quote(" in body and "flags.portal_order = True" in body
	for forbidden in ("rate", "amount", "price", "discount", "express", "total", "subtotal", "delivery_fee"):
		assert forbidden not in [a.arg for a in create.args.args], forbidden
	for name in ("portal_order", "portal_cancel_order"):
		assert "_own_order(" in _norm(_fn(name, PORTAL)), name
	cancel = _norm(_fn("portal_cancel_order", PORTAL))
	assert "rules.can_cancel(" in cancel and "flags.cancelling = True" in cancel and "for_update=True" in cancel
	src = _src(PORTAL)
	assert "rules.reveal(" in src and "get_password(" in src
	for name in CUSTOMER_ENDPOINTS:
		assert "_portal_ready()" in _norm(_fn(name, PORTAL)), name
	for name in ("portal_profile", "portal_quote", "portal_create_order", "portal_orders", "portal_order", "portal_cancel_order"):
		assert "_logged_in()" in _norm(_fn(name, PORTAL)), name


def test_staff_portal_checks_the_driver_role_and_the_trip_and_never_sends_codes_back():
	for name in STAFF_ENDPOINTS:
		body = _norm(_fn(name, PORTAL))
		assert "_staff()" in body, name
		assert "POST" in _norm(_fn(name, PORTAL).decorator_list[0]), name
	for name in ("staff_trip", "staff_complete_stop", "staff_fail_stop"):
		assert "has_permission('Laundry Trip'" in _norm(_fn(name, PORTAL)), name
	for name in ("_trip_payload", "_stop_payload", "staff_dashboard"):
		body = _norm(_fn(name, PORTAL))
		for leak in ("pickup_code", "delivery_code", "get_password"):
			assert leak not in body, (name, leak)
	complete = _norm(_fn("staff_complete_stop", PORTAL))
	assert "handovers.code_matches(" in complete and "handovers.stop_blocker(" in complete
	assert "for_update=True" in complete and "frappe.cache()" not in complete  # the lock lives in the database
	assert "'Manager Override'" in complete and "'Handover Code'" in complete
	assert "flags.handover_verification" in complete
	fail = _norm(_fn("staff_fail_stop", PORTAL))
	assert "handovers.fail_blocker(" in fail and "for_update=True" in fail
	staff = _norm(_fn("_staff", PORTAL))
	assert "'Laundry Driver'" in staff and "MANAGERS" in staff


def test_handover_codes_are_hidden_encrypted_and_every_finished_stop_leaves_a_handover_record():
	order = json.load(open(os.path.join(PKG, "laundry", "doctype", "laundry_order", "laundry_order.json"), encoding="utf-8"))
	fields = {f["fieldname"]: f for f in order["fields"]}
	for name in ("pickup_code", "delivery_code"):
		assert fields[name]["fieldtype"] == "Password" and fields[name].get("hidden") == 1, name
	trip_stop = json.load(open(os.path.join(PKG, "laundry", "doctype", "laundry_trip_stop", "laundry_trip_stop.json"), encoding="utf-8"))
	stop_fields = {f["fieldname"]: f for f in trip_stop["fields"]}
	assert stop_fields["verified_by"]["options"] == "Handover Code\nManager Override\nBack Office"
	assert stop_fields["recipient_name"]["fieldtype"] == "Data" and stop_fields["proof_photo"]["fieldtype"] == "Attach Image"
	handover = json.load(open(os.path.join(PKG, "laundry", "doctype", "laundry_handover", "laundry_handover.json"), encoding="utf-8"))
	assert handover["autoname"] == "format:LH-{YYYY}-{#####}" and handover.get("istable", 0) == 0
	assert {
		"order", "trip", "trip_stop", "customer", "customer_name", "kind", "result", "happened_at",
		"handed_by", "received_by", "verified_by", "proof_photo", "note",
	} <= {f["fieldname"] for f in handover["fields"]}
	trip = _src("laundry", "doctype", "laundry_trip", "laundry_trip.py")
	assert "_record_handovers" in trip and '"Laundry Handover"' in trip and "handover_verification" in trip
	assert "A completed stop cannot be changed" in trip and "picked_up_on" in trip
	src = _src("laundry", "doctype", "laundry_order", "laundry_order.py")
	assert "new_code(secrets.randbelow)" in src and "is_dummy_password" not in src
	assert "self.set(f, before.get(f) or" in src


def test_portal_pages_are_standalone_arabic_login_only_and_use_the_csrf_comment():
	for html_name, module_name, script in (
		("laundry.html", "laundry.py", "customer.js"),
		("laundry-staff.html", "laundry_staff.py", "staff.js"),
	):
		html = _src("www", html_name)
		assert 'lang="ar"' in html and 'dir="rtl"' in html, html_name
		assert "<!-- csrf_token -->" in html, html_name
		assert html.index("window.frappe = window.frappe || {};") < html.index("<!-- csrf_token -->"), html_name
		assert "window.frappe._messages = {{ portal_i18n | tojson }}" in html, html_name
		assert "/assets/ledgerx_laundry/portal/portal.js" in html and f"/assets/ledgerx_laundry/portal/{script}" in html
		assert "/assets/ledgerx_laundry/portal/portal.css" in html
		module = _src("www", module_name)
		assert "no_cache = 1" in module and "prepare_page" in module, module_name
	page = _src("utils", "portal_page.py")
	assert "frappe.local.flags.redirect_location = f\"/login?{urlencode({'redirect-to': frappe.request.path})}\"" in page
	assert "raise frappe.Redirect" in page and "get_csrf_token()" in page and "context.no_cache = 1" in page
	assert 'get_translations_from_apps("ar", apps=["ledgerx_laundry"])' in page
	assert "frappe.session.user == \"Guest\"" in page
	for asset in ("portal.css", "portal.js", "customer.js", "staff.js"):
		assert os.path.exists(os.path.join(PKG, "public", "portal", asset)), asset


def test_portal_scripts_only_post_with_the_csrf_header_and_never_inject_html():
	src = _src("public", "portal", "portal.js")
	assert '"X-Frappe-CSRF-Token"' in src and 'method: "POST"' in src
	assert "/api/method/ledgerx_laundry.portal." in src and "/api/method/upload_file" in src
	assert "innerHTML" not in src and "document.write" not in src
	for js in ("customer.js", "staff.js"):
		text = _src("public", "portal", js)
		assert "innerHTML" not in text and "document.write" not in text and "eval(" not in text, js
		assert "fetch(" not in text, js  # all calls go through the shared POST helper
	staff = _src("public", "portal", "staff.js")
	assert "code" in staff and "Manager Override" in staff and "override_reason" in staff
	customer = _src("public", "portal", "customer.js")
	assert "portal_create_order" in customer and "portal_quote" in customer and "portal_cancel_order" in customer


def test_the_portal_fee_and_brand_come_from_laundry_settings():
	settings = json.load(open(os.path.join(PKG, "laundry", "doctype", "laundry_settings", "laundry_settings.json"), encoding="utf-8"))
	fields = {f["fieldname"]: f for f in settings["fields"]}
	assert fields["portal_enabled"]["default"] == "1" and fields["portal_auto_create_customer"]["default"] == "1"
	assert fields["portal_delivery_fee"]["fieldtype"] == "Currency" and fields["portal_brand_name"]["fieldtype"] == "Data"
	assert "_brand(settings)" in _src(PORTAL) and "settings.portal_delivery_fee" in _src(PORTAL)
	assert "advisory_lock" in _src(PORTAL) and 'user_type") != "Website User"' in _src(PORTAL)


# ---- review round: permissions, privacy and the handover lock
def _json(*p):
	with open(os.path.join(PKG, *p), encoding="utf-8") as fh:
		return json.load(fh)


def test_a_driver_sees_only_the_orders_and_handovers_of_their_own_trips():
	hooks = _src("hooks.py")
	for dt in ("Laundry Order", "Laundry Handover"):
		assert hooks.count(f'"{dt}"') >= 2, dt  # a query condition and a document check
	perms = _src("permissions.py")
	for fn in ("order_query", "order_has_permission", "handover_query", "handover_has_permission"):
		assert f"def {fn}(" in perms, fn
	assert "Laundry Trip Stop" in _norm(_fn("order_query", "permissions.py"))
	assert "driver" in _norm(_fn("order_has_permission", "permissions.py"))
	assert "driver" in _norm(_fn("handover_query", "permissions.py"))


def test_customer_creation_commits_inside_the_lock_and_never_replaces_a_disabled_customer():
	body = _norm(_fn("_ensure_customer", PORTAL))
	assert "frappe.db.commit()" in body, "the second request must see the first one's customer"
	assert body.index("frappe.db.commit()") > body.index("doc.insert(")
	assert "_linked_customers(user)" in body, "a blocked customer must not get a fresh clean record"
	assert "def _linked_customers(" in _src(PORTAL)
	assert "Selling Settings" in _norm(_fn("_ensure_customer", PORTAL))  # defaults, not whatever group sorts first


def test_a_missing_order_and_someone_elses_order_look_the_same():
	body = _norm(_fn("_own_order", PORTAL))
	assert body.count("frappe.throw(") == 1 and "PermissionError" not in body


def test_staff_internal_notes_never_reach_the_customer():
	detail = _norm(_fn("_order_detail", PORTAL))
	assert "doc.notes" not in detail and "doc.customer_note" in detail
	create = _norm(_fn("portal_create_order", PORTAL))
	assert "'customer_note'" in create or "customer_note=" in create
	fields = {f["fieldname"]: f for f in _json("laundry", "doctype", "laundry_order", "laundry_order.json")["fields"]}
	assert fields["customer_note"]["fieldtype"] == "Small Text"


def test_a_driver_can_only_act_on_their_own_trip_even_with_a_second_role():
	for name in ("staff_trip", "staff_complete_stop", "staff_fail_stop"):
		assert "_own_trip(" in _norm(_fn(name, PORTAL)), name
	body = _norm(_fn("_own_trip", PORTAL))
	assert "is_manager" in body and "driver" in body and "PermissionError" in body


def test_the_wrong_code_counter_is_stored_on_the_order_and_survives_the_failed_request():
	complete = _norm(_fn("staff_complete_stop", PORTAL))
	assert "handovers.record_failure(" in complete and "frappe.db.set_value('Laundry Order'" in complete
	assert complete.index("frappe.db.commit()") < complete.index("The handover code is not correct")
	assert "add_comment(" in complete, "every wrong code leaves an audit line (never the code itself)"
	fields = {f["fieldname"]: f for f in _json("laundry", "doctype", "laundry_order", "laundry_order.json")["fields"]}
	for name in ("pickup_failures", "pickup_locked_until", "delivery_failures", "delivery_locked_until"):
		assert fields[name].get("hidden") == 1 and fields[name].get("read_only") == 1, name
	order_py = _src("laundry", "doctype", "laundry_order", "laundry_order.py")
	assert "pickup_failures" in order_py and "delivery_locked_until" in order_py  # owned by the system


def test_the_proof_photo_must_be_a_private_file_attached_to_this_trip():
	body = _norm(_fn("_proof_photo", PORTAL))
	assert "/private/files/" in body and "attached_to_name" in body and "attached_to_doctype" in body
	for caller in ("staff_complete_stop", "staff_fail_stop"):
		assert "_proof_photo(proof_photo, user, " in _norm(_fn(caller, PORTAL)), caller


def test_a_manager_override_needs_a_real_reason_and_closed_stop_evidence_is_frozen():
	assert "len(reason) < 3" in _norm(_fn("staff_complete_stop", PORTAL))
	trip = _src("laundry", "doctype", "laundry_trip", "laundry_trip.py")
	assert "recipient_name" in trip.split("A completed stop cannot be changed")[0] or trip.count("A completed stop cannot be changed") >= 2


def test_the_order_and_handover_permission_functions_behave(monkeypatch):
	import importlib
	import sys
	import types

	state = {"roles": ["Laundry Driver"], "stops": {("LO-1", "driver@x.com")}, "trip_driver": {"LT-1": "driver@x.com"}}

	class _Db:
		@staticmethod
		def escape(v):
			return "'" + str(v).replace("'", "''") + "'"

		@staticmethod
		def sql(query, params=()):
			return [(1,)] if (params[0], params[1]) in state["stops"] else []

		@staticmethod
		def get_value(doctype, name, field):
			return state["trip_driver"].get(name)

	fake = types.ModuleType("frappe")
	fake.session = types.SimpleNamespace(user="driver@x.com")
	fake.get_roles = lambda user=None: state["roles"]
	fake.db = _Db
	roles = types.ModuleType("ledgerx_laundry.utils.roles")
	roles.MANAGERS = ("Laundry Admin", "Laundry Manager", "System Manager")
	roles.has_any = lambda r: False
	monkeypatch.setitem(sys.modules, "frappe", fake)
	monkeypatch.setitem(sys.modules, "ledgerx_laundry.utils.roles", roles)
	sys.modules.pop("ledgerx_laundry.permissions", None)
	perms = importlib.import_module("ledgerx_laundry.permissions")
	try:
		order = types.SimpleNamespace(name="LO-1")
		other = types.SimpleNamespace(name="LO-2")
		assert perms.order_has_permission(order) is True  # on this driver's trip
		assert perms.order_has_permission(other) is False  # somebody else's order
		assert perms.order_has_permission(types.SimpleNamespace(name=None)) is False
		assert "tabLaundry Trip Stop" in perms.order_query() and "'driver@x.com'" in perms.order_query()
		assert perms.handover_has_permission(types.SimpleNamespace(trip="LT-1")) is True
		assert perms.handover_has_permission(types.SimpleNamespace(trip="LT-9")) is False
		assert perms.handover_has_permission(types.SimpleNamespace(trip=None)) is False
		# a quote in the user name cannot break out of the SQL string
		assert "driver@x.com'' or 1=1" in perms.order_query("driver@x.com' or 1=1")
		state["roles"] = ["Laundry Driver", "Laundry Cashier"]
		assert perms.order_query() == "" and perms.order_has_permission(other) is True
		state["roles"] = ["Laundry Manager"]
		assert perms.handover_query() == "" and perms.handover_has_permission(types.SimpleNamespace(trip="LT-9")) is True
	finally:
		sys.modules.pop("ledgerx_laundry.permissions", None)


def test_mobile_workflow_builds_both_apps_and_links_match_readme():
	root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
	wf = open(os.path.join(root, ".github", "workflows", "android.yml"), encoding="utf-8").read()
	flavors = json.load(open(os.path.join(root, "mobile", "flavors.json"), encoding="utf-8"))
	readme = open(os.path.join(root, "mobile", "README.md"), encoding="utf-8").read()
	matrix = re.search(r"flavor: \[([^\]]+)\]", wf).group(1).replace(" ", "").split(",")
	assert sorted(matrix) == sorted(flavors), "every app in flavors.json must be built, and nothing else"
	assert "contents: write" in wf
	for uses in re.findall(r"uses: ([\w./-]+@[\w.]+)", wf):
		assert re.search(r"@v\d", uses), uses  # pinned to a major version
	paths = {k: v["path"] for k, v in flavors.items()}
	assert paths == {"customer": "/laundry", "driver": "/laundry-staff", "employee": "/my-hr", "salesman": "/salesman", "fleet": "/driver"}
	assert len({f["apkName"] for f in flavors.values()}) == len(flavors)
	for f in flavors.values():
		assert f["apkName"] in readme
