frappe.ui.form.on("Laundry Order", {
	refresh(frm) {
		if (frm.is_new()) return;
		const call = (method, args, done) => {
			if (frm.is_dirty()) {
				frappe.msgprint(__("Save the order first"));
				return;
			}
			frappe.call({ method: "ledgerx_laundry.api." + method, type: "POST", args: Object.assign({ order: frm.doc.name }, args || {}), freeze: true, callback: (r) => done && done(r.message) });
		};
		if (frm.doc.cancelled) return;

		frm.add_custom_button(__("Move Pieces"), () => {
			const tags = (frm.doc.items || []).map((r) => r.tag).filter(Boolean);
			const d = new frappe.ui.Dialog({
				title: __("Move Pieces"),
				fields: [
					{ fieldname: "to_stage", fieldtype: "Select", label: __("To Stage"), reqd: 1,
					  options: ["Sorting", "Washing", "Drying", "Ironing", "Finishing", "Quality Check", "Ready", "Delivered", "Problem"].join("\n") },
					{ fieldname: "all_pieces", fieldtype: "Check", label: __("All pieces"), default: 1 },
					{ fieldname: "pick", fieldtype: "MultiSelect", label: __("Pieces"), options: tags.join("\n"), depends_on: "eval:!doc.all_pieces" },
					{ fieldname: "note", fieldtype: "Small Text", label: __("Note") },
				],
				primary_action_label: __("Move"),
				primary_action(v) {
					const list = v.all_pieces ? tags : (v.pick || "").split(",").map((t) => t.trim()).filter(Boolean);
					if (!list.length) return frappe.msgprint(__("Choose at least one piece"));
					call("move_pieces_api", { tags: JSON.stringify(list), to_stage: v.to_stage, note: v.note }, () => { d.hide(); frm.reload_doc(); });
				},
			});
			d.show();
		}, __("Actions"));

		frm.add_custom_button(__("Print Tags"), () => {
			const w = window.open("", "_blank");
			const rows = (frm.doc.items || []).filter((r) => r.tag).map((r) =>
				`<div style="border:1px solid #000;padding:8px;margin:6px;width:240px;display:inline-block;text-align:center;font-family:sans-serif">
				<div style="font-size:13px">${frappe.utils.escape_html(r.tag)}</div>
				<div style="font-size:11px">${frappe.utils.escape_html(frm.doc.customer_name || "")}</div></div>`).join("");
			w.document.write(`<html dir="${frappe.utils.is_rtl() ? "rtl" : "ltr"}"><body>${rows}</body></html>`);
			w.document.close();
			w.print();
		}, __("Actions"));

		if (!frm.doc.sales_invoice) {
			frm.add_custom_button(__("Create Invoice"), () => call("create_invoice", {}, (m) => { frm.reload_doc(); m && frappe.set_route("Form", "Sales Invoice", m.invoice); }), __("Actions"));
		}
		if (!frm.doc.cancelled) {
			frm.add_custom_button(__("Cancel Order"), () => frappe.confirm(__("Cancel this order?"), () => call("cancel_order", {}, () => frm.reload_doc())), __("Actions"));
		}
	},
});
