"""Field specs for every Laundry DocType. See gen.py."""


def F(fieldname, ftype, label, **o):
	return ("F", fieldname, ftype, label, o)


def S(label="", **o):
	return ("S", label, o)


def C(**o):
	return ("C", o)


DOCTYPES = []
EXTRA_STRINGS = []

CATEGORIES = "Clothes\nHousehold\nCarpet"
METHODS = "Per Piece\nPer Kilo\nPer Square Metre"
STAGES = "Received\nSorting\nWashing\nDrying\nIroning\nFinishing\nQuality Check\nReady\nDelivered\nProblem"
ORDER_STATUS = "Draft\nReceived\nIn Progress\nHas Problem\nReady\nDelivered\nCancelled"

# --------------------------------------------------------------------------- master data
DOCTYPES.append(dict(
	name="Laundry Service", autoname="field:service_name", title_field="service_name", icon="fa fa-tint",
	search_fields="service_name,category", perms="master",
	fields=[
		F("service_name", "Data", "Service Name", reqd=1, unique=1, in_list_view=1),
		F("category", "Select", "Category", reqd=1, in_list_view=1, options=CATEGORIES),
		F("pricing_method", "Select", "Pricing Method", reqd=1, in_list_view=1, options=METHODS, default="Per Piece"),
		F("rate", "Currency", "Rate", reqd=1, in_list_view=1, description="Price of one piece, one kilo or one square metre, as the method says. Type your own price."),
		F("item", "Link", "Invoice Item", options="Item", reqd=1, description="The ERPNext item used on the invoice for this service."),
		F("enabled", "Check", "Enabled", default="1", in_list_view=1),
	],
))

DOCTYPES.append(dict(
	name="Laundry Package", autoname="field:package_name", title_field="package_name", icon="fa fa-tags",
	search_fields="package_name", perms="master",
	fields=[
		F("package_name", "Data", "Package Name", reqd=1, unique=1, in_list_view=1),
		F("pieces", "Int", "Pieces", reqd=1, in_list_view=1),
		F("valid_days", "Int", "Valid For Days", description="Empty or 0 = no expiry."),
		F("price", "Currency", "Price", reqd=1, in_list_view=1),
		F("enabled", "Check", "Enabled", default="1", in_list_view=1),
	],
))

DOCTYPES.append(dict(
	name="Laundry Settings", single=True, perms="settings", icon="fa fa-cog",
	fields=[
		F("company", "Link", "Company", options="Company", reqd=1),
		S("Billing", name="billing_section"),
		F("express_percentage", "Percent", "Express Surcharge %", description="Added to an express order. Empty = no surcharge."),
		F("express_item", "Link", "Express Invoice Item", options="Item", description="Needed to invoice an express surcharge."),
		F("delivery_item", "Link", "Delivery Invoice Item", options="Item", description="Needed to invoice a delivery fee."),
		F("package_item", "Link", "Package Invoice Item", options="Item", description="Needed to invoice the sale of a package."),
		S("Customer Portal", name="portal_section"),
		F("portal_enabled", "Check", "Customer Portal Enabled", default="1"),
		F("portal_auto_create_customer", "Check", "Create Customer for New Portal Users", default="1"),
		F("portal_brand_name", "Data", "Portal Brand Name", description="Shown at the top of the customer portal. Empty = LedgerX Laundry."),
		F("portal_delivery_fee", "Currency", "Home Pickup and Delivery Fee", description="Added to website orders that ask for home pickup and delivery. Empty or 0 = no fee."),
		S("Reminders", name="reminders_section"),
		F("reminders_enabled", "Check", "Daily Reminders", default="1"),
		F("collect_alert_days", "Int", "Remind When Ready and Not Collected For Days", description="Empty or 0 = no reminder."),
		F("seeded", "Check", "Seeded", hidden=1, read_only=1, no_copy=1),
	],
))

# --------------------------------------------------------------------------- orders
DOCTYPES.append(dict(
	name="Laundry Order Item", istable=True,
	fields=[
		F("service", "Link", "Service", options="Laundry Service", reqd=1, in_list_view=1),
		F("description", "Data", "Description", in_list_view=1),
		F("category", "Data", "Category", read_only=1, fetch_from="service.category"),
		F("pricing_method", "Data", "Pricing Method", read_only=1, fetch_from="service.pricing_method"),
		F("qty", "Float", "Quantity", default="1", reqd=1, in_list_view=1),
		F("kilos", "Float", "Kilos"),
		F("length", "Float", "Length (m)"),
		F("width", "Float", "Width (m)"),
		F("area", "Float", "Area (m2)", read_only=1),
		F("rate", "Currency", "Rate", fetch_from="service.rate", in_list_view=1),
		F("amount", "Currency", "Amount", read_only=1, in_list_view=1),
		F("from_package", "Check", "Paid From Package", description="The pieces of this row are taken from the customer's package, not billed."),
		F("tag", "Data", "Tag", read_only=1, no_copy=1, in_list_view=1, description="Print this and attach it to the piece."),
		F("stage", "Select", "Stage", read_only=1, no_copy=1, default="Received", in_list_view=1, options=STAGES),
		F("condition_notes", "Small Text", "Condition at Intake", description="Stains, damage, missing buttons. This is the evidence if there is a dispute."),
		F("photo", "Attach Image", "Photo"),
	],
))

DOCTYPES.append(dict(
	name="Laundry Stage Event", istable=True,
	fields=[
		F("tag", "Data", "Tag", read_only=1, in_list_view=1),
		F("from_stage", "Data", "From", read_only=1, in_list_view=1),
		F("to_stage", "Data", "To", read_only=1, in_list_view=1),
		F("moved_by", "Link", "Moved By", options="User", read_only=1, in_list_view=1),
		F("moved_on", "Datetime", "When", read_only=1, in_list_view=1),
		F("note", "Data", "Note", read_only=1),
	],
))

DOCTYPES.append(dict(
	name="Laundry Customer Package", autoname="format:LCP-{YYYY}-{#####}", title_field="customer", icon="fa fa-ticket",
	search_fields="customer,package", perms="practice",
	fields=[
		F("customer", "Link", "Customer", options="Customer", reqd=1, in_list_view=1),
		F("package", "Link", "Package", options="Laundry Package", reqd=1, in_list_view=1),
		C(),
		F("pieces_total", "Int", "Pieces", read_only=1),
		F("pieces_left", "Int", "Pieces Left", read_only=1, in_list_view=1),
		F("expires_on", "Date", "Expires On", read_only=1, in_list_view=1),
		F("state", "Select", "State", read_only=1, in_list_view=1, options="Active\nExpired\nUsed Up"),
		S("Billing", name="billing_section"),
		F("price", "Currency", "Price", read_only=1),
		F("sales_invoice", "Link", "Sales Invoice", options="Sales Invoice", read_only=1, no_copy=1),
	],
))

DOCTYPES.append(dict(
	name="Laundry Order", autoname="format:LO-{YYYY}-{#####}", title_field="customer_name", icon="fa fa-shopping-basket",
	search_fields="customer,customer_name,status", perms="practice",
	fields=[
		F("customer", "Link", "Customer", options="Customer", reqd=1, in_list_view=1),
		F("customer_name", "Data", "Customer Name", read_only=1, fetch_from="customer.customer_name", in_list_view=1),
		F("contact_phone", "Data", "Contact Phone"),
		F("company", "Link", "Company", options="Company", reqd=1),
		C(),
		F("status", "Select", "Status", read_only=1, in_list_view=1, default="Draft", options=ORDER_STATUS, no_copy=1),
		F("channel", "Select", "Channel", read_only=1, default="Desk", options="Desk\nPortal", no_copy=1),
		F("source", "Select", "Source", default="Counter", options="Counter\nPickup"),
		F("fulfillment", "Select", "Fulfillment", default="Branch Drop-off", options="Branch Drop-off\nHome Pickup & Delivery"),
		F("received_on", "Datetime", "Received On", default="Now"),
		F("promised_on", "Datetime", "Promised For", in_list_view=1),
		F("express", "Check", "Express"),
		S("Delivery Details", name="delivery_section", collapsible=1),
		F("pickup_address", "Small Text", "Pickup Address"),
		F("delivery_address", "Small Text", "Delivery Address"),
		C(),
		F("picked_up_on", "Datetime", "Picked Up On", read_only=1, no_copy=1),
		F("delivered_on", "Datetime", "Delivered On", read_only=1, no_copy=1),
		F("pickup_code", "Password", "Pickup Code", read_only=1, hidden=1, no_copy=1),
		F("delivery_code", "Password", "Delivery Code", read_only=1, hidden=1, no_copy=1),
		F("pickup_failures", "Int", "Pickup Failures", read_only=1, hidden=1, no_copy=1),
		F("pickup_locked_until", "Float", "Pickup Locked Until", read_only=1, hidden=1, no_copy=1, precision="0"),
		F("delivery_failures", "Int", "Delivery Failures", read_only=1, hidden=1, no_copy=1),
		F("delivery_locked_until", "Float", "Delivery Locked Until", read_only=1, hidden=1, no_copy=1, precision="0"),
		S("Pieces", name="pieces_section"),
		F("items", "Table", "Pieces", options="Laundry Order Item", reqd=1),
		S("Totals", name="totals_section"),
		F("subtotal", "Currency", "Subtotal", read_only=1),
		F("express_amount", "Currency", "Express Surcharge", read_only=1),
		F("discount", "Currency", "Discount"),
		F("delivery_fee", "Currency", "Delivery Fee"),
		F("total", "Currency", "Total", read_only=1, in_list_view=1),
		C(),
		F("customer_package", "Link", "Customer Package", options="Laundry Customer Package", description="Pieces ticked 'Paid From Package' are taken from it."),
		F("package_pieces_used", "Int", "Package Pieces Taken", read_only=1, no_copy=1),
		F("sales_invoice", "Link", "Sales Invoice", options="Sales Invoice", read_only=1, no_copy=1),
		F("ready_on", "Datetime", "Ready On", read_only=1, no_copy=1),
		S("History", name="history_section", collapsible=1),
		F("events", "Table", "Stage History", options="Laundry Stage Event", read_only=1, no_copy=1),
		S("Linked Records", name="links_section", collapsible=1),
		F("links", "Table", "Linked Records", options="Laundry Order Link"),
		F("notes", "Small Text", "Notes"),
		F("customer_note", "Small Text", "Customer Note", read_only=1, no_copy=1, description="Written by the customer when ordering from the portal. Your own notes go in Notes, which the customer never sees."),
		F("cancelled", "Check", "Cancelled", read_only=1, no_copy=1, hidden=1),
	],
))

# --------------------------------------------------------------------------- trips
DOCTYPES.append(dict(
	name="Laundry Trip Stop", istable=True,
	fields=[
		F("order", "Link", "Order", options="Laundry Order", reqd=1, in_list_view=1),
		F("kind", "Select", "Type", reqd=1, in_list_view=1, options="Pickup\nDelivery"),
		F("address", "Small Text", "Address", in_list_view=1),
		F("window", "Data", "Time Window"),
		F("status", "Select", "Status", default="Pending", in_list_view=1, options="Pending\nDone\nFailed"),
		F("done_on", "Datetime", "Done On", read_only=1),
		F("recipient_name", "Data", "Received From / Handed To", in_list_view=1),
		F("verified_by", "Select", "Verified By", read_only=1, options="Handover Code\nManager Override\nBack Office"),
		F("proof_photo", "Attach Image", "Proof Photo"),
		F("note", "Small Text", "Note"),
	],
))

DOCTYPES.append(dict(
	name="Laundry Order Link", istable=True,
	fields=[
		F("reference_doctype", "Link", "Document Type", options="DocType", reqd=1, in_list_view=1),
		F("reference_name", "Dynamic Link", "Document", options="reference_doctype", reqd=1, in_list_view=1),
		F("note", "Data", "Note", in_list_view=1),
	],
))

DOCTYPES.append(dict(
	name="Laundry Trip", autoname="format:LT-{YYYY}-{#####}", icon="fa fa-truck", search_fields="driver,trip_date", perms="trip",
	fields=[
		F("trip_date", "Date", "Date", reqd=1, default="Today", in_list_view=1),
		F("driver", "Link", "Driver", options="User", in_list_view=1),
		F("vehicle", "Link", "Vehicle", options="Vehicle"),
		F("employee", "Link", "Driver Employee", options="Employee", read_only=1, no_copy=1),
		F("status", "Select", "Status", read_only=1, default="Planned", in_list_view=1, options="Planned\nIn Progress\nDone"),
		F("stops", "Table", "Stops", options="Laundry Trip Stop", reqd=1),
	],
))

# --------------------------------------------------------------------------- handovers
DOCTYPES.append(dict(
	name="Laundry Handover", autoname="format:LH-{YYYY}-{#####}", title_field="order", icon="fa fa-handshake-o",
	search_fields="order,trip,kind,result,customer_name", perms="handover",
	fields=[
		F("order", "Link", "Order", options="Laundry Order", reqd=1, in_list_view=1),
		F("trip", "Link", "Trip", options="Laundry Trip", in_list_view=1),
		F("trip_stop", "Data", "Trip Stop", read_only=1, no_copy=1),
		F("customer", "Link", "Customer", options="Customer"),
		F("customer_name", "Data", "Customer Name", in_list_view=1),
		C(),
		F("kind", "Select", "Type", reqd=1, in_list_view=1, options="Pickup\nDelivery"),
		F("result", "Select", "Result", reqd=1, default="Done", in_list_view=1, options="Done\nFailed"),
		F("happened_at", "Datetime", "Happened At", reqd=1, in_list_view=1),
		F("handed_by", "Link", "Handed By", options="User", read_only=1),
		F("received_by", "Data", "Received From / Handed To"),
		F("verified_by", "Select", "Verified By", options="Handover Code\nManager Override\nBack Office"),
		S("Proof", name="proof_section", collapsible=1),
		F("proof_photo", "Attach Image", "Proof Photo"),
		F("note", "Small Text", "Note"),
	],
	no_copy_doc=True,
))

EXTRA_STRINGS = list(globals().get('EXTRA_STRINGS', [])) + ['A package cannot be changed after it is sold', 'A value cannot be negative', 'Actions', 'Add at least one piece', 'All pieces', 'Cancel Order', 'Cancel the submitted invoice first', 'Cancel this order?', 'Choose at least one piece', "Choose the customer's package first", 'Create Invoice', 'Days Waiting', 'Delivered on trip {0}', 'Delivered pieces cannot be cancelled', 'Delivery fee', 'Express surcharge', 'Move', 'Move Pieces', 'Moved', 'No piece has the tag {0}', 'Nothing to invoice: every piece is paid from a package', 'Only a manager can give a discount', 'Order {0} ({1}) has been ready for {2} days and is not collected', 'Order {0} ({1}) is past its promised time and is not ready', 'Order {0} already has an invoice', 'Order {0} is cancelled', 'Piece {0} cannot move from {1} to {2}', 'Piece {0} is already being processed and cannot be removed', 'Print Tags', 'Promised On', 'Row {0}: move a piece with the scan action, not by editing it', 'Row {0}: only a manager can change a price', 'Row {0}: package pieces must be a whole number', 'Row {0}: service {1} is switched off', 'Row {0}: you do not have access to order {1}', 'Row {0}: {1}', 'Save the order first', 'Save the package first', 'Scan a Tag', 'Set the company in Laundry Settings first', 'Set {0} in Laundry Settings first', 'Tag {0} is not in order {1}', 'The package has only {0} pieces left', 'This order is already invoiced: its prices cannot change', 'This package already has an invoice', 'This package belongs to another customer', 'This package is not active', 'This package is switched off', 'To Stage', 'You do not have permission for this', 'a service has no invoice item', 'delivery fee cannot be negative', 'discount cannot be negative', 'express percentage cannot be negative', 'kilos cannot be negative', 'kilos is missing', 'kilos must be more than zero', 'length and width must be more than zero', 'length cannot be negative', 'length is missing', 'line cannot be negative', 'line is missing', 'pieces must be more than zero', 'quantity cannot be negative', 'quantity is missing', 'rate cannot be negative', 'rate is missing', 'the package does not have enough pieces left', 'width cannot be negative', 'width is missing']

EXTRA_STRINGS += ['Order {0} has no ready pieces to deliver', 'Piece {0} is already in that stage']

EXTRA_STRINGS += ['Laundry']

EXTRA_STRINGS += ['Laundry Orders In Progress', 'Laundry Orders Ready', 'Laundry Orders Received', 'Laundry Orders With Problems', 'Laundry Orders by Status', 'Laundry Orders per Day', 'Laundry Sales per Week']

EXTRA_STRINGS += ['CRM Deal', 'Choose a CRM deal', 'Customer from CRM', 'Driver Employee', 'Frappe CRM is not installed', 'Laundry Order Link', 'Linked Order', 'Linked Package', 'Linked Records', 'Open Chat Room', 'Raven is not installed', 'Row {0}: you do not have access to {1} {2}', 'Row {0}: {1} cannot be linked to an order', 'Row {0}: {1} {2} is listed twice', 'Select a CRM Deal', 'The CRM deal has no organization or contact name to create a customer from']

EXTRA_STRINGS += ['Pieces by Stage', 'Ready Not Collected']
