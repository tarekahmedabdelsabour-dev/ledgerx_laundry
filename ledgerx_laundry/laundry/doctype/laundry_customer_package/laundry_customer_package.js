frappe.ui.form.on("Laundry Customer Package", {
	refresh(frm) {
		if (frm.is_new() || frm.doc.sales_invoice) return;
		frm.add_custom_button(__("Create Invoice"), () => {
			if (frm.is_dirty()) return frappe.msgprint(__("Save the package first"));
			frappe.call({ method: "ledgerx_laundry.api.invoice_package", type: "POST", args: { customer_package: frm.doc.name }, freeze: true,
				callback: (r) => { frm.reload_doc(); r.message && frappe.set_route("Form", "Sales Invoice", r.message.invoice); } });
		});
	},
});
