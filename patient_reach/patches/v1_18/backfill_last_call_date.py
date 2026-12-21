"""Fill the new Last Call Date of each Sparsh Follow-up Tracker from the calls
already entered (Deepa Rajesh, 21-Dec-2026): the latest of the three Actual
Call Dates. A tracker with no call entered is left blank.

Counts only, no caregiver or row names. Idempotent: it writes the same value on
every run, and does not touch `modified`.
"""

import frappe

from patient_reach.patient_reach.doctype.sparsh_follow_up_tracker.sparsh_follow_up_tracker import (
	CALLS,
	last_call_date,
)

DOCTYPE = "Sparsh Follow-up Tracker"


def execute():
	fields = ["name", "last_call_date"] + [f"call_{n}_actual_date" for n in CALLS]
	rows = frappe.get_all(DOCTYPE, fields=fields, limit_page_length=0)
	set_ = same = blank = 0
	for row in rows:
		value = last_call_date(row)
		if not value:
			blank += 1
		elif str(row.get("last_call_date") or "")[:10] == value:
			same += 1
		else:
			frappe.db.set_value(DOCTYPE, row.name, "last_call_date", value, update_modified=False)
			set_ += 1
	print(
		f"backfill_last_call_date: {len(rows)} trackers; {set_} set, {same} already correct, "
		f"{blank} with no call entered (left blank)"
	)
