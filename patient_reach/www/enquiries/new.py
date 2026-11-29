import frappe

from patient_reach.portal.shell import setup_page


def get_context(context):
    setup_page(context, login_required=True, title="New Enquiry")
    context.departments = frappe.get_all("Medical Department", pluck="name", order_by="name")
