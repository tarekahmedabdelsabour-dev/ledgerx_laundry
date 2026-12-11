frappe.listview_settings["Laundry Order"] = {
	add_fields: ["status"],
	onload(list) {
		list.page.add_inner_button(__("Scan a Tag"), () => {
			const d = new frappe.ui.Dialog({
				title: __("Scan a Tag"),
				fields: [
					{ fieldname: "tag", fieldtype: "Data", label: __("Tag"), reqd: 1 },
					{ fieldname: "to_stage", fieldtype: "Select", label: __("To Stage"), reqd: 1,
					  options: ["Sorting", "Washing", "Drying", "Ironing", "Finishing", "Quality Check", "Ready", "Delivered", "Problem"].join("\n") },
					{ fieldname: "note", fieldtype: "Small Text", label: __("Note") },
				],
				primary_action_label: __("Move"),
				primary_action(v) {
					frappe.call({ method: "ledgerx_laundry.api.scan_tag", type: "POST", args: v, freeze: true,
						callback: (r) => { frappe.show_alert({ message: __("Moved"), indicator: "green" }); d.set_value("tag", ""); r.message && list.refresh(); } });
				},
			});
			d.show();
		});
	},
};
