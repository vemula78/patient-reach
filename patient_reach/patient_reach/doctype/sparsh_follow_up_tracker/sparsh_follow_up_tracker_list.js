// Copyright (c) 2026, Patient Reach and contributors
// For license information, please see license.txt

// The caregiver list counsellors land on. The status shown is exactly the one
// the counsellor entered in the follow-up form: nothing is derived from the
// dates, so a call past its date is not shown as "Overdue" (Deepa Rajesh,
// 21-Dec-2026: the team counts follow-up calls by month from this list). Calls
// that are due are still found in the Overdue Follow Ups report and shortcut.
// The ID column (SFT-...) stays: counsellors copy it into the Health4All app
// (08-Oct-2026).
frappe.listview_settings["Sparsh Follow-up Tracker"] = {
	add_fields: ["follow_up_status", "last_call_date", "next_call_date"],

	get_indicator: function (doc) {
		const colour = {
			"Follow-up 1": "blue",
			"Follow-up 2": "orange",
			"Follow-up 3": "purple",
			"Not Interested": "gray",
			"No Response": "yellow",
			"Closed": "green",
		}[doc.follow_up_status];
		return [__(doc.follow_up_status), colour || "gray", "follow_up_status,=," + doc.follow_up_status];
	},
};
