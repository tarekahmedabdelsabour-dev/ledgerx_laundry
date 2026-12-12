frappe.views.calendar["Laundry Trip"] = {
	field_map: { start: "trip_date", end: "trip_date", id: "name", title: "driver" },
	get_events_method: "frappe.desk.calendar.get_events",
};
