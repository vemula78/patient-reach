"""Add "Send Back" to the Portal Enquiry Workflow: a doctor returns an enquiry forwarded to them to
"Reviewed by Staff" so staff can act on it. Adds only what is missing, so it is safe to re-run and
leaves the rest of a workflow edited on the desk as it is.
Re-run with:
bench --site <site> execute patient_reach.patches.v1_17.portal_enquiry_send_back.execute
"""

import frappe

WORKFLOW = "Portal Enquiry Workflow"
ACTION = "Send Back"
TRANSITION = ("Reviewed by Doctor", ACTION, "Reviewed by Staff", "Doctor")


def execute():
	if not frappe.db.exists("Workflow Action Master", ACTION):
		frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": ACTION}).insert(
			ignore_permissions=True
		)
	if not frappe.db.exists("Workflow", WORKFLOW):
		return  # a fresh site: v1_14 builds the workflow, then this patch adds the transition
	wf = frappe.get_doc("Workflow", WORKFLOW)
	state, action, next_state, role = TRANSITION
	if any(t.state == state and t.action == action and t.allowed == role for t in wf.transitions):
		return
	wf.append(
		"transitions",
		{
			"state": state,
			"action": action,
			"next_state": next_state,
			"allowed": role,
			"allow_self_approval": 1,
		},
	)
	wf.save(ignore_permissions=True)
	frappe.db.commit()
