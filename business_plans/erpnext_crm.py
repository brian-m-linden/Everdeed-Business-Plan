"""Optional, permission-aware handoff from validation prospects to ERPNext CRM."""

import frappe

from . import planning

PROSPECT = "Validation Prospect"


def installed():
    return "erpnext" in frappe.get_installed_apps() and all(
        frappe.db.exists("DocType", dt) for dt in ("Lead", "Opportunity", "Customer")
    )


def _lead_access(name, permission="read"):
    if not frappe.has_permission("Lead", permission, name if permission != "create" else None):
        frappe.throw(f"You need ERPNext Lead {permission} permission", frappe.PermissionError)


def _crm_links(lead_name):
    if not installed():
        return {"opportunity": "", "customer": "", "stage": ""}
    _lead_access(lead_name, "read")
    lead = frappe.get_doc("Lead", lead_name)
    lead.check_permission("read")
    opportunities = []
    opportunity_meta = frappe.get_meta("Opportunity")
    if opportunity_meta.has_field("opportunity_from") and opportunity_meta.has_field("party_name"):
        opportunities = frappe.get_list("Opportunity", filters={"opportunity_from": "Lead", "party_name": lead_name}, fields=["name", "status"], order_by="modified desc", limit_page_length=10)
    customers = []
    customer_meta = frappe.get_meta("Customer")
    if customer_meta.has_field("lead_name"):
        customers = frappe.get_list("Customer", filters={"lead_name": lead_name}, fields=["name"], order_by="modified desc", limit_page_length=10)
    customer = customers[0].name if customers else ""
    opportunity = opportunities[0].name if opportunities else ""
    if customer:
        stage = "Customer"
    elif opportunity:
        stage = "Opportunity" + (" · " + str(opportunities[0].status) if opportunities[0].status else "")
    else:
        status = lead.get("status") or "Open"
        stage = "Lead · " + str(status)
    return {"opportunity": opportunity, "customer": customer, "stage": stage, "lead_status": lead.get("status") or ""}


def sync(prospect_name):
    if not installed():
        return {"available": False, "message": "ERPNext CRM is not installed on this site."}
    prospect = frappe.get_doc(PROSPECT, prospect_name, for_update=True)
    planning.access(prospect.business_id, ["Owner", "Planner"])
    if not prospect.erpnext_lead:
        frappe.throw("Create an ERPNext Lead first")
    linked = _crm_links(prospect.erpnext_lead)
    prospect.erpnext_opportunity = linked["opportunity"]
    prospect.erpnext_customer = linked["customer"]
    prospect.crm_stage = linked["stage"]
    prospect.crm_last_synced_at = frappe.utils.now_datetime()
    prospect.flags.crm_sync = True
    prospect.save(ignore_permissions=True)
    return {"available": True, **linked, "lead": prospect.erpnext_lead, "last_synced_at": prospect.crm_last_synced_at}


def create_lead(prospect_name):
    if not installed():
        frappe.throw("Install ERPNext to create and manage CRM Leads")
    prospect = frappe.get_doc(PROSPECT, prospect_name, for_update=True)
    planning.access(prospect.business_id, ["Owner", "Planner"])
    if prospect.erpnext_lead:
        return sync(prospect.name)
    if not prospect.consent_to_crm or not prospect.consent_recorded_at:
        frappe.throw("Record authorization to store this contact in ERPNext CRM first")
    _lead_access(None, "create")
    meta = frappe.get_meta("Lead")
    if not meta.has_field("lead_name"):
        frappe.throw("This ERPNext Lead DocType does not expose the required lead_name field")
    identity = (prospect.display_name or prospect.organization or prospect.email or "").strip()
    if not identity:
        frappe.throw("Enter a person, organization or email before creating a Lead")
    if prospect.email and meta.has_field("email_id"):
        matches = frappe.get_list("Lead", filters={"email_id": prospect.email.strip()}, fields=["name"], limit_page_length=2)
        if matches:
            frappe.throw("An accessible ERPNext Lead already uses this email. Use Link existing Lead to avoid a duplicate.")
    fields = {"doctype": "Lead", "lead_name": identity}
    for source, target in (("organization", "company_name"), ("email", "email_id"),
        ("phone", "phone"), ("phone", "mobile_no"), ("job_title", "job_title"), ("crm_owner", "lead_owner")):
        if prospect.get(source) and meta.has_field(target):
            fields[target] = prospect.get(source)
    status_field = meta.get_field("status")
    if status_field and "Lead" in (status_field.options or "").splitlines():
        fields["status"] = "Lead"
    if meta.has_field("notes"):
        fields["notes"] = f"Created from EverDeed Validation {prospect.validation}. Track qualification and follow-up in ERPNext CRM."
    lead = frappe.get_doc(fields)
    lead.insert()
    prospect.erpnext_lead = lead.name
    prospect.crm_stage = "Lead · " + str(lead.get("status") or "Open")
    prospect.crm_last_synced_at = frappe.utils.now_datetime()
    prospect.flags.crm_sync = True
    prospect.save(ignore_permissions=True)
    return {"available": True, "created": True, "lead": lead.name, "stage": prospect.crm_stage}


def link_existing_lead(prospect_name, lead_name):
    if not installed():
        frappe.throw("Install ERPNext to link CRM Leads")
    prospect = frappe.get_doc(PROSPECT, prospect_name, for_update=True)
    planning.access(prospect.business_id, ["Owner", "Planner"])
    if prospect.erpnext_lead:
        return sync(prospect.name)
    if not prospect.consent_to_crm or not prospect.consent_recorded_at:
        frappe.throw("Record authorization to store this contact in ERPNext CRM first")
    _lead_access(lead_name, "read")
    lead = frappe.get_doc("Lead", lead_name)
    lead.check_permission("read")
    same_email = bool(prospect.email and lead.get("email_id") and prospect.email.strip().casefold() == lead.email_id.strip().casefold())
    same_name = bool(prospect.display_name and lead.get("lead_name") and prospect.display_name.strip().casefold() == lead.lead_name.strip().casefold())
    if not (same_email or same_name):
        frappe.throw("Choose an ERPNext Lead with the same email address or exact contact name")
    prospect.erpnext_lead = lead.name
    linked = _crm_links(lead.name)
    prospect.erpnext_opportunity = linked["opportunity"]
    prospect.erpnext_customer = linked["customer"]
    prospect.crm_stage = linked["stage"]
    prospect.crm_last_synced_at = frappe.utils.now_datetime()
    prospect.flags.crm_sync = True
    prospect.save(ignore_permissions=True)
    return {"available": True, "linked": True, "lead": lead.name, **linked}
