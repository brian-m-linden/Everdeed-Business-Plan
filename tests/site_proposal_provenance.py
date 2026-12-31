"""Verify server-stored AI proposal provenance and founder edits on Frappe v16."""

import json
from unittest.mock import patch

import frappe

frappe.init(site="plain.local")
frappe.connect()
from business_plans import config, founder_context, planning, providers

business_id = planning.create(frappe.as_json(dict(name="Proposal provenance test", option="Blank Lean",
    start="2026-01", currency="CAD", fiscal=1, stage="Startup", jurisdiction="Neutral", illustrative=False)), preview=0)
founder_context.save_intake(business_id, frappe.as_json({"answers": {
    "time": {"certainty": "Known", "hours_per_week": 8, "constraints": "Employment remains protected."},
    "money": {"certainty": "Known", "currency": "CAD", "available_capital": 1000, "protected_capital": 500},
    "funding": {"certainty": "Unknown", "next_step": "Check funding timing."},
    "priorities": {"protected": "Family time remains protected."},
    "unknowns": {"items": "Buyer authority", "next_step": "Talk to a buyer."},
}}))
context_name = frappe.db.get_value("Founder Context", {"business_id": business_id, "founder_id": frappe.session.user}, "name")
context_doc = frappe.get_doc("Founder Context", context_name)
requirements = frappe.parse_json(context_doc.payload)["requirements"]
task_id = requirements[0]["tasks"][0]["id"]
reason = "The original task cannot fit this week's available time."
connection = frappe.get_doc(dict(doctype=config.CONNECTION, connection_id="proposal-test", provider_type="openai",
    api_key="test-only", model="sample" )).insert(ignore_permissions=True)
settings = frappe.get_single(config.SETTINGS)
settings.enabled = 1
settings.default_provider = connection.name
settings.save(ignore_permissions=True)
disclosure = founder_context.reorganization_disclosure(business_id, task_id, reason)
suggestion = {"rationale": "Start with a short customer conversation.",
    "tasks": [{"title": "Talk to one buyer", "details": "Ask about the current workflow.",
        "evidence_of_progress": "Record the buyer's actual response."}],
    "remaining_unknowns": ["Available budget"], "risks": ["One buyer may not represent the wider market"]}
with patch.object(providers, "request", return_value=(json.dumps(suggestion), (10, 5))):
    result = founder_context.propose_reorganization(business_id, task_id, reason, disclosure["policy_signature"])
assert result["ok"] and result["proposal_id"]
saved = frappe.get_doc("Founder Flow Proposal", result["proposal_id"])
assert frappe.parse_json(saved.original_proposal) == suggestion
edited = dict(suggestion)
edited["rationale"] = "I will do a smaller first conversation and review afterward."
founder_context.apply_reorganization(business_id, task_id, reason, result["context_signature"],
    result["policy_signature"], result["proposal_id"], frappe.as_json(edited))
saved.reload()
assert saved.status == "Applied" and saved.founder_modified
assert frappe.parse_json(saved.original_proposal) == suggestion
assert frappe.parse_json(saved.approved_proposal)["rationale"] == edited["rationale"]
event = frappe.get_doc("Founder Flow Reorganization", saved.applied_event)
assert event.founder_modified and frappe.parse_json(event.original_proposal) == suggestion

frappe.db.rollback()
print("Founder proposal provenance checks passed")
