"""Focused governance regression checks; run on a disposable Frappe 16 site."""

import frappe

frappe.init(site="plain.local")
frappe.connect()
from business_plans import file_security, funding, planning, validation


business = planning.create(frappe.as_json(dict(name="Hardening test", option="Blank Lean",
    start="2026-01", currency="CAD", fiscal=1, stage="Startup", jurisdiction="Neutral", illustrative=False)), preview=0)
opportunity = frappe.get_doc(dict(doctype="Product Validation", business_id=business,
    title="Governance test", opportunity="Test whether an opportunity is viable.", validation_stage="Opportunity Definition",
    lifecycle_stage="Operate", opportunity_state="Stopped", owner="Administrator",
    created_by="Administrator")).insert(ignore_permissions=True)
assert opportunity.lifecycle_stage == "Conceptualize"
assert opportunity.opportunity_state == "Active"
assert opportunity.owner == frappe.session.user and opportunity.created_by == frappe.session.user

claim = frappe.get_doc(dict(doctype="Validation Claim", validation=opportunity.name,
    business_id=business, question="Why does it matter?", statement="A problem occurs weekly.",
    nature="Assumption", assessment="Unvalidated")).insert(ignore_permissions=True)
try:
    validation.update_claim(opportunity.name, claim.name, frappe.as_json({"assessment": "Supported", "assessment_rationale": "Assumed."}))
    raise AssertionError("Supported claim without evidence was accepted")
except frappe.ValidationError:
    pass

evidence = frappe.get_doc(dict(doctype="Validation Evidence", validation=opportunity.name,
    business_id=business, question="Why does it matter?", source_type="Customer interview",
    source_name="Buyer interview", participant_role="Purchasing decision-maker",
    participant_relationship="Authorizes purchase", direction="Supports", evidence_level="Reported",
    summary="The buyer confirmed the issue recurs weekly.", evidence_date=frappe.utils.today())).insert(ignore_permissions=True)
from frappe.utils.file_manager import save_file
uploaded = save_file("hardening-evidence-{}.txt".format(frappe.generate_hash(length=8)), b"Private evidence test", "Validation Evidence", evidence.name, is_private=0)
evidence.file = uploaded.file_url
evidence.save(ignore_permissions=True)
evidence.reload()
secured = file_security.attached_private_file(evidence.file, "Validation Evidence", evidence.name)
assert secured.is_private and secured.attached_to_name == evidence.name
other_evidence = frappe.get_doc(dict(doctype="Validation Evidence", validation=opportunity.name,
    business_id=business, question="Why does it matter?", source_type="Customer interview",
    direction="Context only", evidence_level="Reported", summary="Separate record.",
    evidence_date=frappe.utils.today())).insert(ignore_permissions=True)
try:
    file_security.claim_private_file(evidence.file, "Validation Evidence", other_evidence.name)
    raise AssertionError("A file attached to a different evidence record was reused")
except frappe.PermissionError:
    pass
validation.update_claim(opportunity.name, claim.name, frappe.as_json({"assessment": "Supported",
    "assessment_rationale": "A purchasing decision-maker described a weekly occurrence.",
    "supporting_evidence": [evidence.name]}))
assert frappe.db.count("Validation Claim Assessment", {"claim": claim.name}) == 1

try:
    claim = frappe.get_doc("Validation Claim", claim.name)
    claim.validation = "PV-invalid"
    claim.save(ignore_permissions=True)
    raise AssertionError("Claim reassignment was accepted")
except (frappe.ValidationError, frappe.PermissionError):
    pass

experiment = frappe.get_doc(dict(doctype="Validation Experiment", validation=opportunity.name,
    business_id=business, question="What outcomes do they want?", title="Unverified activity",
    hypothesis="Customers will act", method="Interview", status="Planned")).insert(ignore_permissions=True)
try:
    validation.update_experiment(opportunity.name, experiment.name,
        frappe.as_json({"status": "Complete", "outcome": "They acted"}))
    raise AssertionError("Experiment completion without evidence was accepted")
except frappe.ValidationError:
    pass

decision = frappe.get_doc(dict(doctype="Validation Decision", validation=opportunity.name,
    business_id=business, decision="Continue validation", recorded_by="Administrator",
    recorded_at="2000-01-01", rationale="Continue learning.")).insert(ignore_permissions=True)
assert decision.recorded_by == frappe.session.user
assert str(decision.recorded_at).startswith(str(frappe.utils.today())[:4])

channel = frappe.get_all("Funding Channel", fields=["name"], limit=1)[0].name
plan = frappe.get_doc("Business Plan", planning.access(business).plan_id)
application = frappe.get_doc(dict(doctype="Funding Application", application_title="Signature check",
    business_id=business, channel=channel, requested_amount=100, currency="CAD", purpose="Test stale package inputs",
    business_plan=plan.name)).insert(ignore_permissions=True)
signature_before = funding._package_input_signature(application)
plan.executive_summary = (plan.executive_summary or "") + " Updated for package signature test."
plan.save(ignore_permissions=True)
signature_after = funding._package_input_signature(application)
assert signature_before != signature_after, "A changed linked plan must invalidate the frozen package signature"

reader = "hardening-reader@example.com"
if not frappe.db.exists("User", reader):
    frappe.get_doc(dict(doctype="User", email=reader, first_name="Hardening Reader", enabled=1,
        send_welcome_email=0, roles=[dict(role="Planning User")])).insert(ignore_permissions=True)
business_doc = frappe.get_doc("Planning Business", business)
business_doc.append("members", {"account": reader, "responsibility": "Reader"})
business_doc.save(ignore_permissions=True)
prospect_id = validation.add_prospect(opportunity.name, frappe.as_json({"display_name": "Reader privacy test"}))
frappe.set_user(reader)
assert not frappe.get_list("Validation Prospect", filters={"name": prospect_id})
assert not frappe.has_permission("Validation Prospect", "read", prospect_id)
shared_channel = frappe.get_doc("Funding Channel", channel)
assert funding.has_permission(shared_channel, reader, "read")
assert not funding.has_permission(shared_channel, reader, "write"), "Shared funding channels must be read-only for Planning Users"
assert not funding.has_permission(shared_channel, reader, "delete")
frappe.set_user("Administrator")

frappe.db.rollback()
print("Validation governance checks passed")
