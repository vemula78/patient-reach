import re

import frappe
from frappe.utils import add_to_date, now_datetime, strip_html_tags, validate_email_address

REPORT_MAX_BYTES = 5 * 1024 * 1024
# extension -> leading bytes the content must start with
REPORT_TYPES = {
    "pdf": (b"%PDF-",),
    "jpg": (b"\xff\xd8\xff",),
    "jpeg": (b"\xff\xd8\xff",),
    "png": (b"\x89PNG\r\n\x1a\n",),
}
GENDERS = ("Male", "Female", "Other")
PATIENT_ID_RE = re.compile(r"^[A-Z0-9][A-Z0-9/-]{2,19}$")
# A Doctor who holds none of these sees only the enquiries forwarded to them.
UNRESTRICTED_ROLES = {"System Manager", "Staff", "Volunteer"}
# The name is saved a moment before the "Refer to Doctor" action runs, so a doctor must not see an
# enquiry that staff have not yet actually referred.
NOT_YET_REFERRED = ("Draft", "Reviewed by Volunteer", "Reviewed by Staff")


def _clean(value, low, high, label):
    value = strip_html_tags(value or "").strip()
    if not (low <= len(value) <= high):
        frappe.throw(f"{label} must be between {low} and {high} characters.")
    return value


@frappe.whitelist(methods=["POST"])
def create_enquiry(
    subject,
    details,
    patient_name=None,
    patient_age=None,
    patient_gender=None,
    department=None,
    has_hospital_patient_id=None,
    hospital_patient_id=None,
    email_id=None,
):
    if frappe.session.user == "Guest":
        frappe.throw("Please log in to raise an enquiry.", frappe.PermissionError)

    subject = _clean(subject, 3, 140, "Subject")
    details = _clean(details, 10, 2000, "Problem description")
    patient_name = _clean(patient_name, 2, 60, "Patient name")

    try:
        age = int(str(patient_age).strip())
    except (TypeError, ValueError):
        frappe.throw("Please enter the patient's age in years.")
    if not (0 <= age <= 120):
        frappe.throw("Age must be between 0 and 120 years.")

    if patient_gender not in GENDERS:
        frappe.throw("Please choose the patient's gender.")
    if not department or not frappe.db.exists("Medical Department", department):
        frappe.throw("Please choose a department.")

    if has_hospital_patient_id not in ("Yes", "No"):
        frappe.throw("Please say whether you have a Patient ID given by the hospital.")
    patient_id = None
    if has_hospital_patient_id == "Yes":
        patient_id = strip_html_tags(hospital_patient_id or "").strip().upper()
        if not PATIENT_ID_RE.match(patient_id):
            frappe.throw("Please enter your Patient ID exactly as it appears on your hospital card.")

    email_id = strip_html_tags(email_id or "").strip() or None
    if email_id and not validate_email_address(email_id):
        frappe.throw("Please enter a valid email address, or leave it blank.")

    upload = _read_report()

    recent = frappe.db.count(
        "Portal Enquiry",
        {"enquirer": frappe.session.user, "creation": [">", add_to_date(now_datetime(), hours=-1)]},
    )
    if recent >= 5:
        frappe.throw("You have raised several enquiries recently. Please try again later.")

    doc = frappe.get_doc(
        {
            "doctype": "Portal Enquiry",
            "enquirer": frappe.session.user,  # always the session user, never from the client
            "subject": subject,
            "details": details,
            "patient_name": patient_name,
            "patient_age": age,
            "patient_gender": patient_gender,
            "department": department,
            "has_hospital_patient_id": has_hospital_patient_id,
            "hospital_patient_id": patient_id,
            "email_id": email_id,
        }
    )
    doc.flags.ignore_permissions = True  # explicit checks above
    doc.insert()

    if upload:
        file_name, content = upload
        file = frappe.get_doc(
            {
                "doctype": "File",
                "file_name": file_name,
                "content": content,
                "is_private": 1,
                "attached_to_doctype": "Portal Enquiry",
                "attached_to_name": doc.name,
                "attached_to_field": "report",
            }
        )
        file.flags.ignore_permissions = True
        file.insert()
        doc.db_set("report", file.file_url, update_modified=False)
    return {"name": doc.name}


def _read_report():
    """The optional report: (safe file name, bytes), or None. Type is decided by the file's own
    first bytes as well as its extension, and the name the patient chose is not kept."""
    try:
        upload = frappe.request.files.get("report")
    except (RuntimeError, AttributeError):  # no HTTP request: called from code or a test
        upload = None
    if not upload or not upload.filename:
        return None
    ext = upload.filename.rsplit(".", 1)[-1].lower() if "." in upload.filename else ""
    if ext not in REPORT_TYPES:
        frappe.throw("The report must be a PDF, JPG or PNG file.")
    content = upload.stream.read(REPORT_MAX_BYTES + 1)
    if len(content) > REPORT_MAX_BYTES:
        frappe.throw("The report must be 5 MB or smaller.")
    if not content.startswith(REPORT_TYPES[ext]):
        frappe.throw("The report must be a PDF, JPG or PNG file.")
    return f"report.{ext}", content


def _forwarded_doctor_only(user):
    roles = set(frappe.get_roles(user))
    return "Doctor" in roles and not (roles & UNRESTRICTED_ROLES) and user != "Administrator"


def query_conditions(user=None):
    """A Doctor sees only the enquiries forwarded to them. Staff, Volunteers and System Manager see
    all; a patient is held to their own by the doctype's if_owner permission."""
    user = user or frappe.session.user
    if _forwarded_doctor_only(user):
        states = ", ".join(frappe.db.escape(x) for x in NOT_YET_REFERRED)
        return (
            f"(`tabPortal Enquiry`.`forwarded_to` = {frappe.db.escape(user)}"
            f" and `tabPortal Enquiry`.`workflow_state` not in ({states}))"
        )
    return ""


def has_permission(doc, ptype=None, user=None, **kwargs):
    """Frappe treats any falsy return from this hook as a denial (it can only deny, never grant),
    so everyone but a restricted Doctor must get True, not None. The not-yet-referred rule applies
    to reading only: a doctor's own Send Back is checked for write against the state it moves the
    enquiry to, and must not be refused for that."""
    user = user or frappe.session.user
    if not _forwarded_doctor_only(user):
        return True
    if doc.get("forwarded_to") != user:
        return False
    if ptype in (None, "read", "select") and doc.get("workflow_state") in NOT_YET_REFERRED:
        return False
    return True


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def doctor_query(doctype, txt, searchfield, start, page_len, filters):
    """Doctor picker for "Refer to Doctor": enabled users holding the Doctor role."""
    if not set(frappe.get_roles()) & (UNRESTRICTED_ROLES | {"Doctor"}):
        frappe.throw("Not permitted", frappe.PermissionError)
    return frappe.db.sql(
        """select u.name, u.full_name from `tabUser` u
        where u.enabled = 1 and u.user_type = 'System User'
            and exists (select 1 from `tabHas Role` r
                where r.parent = u.name and r.parenttype = 'User' and r.role = 'Doctor')
            and (u.name like %(txt)s or u.full_name like %(txt)s)
        order by u.full_name
        limit %(start)s, %(page_len)s""",
        {"txt": f"%{txt}%", "start": start, "page_len": page_len},
    )
