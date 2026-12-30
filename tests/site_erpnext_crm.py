"""Verify EverDeed prospect-to-ERPNext CRM linking on a disposable ERPNext v16 site."""

from unittest.mock import patch
import json

import frappe

frappe.init(site="erp.local")
frappe.connect()
assert "erpnext" in frappe.get_installed_apps()

from business_plans import erpnext_crm, planning, validation

assert erpnext_crm.installed()
business_id = planning.create(
    frappe.as_json(
        dict(
            name="EverDeed CRM Integration Test",
            option="Blank Lean",
            start="2026-01",
            currency="CAD",
            fiscal=1,
            stage="Startup",
            jurisdiction="Neutral",
            illustrative=False,
        )
    ),
    preview=0,
)
board = validation.board(business_id)
assert board["erpnext_crm_available"]
validation_id = validation.create_validation(
    business_id,
    frappe.as_json(
        dict(
            title="ERPNext CRM Prospect Test",
            opportunity="A service for test customers.",
            target_group="Local service businesses",
        )
    ),
)
evidence_id = frappe.get_doc(
    dict(
        doctype="Validation Evidence",
        validation=validation_id,
        business_id=business_id,
        question="Who is affected?",
        source_type="Customer interview",
        evidence_date=frappe.utils.today(),
        source_name="Customer interview A",
        participant_role="Operations manager",
        participant_relationship="Responsible for resolving it",
        direction="Supports",
        evidence_level="Reported",
        summary="The operations manager currently tracks the process in a spreadsheet.",
        quote="We update the spreadsheet every Friday.",
        created_by=frappe.session.user,
    )
).insert(ignore_permissions=True).name
alternative_id = validation.add_alternative(
    validation_id,
    frappe.as_json(
        {
            "alternative_name": "Shared spreadsheet",
            "alternative_type": "Current workaround",
            "customer_group": "Small operations teams",
            "why_chosen": "Already available to the team.",
            "solves": "Keeps a basic weekly record.",
            "tradeoffs": "The team manually reconciles updates.",
            "price_or_cost": "Staff time; no separate subscription recorded.",
            "evidence": evidence_id,
        }
    ),
)
ai_result = {
    "assessments": [
        {
            "question": question,
            "comparison": "The selected interview reports this current workaround.",
            "evidence_ids": [evidence_id] if question == "Who is affected?" else [],
            "evidence_quotes": [
                {"evidence_id": evidence_id, "quote": "We update the spreadsheet every Friday."}
            ] if question == "Who is affected?" else [],
            "unknowns": "Whether the reported workaround is common across the target group.",
            "next_step": "Ask another operations manager how they handle this work.",
        }
        for question in validation.QUESTIONS
    ],
    "overall_unknowns": "The frequency of this workaround across the target group is unknown.",
}
connection = {"id": "test-provider", "type": "openai", "model": "test-model"}
with patch.object(validation.config, "resolve", return_value=(connection, (60, 2048))), patch.object(
    validation.providers,
    "request",
    return_value=(json.dumps(ai_result), (100, 100)),
), patch.object(validation, "log"):
    disclosure = validation.alternative_ai_disclosure(
        validation_id, alternative_id, frappe.as_json([evidence_id])
    )
    compared = validation.compare_alternative(
        validation_id,
        alternative_id,
        frappe.as_json([evidence_id]),
        disclosure["policy_signature"],
    )
assert compared["ok"]
assert compared["result"]["assessments"][0]["evidence_quotes"][0]["quote"] == "We update the spreadsheet every Friday."
board_alternative = validation.board(business_id)["validations"][0]["alternatives"][0]
assert board_alternative["name"] == alternative_id
assert board_alternative["reviews"][0]["stale"] is False
frappe.db.set_value(
    "Validation Alternative",
    alternative_id,
    "modified",
    "2000-01-01 00:00:00",
    update_modified=False,
)
validation.update_alternative(
    validation_id,
    alternative_id,
    frappe.as_json(
        {
            "alternative_name": "Shared spreadsheet",
            "alternative_type": "Current workaround",
            "customer_group": "Small operations teams",
            "why_chosen": "Already available to the team.",
            "solves": "Keeps a basic weekly record.",
            "tradeoffs": "Manual reconciliation and repeated corrections.",
            "price_or_cost": "Staff time; no separate subscription recorded.",
            "evidence": evidence_id,
        }
    ),
)
assert validation.board(business_id)["validations"][0]["alternatives"][0]["reviews"][0]["stale"] is True
opportunity = frappe.get_doc("Product Validation", validation_id)
assert opportunity.lifecycle_stage == "Conceptualize"
try:
    validation.update_opportunity_state(
        validation_id,
        frappe.as_json({"lifecycle_stage": "Prove", "status_title": "Checking the signal"}),
    )
except frappe.ValidationError:
    pass
else:
    raise AssertionError("Allowed an opportunity stage change without an owner decision")
validation.update_opportunity_state(
    validation_id,
    frappe.as_json(
        {
            "lifecycle_stage": "Prove",
            "status_title": "Checking the signal",
            "current_work": "Confirming who controls the budget",
            "evidence_summary": "Initial customer interviews report the same recurring issue.",
            "uncertainty": "Purchasing authority and available budget are not yet confirmed.",
            "next_action": "Speak with two purchasing decision-makers.",
            "gate_decision": "Proceed",
            "gate_rationale": "The problem is recurring in initial interviews; verify the buying process next.",
            "supporting_evidence": "Interview notes EV-1 and EV-2",
            "contradictory_evidence": "No purchase evidence yet",
            "accepted_risks": "Budget may be below the proposed price",
            "dependencies": "Arrange two buyer interviews",
        }
    ),
)
opportunity = frappe.get_doc("Product Validation", validation_id)
assert opportunity.lifecycle_stage == "Prove"
decision = frappe.get_all(
    "Validation Decision",
    filters={"validation": validation_id},
    fields=["decision", "destination_stage", "supporting_evidence", "contradictory_evidence", "accepted_risks", "dependencies"],
)
assert decision[0]["destination_stage"] == "Prove"
assert decision[0]["supporting_evidence"] == "Interview notes EV-1 and EV-2"
update = validation.stakeholder_update(validation_id, "Investor")
assert update["review_required"] and "Purchasing authority" in update["draft"]
assert "score" in update["note"]
validation.record_decision(
    validation_id,
    frappe.as_json(
        {
            "decision": "Pause",
            "rationale": "Wait for the two requested buyer interviews.",
            "unresolved": "Budget ownership",
        }
    ),
)
opportunity = frappe.get_doc("Product Validation", validation_id)
assert opportunity.lifecycle_stage == "Prove"
assert opportunity.opportunity_state == "Paused"
assert "Opportunity status: Paused" in validation.stakeholder_update(validation_id, "Team")["draft"]
validation.record_decision(
    validation_id,
    frappe.as_json(
        {
            "decision": "Continue validation",
            "rationale": "The dependency is resolved and validation can resume.",
        }
    ),
)
assert frappe.get_doc("Product Validation", validation_id).opportunity_state == "Active"
email = "everdeed-crm-" + frappe.generate_hash(length=10) + "@example.invalid"
prospect_id = validation.add_prospect(
    validation_id,
    frappe.as_json(
        dict(
            display_name="CRM Integration Test Contact",
            organization="CRM Integration Test Company",
            email=email,
            relationship="Authorizes purchase",
            consent_to_crm=1,
        )
    ),
)
created = erpnext_crm.create_lead(prospect_id)
assert created["created"]
assert frappe.db.exists("Lead", created["lead"])
assert frappe.db.get_value("Lead", created["lead"], "email_id") == email
assert erpnext_crm.create_lead(prospect_id)["lead"] == created["lead"]

with patch.object(
    erpnext_crm,
    "_crm_links",
    return_value={"opportunity": "OPP-TEST", "customer": "", "stage": "Opportunity · Open", "lead_status": "Opportunity"},
):
    synced = erpnext_crm.sync(prospect_id)
    assert synced["opportunity"] == "OPP-TEST"
    assert synced["stage"] == "Opportunity · Open"

with patch.object(
    erpnext_crm,
    "_crm_links",
    return_value={"opportunity": "OPP-TEST", "customer": "CUST-TEST", "stage": "Customer", "lead_status": "Converted"},
):
    synced = erpnext_crm.sync(prospect_id)
    assert synced["customer"] == "CUST-TEST"
    saved = frappe.get_doc("Validation Prospect", prospect_id)
    assert saved.erpnext_customer == "CUST-TEST"
    assert saved.crm_stage == "Customer"

no_consent_id = validation.add_prospect(
    validation_id,
    frappe.as_json(dict(display_name="No Consent Test", consent_to_crm=0)),
)
try:
    erpnext_crm.create_lead(no_consent_id)
except frappe.ValidationError:
    pass
else:
    raise AssertionError("Created an ERPNext Lead without recorded authorization")
no_consent = frappe.get_doc("Validation Prospect", no_consent_id)
no_consent.consent_to_crm = 1
no_consent.save()
linked = erpnext_crm.link_existing_lead(no_consent_id, created["lead"])
assert linked["lead"] == created["lead"]

duplicate_id = validation.add_prospect(
    validation_id,
    frappe.as_json(
        dict(display_name="CRM Duplicate Contact", email=email, consent_to_crm=1)
    ),
)
try:
    erpnext_crm.create_lead(duplicate_id)
except frappe.ValidationError:
    pass
else:
    raise AssertionError("Created a duplicate CRM Lead for an existing email")
assert erpnext_crm.link_existing_lead(duplicate_id, created["lead"])["lead"] == created["lead"]

frappe.db.rollback()
print("ERPNext CRM prospect integration passed")
