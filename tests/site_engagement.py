"""Verify founder engagement transitions and adaptive win flows on a disposable Frappe v16 site."""

import frappe
import json
from unittest.mock import patch

frappe.init(site="plain.local")
frappe.connect()

from business_plans import config, engagement, founder_context, planning, providers, validation


business_id = planning.create(
    frappe.as_json(dict(name="EverDeed Engagement Test", option="Blank Lean", start="2026-01",
        currency="CAD", fiscal=1, stage="Startup", jurisdiction="Neutral", illustrative=False)),
    preview=0,
)
founder_context.save_intake(business_id, frappe.as_json({"answers": {
    "time": {"certainty": "Known", "hours_per_week": 10, "constraints": "Existing employment is protected."},
    "money": {"certainty": "Known", "currency": "CAD", "available_capital": 1000, "protected_capital": 500, "notes": "Reserve remains protected."},
    "funding": {"certainty": "Unknown", "needed_by": "", "amount": "", "purpose": "", "next_step": "Confirm timing."},
    "priorities": {"protected": "Family time and employment remain protected.", "next_step": "Review monthly."},
    "unknowns": {"items": "Customer purchasing authority.", "next_step": "Interview a buyer."},
}}))

opportunity_id = validation.create_validation(business_id, frappe.as_json(dict(
    title="Engagement continuity test", opportunity="Test a service concept.", target_group="Local firms")))
evidence_id = frappe.get_doc(dict(doctype="Validation Evidence", validation=opportunity_id, business_id=business_id,
    question="Who is affected?", source_type="Customer interview", evidence_date=frappe.utils.today(),
    source_name="Interview A", participant_role="Owner", participant_relationship="Experiences it",
    direction="Mixed", evidence_level="Reported", summary="The customer reported a recurring issue.",
    created_by=frappe.session.user)).insert(ignore_permissions=True).name


def values(state, hours=4, capital=200, reason="Founder capacity changed"):
    return frappe.as_json(dict(new_state=state, effective_date=frappe.utils.today(), reason=reason,
        triggering_circumstances="Test transition", hours_per_week=hours, new_capital_limit=capital,
        funding_dependency="No new funding is assumed.", outstanding_commitments="None currently known.",
        review_date="", resumption_conditions="Review when capacity changes."))


def manual_proposal(reason):
    return frappe.as_json(dict(
        engagement_summary="A founder-reviewed route that preserves the opportunity.", rationale=reason,
        recommended_next_action="Review one practical requirement.",
        tasks=[dict(point="Opportunity", title="Review the next requirement", details=reason,
            evidence_of_progress="Record the outcome and what changed.")],
        revalidation_items=[], assumptions_to_revisit=[], commitments_to_review=[],
        alternatives_considered=[], commercial_concerns=[], boundary_conflicts=[]))


current = ""
states = ("Part-time", "Full-time", "Paused", "Shelved")
for source in states:
    if current != source:
        transition = values(source, 4 if source in ("Part-time", "Full-time") else 0,
            200 if source in ("Part-time", "Full-time") else 0)
        context = engagement.transition_context(opportunity_id, transition)
        if not current:
            repeated_context = engagement.transition_context(opportunity_id, transition)
            assert context["context_signature"] == repeated_context["context_signature"], \
                "A first-time engagement review must remain stable before founder approval"
        engagement.apply_manual_transition(opportunity_id, transition, context_signature=context["context_signature"],
            proposal=manual_proposal("Record this engagement state."))
        current = source
    for target in states:
        if target == source:
            continue
        transition = values(target, 4 if target in ("Part-time", "Full-time") else 0,
            200 if target in ("Part-time", "Full-time") else 0)
        context = engagement.transition_context(opportunity_id, transition)
        engagement.apply_manual_transition(opportunity_id, transition, context_signature=context["context_signature"],
            proposal=manual_proposal("Transition from {} to {}.".format(source, target)))
        current = target

record = frappe.get_doc("Product Validation", opportunity_id)
assert record.engagement_state == current
assert record.lifecycle_stage == "Conceptualize"
assert frappe.db.exists("Validation Evidence", evidence_id)
assert frappe.db.count("Validation Engagement Event", {"validation": opportunity_id}) >= 12

transition = values("Part-time", 4, 200, "Restore a known opportunity allocation")
context = engagement.transition_context(opportunity_id, transition)
engagement.apply_manual_transition(opportunity_id, transition, context_signature=context["context_signature"],
    proposal=manual_proposal("Restore a bounded part-time allocation."))
record = frappe.get_doc("Product Validation", opportunity_id)

# Known allocations across sibling opportunities cannot exceed the founder's declared time or protected-capital boundary.
sibling_id = validation.create_validation(business_id, frappe.as_json(dict(
    title="Sibling opportunity", opportunity="A second opportunity.", target_group="Local firms")))
transition = values("Part-time", 4, 100, "Record a second founder allocation")
context = engagement.transition_context(sibling_id, transition)
engagement.apply_manual_transition(sibling_id, transition, context_signature=context["context_signature"],
    proposal=manual_proposal("Keep a modest allocation on this opportunity."))
other_owner = "opportunity-owner@example.com"
if not frappe.db.exists("User", other_owner):
    frappe.get_doc(dict(doctype="User", email=other_owner, first_name="Opportunity", last_name="Owner",
        enabled=1, send_welcome_email=0)).insert(ignore_permissions=True)
frappe.db.set_value("Product Validation", sibling_id, "owner", other_owner)
third_id = validation.create_validation(business_id, frappe.as_json(dict(
    title="Third opportunity", opportunity="A third opportunity.", target_group="Local firms")))
time_rejected = False
try:
    transition = values("Full-time", 8, 0, "Test shared time allocation")
    context = engagement.transition_context(third_id, transition)
    engagement.apply_manual_transition(third_id, transition, context_signature=context["context_signature"],
        proposal=manual_proposal("This should be rejected by the time boundary."))
except Exception as exc:
    time_rejected = "time" in str(exc).lower()
assert time_rejected, "Shared founder time boundary was not enforced"

capital_rejected = False
try:
    transition = values("Part-time", 1, 400, "Test shared capital allocation")
    context = engagement.transition_context(third_id, transition)
    engagement.apply_manual_transition(third_id, transition, context_signature=context["context_signature"],
        proposal=manual_proposal("This should be rejected by the protected-capital boundary."))
except Exception as exc:
    capital_rejected = "capital" in str(exc).lower()
assert capital_rejected, "Protected capital boundary was not enforced"

# A blocked opportunity-specific requirement stays auditable and gets a same-state reorganization route.
private = engagement.private_plan(opportunity_id)
task = next(item for item in private["flow"]["tasks"] if item.get("active", True))
engagement.update_task(opportunity_id, task["id"], "Can't meet", "The available time changed.")
same_state = values(record.engagement_state, private["hours_per_week"], private["new_capital_limit"],
    "Reorganize a requirement without changing engagement.")
context = engagement.transition_context(opportunity_id, same_state, allow_same=True)
engagement.apply_manual_transition(opportunity_id, same_state, context_signature=context["context_signature"],
    proposal=manual_proposal("Replace the blocked task with a smaller reversible step."), allow_same=True)
assert frappe.get_doc("Product Validation", opportunity_id).engagement_state == record.engagement_state
assert frappe.db.count("Validation Engagement Event", {"validation": opportunity_id}) >= 13

# AI proposals are stored before approval; client edits remain distinguishable from the original output.
connection = frappe.get_doc(dict(doctype=config.CONNECTION, connection_id="engagement-proposal-test",
    provider_type="openai", api_key="test-only", model="sample")).insert(ignore_permissions=True)
settings = frappe.get_single(config.SETTINGS)
settings.enabled = 1
settings.default_provider = connection.name
settings.save(ignore_permissions=True)
transition = values(record.engagement_state, 3, 100, "Review a founder-editable AI route")
disclosure = engagement.transition_disclosure(opportunity_id, transition, "[]", True)
suggestion = {
    "engagement_summary": "A bounded route keeps this opportunity moving alongside existing commitments.",
    "rationale": "Start with one manageable task and record what it teaches.",
    "recommended_next_action": "Talk with one purchasing decision-maker.",
    "tasks": [{"point": "Opportunity", "title": "Talk with one buyer", "details": "Ask about the current workflow.",
        "evidence_of_progress": "Record the buyer's response."}],
    "revalidation_items": [], "assumptions_to_revisit": [], "commitments_to_review": [],
    "alternatives_considered": [{"route": "Pause outreach", "tradeoff": "Preserves time but delays learning."}],
    "commercial_concerns": [], "boundary_conflicts": [],
}
with patch.object(providers, "request", return_value=(json.dumps(suggestion), (10, 5))):
    proposed = engagement.propose_transition(opportunity_id, transition, "[]", disclosure["policy_signature"], True)
assert proposed["ok"] and proposed["proposal_id"]
proposal_doc = frappe.get_doc(engagement.PROPOSAL, proposed["proposal_id"])
assert frappe.parse_json(proposal_doc.original_proposal) == suggestion
edited = dict(suggestion, rationale="I will start with a shorter conversation and review what I learn.")
engagement.apply_ai_transition(opportunity_id, transition, "[]", proposed["context_signature"],
    proposed["policy_signature"], proposed["proposal_id"], frappe.as_json(edited), True)
proposal_doc.reload()
assert proposal_doc.status == "Applied" and proposal_doc.founder_modified
assert frappe.parse_json(proposal_doc.approved_proposal)["rationale"] == edited["rationale"]
assert frappe.parse_json(proposal_doc.original_proposal) == suggestion
tamper_rejected = False
try:
    proposal_doc.status = "Stale"
    proposal_doc.save(ignore_permissions=True)
except (frappe.ValidationError, frappe.PermissionError):
    tamper_rejected = True
assert tamper_rejected, "Direct proposal updates must not bypass the review workflow"

frappe.db.rollback()
print("Founder engagement and adaptive flow checks passed")
