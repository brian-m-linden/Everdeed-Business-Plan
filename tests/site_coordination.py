"""Verify founder capacity accounting and cooperative coordination on Frappe v16."""

import frappe

frappe.init(site="plain.local")
frappe.connect()

from business_plans import coordination, founder_context, planning


business_id = planning.create(
    frappe.as_json(dict(name="EverDeed Coordination Test", option="Blank Lean", start="2026-01",
        currency="CAD", fiscal=1, stage="Startup", jurisdiction="Neutral", illustrative=False)),
    preview=0,
)
founder_context.save_intake(business_id, frappe.as_json({"answers": {
    "time": {"certainty": "Known", "hours_per_week": 12, "constraints": "Employment and family time are protected."},
    "money": {"certainty": "Known", "currency": "CAD", "available_capital": 1500, "protected_capital": 500},
    "funding": {"certainty": "Unknown", "next_step": "Review timing."},
    "priorities": {"protected": "Employment and family responsibilities."},
    "unknowns": {"items": "Buyer budget", "next_step": "Ask a buyer."},
}}))

organizations = []
for label in ("Advisor Network", "Business Centre"):
    organizations.append(frappe.get_doc(dict(doctype=coordination.ORG,
        organization_name="EverDeed Test " + label, organization_type="Mentor organization",
        profile_status="Ready", coordination_contact="Program advisor", coordination_email="advisor@example.test",
        official_sources="https://example.test/{}".format(label.lower().replace(" ", "-")))).insert(ignore_permissions=True).name)

for index, organization in enumerate(organizations):
    frappe.get_doc(dict(doctype=coordination.PROGRAM, program_name="Support cohort {}".format(index + 1),
        organization=organization, profile_status="Ready", participation_requirements="Monthly update",
        expected_commitments="One progress meeting", available_services="Mentoring and education",
        coordination_contact="Program advisor", coordination_email="advisor@example.test",
        official_sources="https://example.test/program-{}".format(index + 1))).insert(ignore_permissions=True)

for organization in organizations:
    commitment = coordination.add_commitment(business_id, frappe.as_json(dict(
        commitment="Monthly progress update", organization=organization, expected_minutes=30,
        period="Monthly", status="Active", expected_outcome="Coordinate support")))
    coordination.add_activity(business_id, frappe.as_json(dict(
        activity_date=frappe.utils.today(), record_type="Actual", resource_area="Administrative Effort",
        category="Reporting", activity="Prepare monthly progress update", minutes=45,
        organization=organization, commitment=commitment, work_item_key="monthly-progress-update",
        benefit_observed="Shared progress evidence")))

board = coordination.board(business_id)
assert board["indicators"]["administrative_minutes"] == 90
assert board["indicators"]["time_minutes"] == 90
assert len(board["possible_overlaps"]) == 1
assert board["breakdowns"]["organization"]["rows"]
assert board["commitments"][0]["actual_minutes_recorded"] == 45

consent_rejected = False
try:
    coordination.create_summary(business_id, frappe.as_json(dict(
        organization=organizations[0], include_capacity="0", include_commitments="1",
        consent_confirmed="0", period_start=frappe.utils.today(), period_end=frappe.utils.today())))
except Exception as exc:
    consent_rejected = "consent" in str(exc).lower() or "confirm" in str(exc).lower()
assert consent_rejected, "A string false value must not satisfy explicit sharing consent"

summary = coordination.create_summary(business_id, frappe.as_json(dict(
    organization=organizations[0], include_capacity="1", include_commitments="1",
    consent_confirmed="1", requested_assistance="Coordinate reporting",
    period_start=frappe.utils.today(), period_end=frappe.utils.today(),
    selected_artifacts=[{"doctype": "Business Plan", "name": frappe.get_doc("Planning Business", business_id).plan_id}])))
assert summary["snapshot"]["capacity"] is not None
assert all(item["organization"] == organizations[0] for item in summary["snapshot"]["commitments"])
exported = coordination.export_summary(summary["name"], detailed="1")
assert exported["hash"] == summary["hash"]
assert "selected_artifacts" in exported["content"]

request = coordination.add_request(business_id, frappe.as_json(dict(
    organization=organizations[0], request_type="Consolidate reporting", subject="Reuse the monthly update",
    details="Can this evidence satisfy the second program update?")))
coordination.record_request_event(request, "Response received", "The organizations will coordinate the update.")
events = frappe.get_all(coordination.REQUEST_EVENT, filters={"request": request}, fields=["event_type"])
assert {item.event_type for item in events} == {"Request prepared", "Response received"}
assert len(events) == 2
assert frappe.get_doc(coordination.REQUEST, request).status == "Response Received"

frappe.db.rollback()
print("Founder capacity and coordination checks passed")
