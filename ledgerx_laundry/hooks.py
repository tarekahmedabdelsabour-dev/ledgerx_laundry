from ledgerx_laundry import __version__ as app_version  # noqa: F401

app_name = "ledgerx_laundry"
app_title = "LedgerX Laundry"
app_publisher = "LedgerX"
app_description = "Laundry and carpet cleaning for LedgerX: orders, tagged pieces with stages, pricing by piece, kilo or square metre, prepaid packages, pickup and delivery"
app_email = "hello@ledgerx.local"
app_license = "mit"

required_apps = ["erpnext"]

add_to_apps_screen = [
	{
		"name": "ledgerx_laundry",
		"logo": "/assets/ledgerx/images/apps/laundry.svg",
		"title": "Laundry",
		"route": "/desk/laundry",
		"has_permission": "ledgerx_laundry.install.check_app_permission",
	}
]

after_install = "ledgerx_laundry.install.after_install"
after_migrate = "ledgerx_laundry.install.after_migrate"

scheduler_events = {"daily": ["ledgerx_laundry.tasks.daily"]}
app_include_icons = ["/assets/ledgerx_laundry/icons/module-icons.svg"]

permission_query_conditions = {
	"Laundry Trip": "ledgerx_laundry.permissions.trip_query",
	"Laundry Order": "ledgerx_laundry.permissions.order_query",
	"Laundry Handover": "ledgerx_laundry.permissions.handover_query",
}
has_permission = {
	"Laundry Trip": "ledgerx_laundry.permissions.trip_has_permission",
	"Laundry Order": "ledgerx_laundry.permissions.order_has_permission",
	"Laundry Handover": "ledgerx_laundry.permissions.handover_has_permission",
}
ledgerx_scan_handlers = ["ledgerx_laundry.scan.handle"]

override_doctype_dashboards = {
	"Customer": "ledgerx_laundry.overrides.customer",
	"Sales Invoice": "ledgerx_laundry.overrides.sales_invoice",
}
