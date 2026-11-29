// Copyright (c) 2026, Frugal Scientific and contributors
// For license information, please see license.txt

frappe.ui.form.on("Portal Enquiry", {
	setup(frm) {
		frm.set_query("forwarded_to", () => ({
			query: "patient_reach.portal.enquiry.doctor_query",
		}));
	},

	// "Refer to Doctor" must name the doctor: only that doctor will see the enquiry.
	before_workflow_action(frm) {
		if (frm.selected_workflow_action !== "Refer to Doctor" || frm.doc.forwarded_to) return;
		return new Promise((resolve, reject) => {
			let chosen = false;
			const d = new frappe.ui.Dialog({
				title: __("Forward to which doctor?"),
				fields: [
					{
						fieldname: "doctor",
						fieldtype: "Link",
						options: "User",
						label: __("Doctor"),
						reqd: 1,
						get_query: () => ({ query: "patient_reach.portal.enquiry.doctor_query" }),
					},
				],
				primary_action_label: __("Forward"),
				primary_action(values) {
					chosen = true;
					d.hide();
					// apply_workflow reloads the document from the database, so the name must be
					// saved before the action runs.
					frm.set_value("forwarded_to", values.doctor).then(() => frm.save()).then(resolve, reject);
				},
			});
			d.onhide = () => setTimeout(() => { if (!chosen) reject(); }, 0);
			d.show();
		});
	},
});
