frappe.views.calendar["Laundry Order"] = {
	field_map: { start: "promised_on", end: "promised_on", id: "name", title: "customer_name" },
	get_events_method: "frappe.desk.calendar.get_events",
};
