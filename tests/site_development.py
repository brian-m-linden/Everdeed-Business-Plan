"""Run with the Frappe v16 bench Python on a disposable Frappe-only site."""
import os
from copy import deepcopy
from unittest.mock import patch

import frappe

frappe.init(site=os.environ.get("PITCH_TEST_SITE", "plain.local"), sites_path=os.environ.get("FRAPPE_SITES_PATH", "."))
frappe.connect()

from business_plans import development, funding, planning, validation
from business_plans_finance import calculate_forecast


business_id = planning.create(frappe.as_json({
    "name": "Development Workflow Test", "option": "Blank Lean", "start": "2026-01",
    "currency": "CAD", "fiscal": 1, "stage": "Startup", "jurisdiction": "Neutral",
    "illustrative": False,
}), preview=0)

# Canadian intake stays non-blocking and source-backed classifications need an exact quote.
establishment = development.start_establishment(business_id, "Canada", "Nova Scotia", "Halifax", 1)
initial = frappe.get_doc(development.RECORD, establishment)
assert len(development.decode(initial.payload)["requirements"]) == 12
req = development.decode(initial.payload)["requirements"][0]
with patch("business_plans.funding.fetch_source", return_value=("An exact official requirement passage. " + "Source details " * 20, "a" * 64)):
    development.research_establishment_source(business_id, establishment, req["id"], "https://novascotia.ca/example")
development.confirm_establishment_requirement(business_id, establishment, req["id"], "Conditional", "Not applicable", "The owner documented why the condition does not apply.", "An exact official requirement passage.")
action_id = development.requirement_to_action(business_id, establishment, req["id"])
assert frappe.db.exists("Planning Action", action_id)
stored_establishment = frappe.get_doc(development.RECORD, establishment)
stored_payload = development.decode(stored_establishment.payload)
stored_req = next(row for row in stored_payload["requirements"] if row["id"] == req["id"])
tampered = deepcopy(stored_payload)
next(row for row in tampered["requirements"] if row["id"] == req["id"]).update(
    source_text="fabricated", source_hash="0" * 64, source_quote="fabricated", source_confirmed=False,
    reviewed_by="Administrator", erpnext_task="NOT-A-TASK")
direct_edit_rejected = False
direct_doc = frappe.get_doc(development.RECORD, establishment)
direct_doc.payload = frappe.as_json(tampered)
try:
    direct_doc.save(ignore_permissions=True)
except frappe.PermissionError:
    direct_edit_rejected = True
assert direct_edit_rejected, "Native document writes must not bypass official source verification"
development.save_record(business_id, "Establishment", stored_establishment.title, frappe.as_json(tampered), establishment)
retained = next(row for row in development.decode(frappe.get_doc(development.RECORD, establishment).payload)["requirements"] if row["id"] == req["id"])
assert retained["source_text"] == stored_req["source_text"] and retained["source_hash"] == stored_req["source_hash"]
assert retained["source_quote"] == stored_req["source_quote"] and retained.get("erpnext_task") == stored_req.get("erpnext_task")

# Offering assumptions create a separate deterministic forecast revision and expose capacity.
opportunity = validation.create_validation(business_id, frappe.as_json({"title": "New service", "opportunity": "A defined customer problem", "target_group": "Local businesses"}))
offering = development.save_record(business_id, "Offering", "Field Service", frappe.as_json({
    "name": "Field Service", "offering_type": "Service", "description": "A tested installation service",
    "validation": opportunity, "price": "250", "direct_cost": "40", "labour_cost": "75", "currency": "CAD",
    "unit": "job", "max_capacity": 12, "capacity_period": "per month",
}))
result = development.apply_offering_to_forecast(business_id, offering, 14, "2026-01", 1)
assert result["capacity_warning"] and result["revision"]
revised = planning.current(planning.access(business_id))
assert any(line.get("offering_id") == offering for line in revised["model"]["lines"])
assert revised["result"]["months"]
foreign_offering = development.save_record(business_id, "Offering", "Foreign currency service", frappe.as_json({
    "name": "Foreign currency service", "currency": "USD", "price": "100", "direct_cost": "10"}))
currency_rejected = False
try:
    development.apply_offering_to_forecast(business_id, foreign_offering, 1, "2026-01", 1)
except frappe.ValidationError:
    currency_rejected = True
assert currency_rejected, "A foreign-currency offering must not enter a CAD forecast silently"

# Plan snapshots must choose the newest actual revision for a selected month.
business = planning.access(business_id)
planning.record(planning.ACT, business, "2026-01", {"revenue": "10000", "direct": "0", "expenses": "0", "payroll": "0"})
planning.record(planning.ACT, business, "2026-01", {"revenue": "8000", "direct": "0", "expenses": "0", "payroll": "0"})
actual_snapshot = development.plan_content(business, {"sections": ["Financial forecasts and statements"], "actual_periods": ["2026-01"]})
assert actual_snapshot["sections"]["Financial forecasts and statements"]["selected_actuals"]["2026-01"]["revenue"] == "8000"

# Founder voice can be translated without sending the rest of the plan, and the reviewed pair freezes together.
with patch("business_plans.config.resolve", return_value=({
    "id": "local-test-provider", "type": "openai", "model": "mock-model",
    "data_residency": "Local test only", "retention_notice": "No external request",
    "operator_managed": True, "input_per_million": 0, "output_per_million": 0,
}, (30, 2048))), patch("business_plans.providers.request", return_value=(frappe.as_json({"advice": "A reviewed, decision-ready description."}), (12, 8))) as draft_call:
    translation = development.translate_plan_section(business_id, "Executive summary", "I help small shops get the equipment working again.", "Bank or lender")
assert translation["result"]["advice"] == "A reviewed, decision-ready description."
sent = draft_call.call_args.args[2]
assert sent["founder_words"] == "I help small shops get the equipment working again."
assert sent["section"] == "Executive summary" and sent["preferences"]["audience"] == "Bank or lender"
assert sent["evidence"] == {}, "The translation request should not send unrelated saved plan fields"
translated = development.plan_content(business, {"sections": ["Executive summary"], "audience": "Bank or lender", "section_translations": {"Executive summary": {
    "founder_words": "I help small shops get the equipment working again.",
    "decision_ready_version": "A reviewed, decision-ready description.",
    "ai_audience": "Bank or lender",
}}})
translated_section = translated["sections"]["Executive summary"]
assert translated_section["narrative"] == "A reviewed, decision-ready description."
assert translated_section["founder_words"].startswith("I help small shops")
audience_change_rejected = False
try:
    development.freeze_plan(business_id, frappe.as_json({"title": "Wrong audience", "audience": "Investor", "framework": "Lean", "section_translations": {"Executive summary": {
        "founder_words": "I help small shops get the equipment working again.",
        "decision_ready_version": "A reviewed, decision-ready description.",
        "ai_audience": "Bank or lender",
    }}}), frappe.as_json(["Executive summary"]))
except frappe.ValidationError:
    audience_change_rejected = True
assert audience_change_rejected, "An AI translation must be reviewed or regenerated when its audience changes"

# The compiler can include the selected funding application's confirmed checklist and exact source citation.
channel = funding.create_channel(business_id, frappe.as_json({"organization_name": "Test Lending Organization", "channel_name": "Equipment Funding Program", "official_url": "https://example.org/program", "official_domains": "example.org"}))
application = funding.create_application(business_id, frappe.as_json({"channel": channel, "application_title": "Equipment Funding Request", "requested_amount": "25000", "currency": "CAD", "purpose": "Equipment purchase"}))
quote = "Applicants must provide a current cash flow forecast."
with patch("business_plans.funding.fetch_source", return_value=(quote + " Additional official guidance for this test.", "b" * 64)):
    funding.add_manual_requirement(application, "Current cash flow forecast", "Required", "https://example.org/program", quote, "Application guide · Financial section")
funding_snapshot = development.plan_content(business, {"sections": ["Funding application requirements"], "funding_application": application})
funding_record = funding_snapshot["sections"]["Funding application requirements"]["records"][0]
assert funding_record["requirements"][0]["source_quote"] == quote
assert funding_record["requirements"][0]["source_url"] == "https://example.org/program"
assert funding_record["requirements"][0]["confirmation"] == "Confirmed by owner"
compiled = development.freeze_plan(business_id, frappe.as_json({
    "title": "Reviewed lender package", "audience": "Bank or lender", "framework": "Traditional",
    "funding_application": application,
    "section_translations": {"Executive summary": {
        "founder_words": "I help small shops get the equipment working again.",
        "decision_ready_version": "A reviewed, decision-ready description.",
        "ai_audience": "Bank or lender",
    }},
}), frappe.as_json(["Executive summary", "Funding application requirements"]))
compiled_payload = development.decode(frappe.get_doc(development.RECORD, compiled["version"]).payload)
assert compiled_payload["sections"]["Executive summary"]["founder_words"].startswith("I help small shops")
assert compiled_payload["sections"]["Funding application requirements"]["records"][0]["requirements"][0]["source_quote"] == quote
assert compiled["files"]["docx"].startswith("/private/files/")

# Applications are not forecast cash; received funding is, with a deterministic debt schedule.
capital = development.save_record(business_id, "Capital Plan", "Equipment funding", frappe.as_json({"uses": "Purchase of equipment", "items": [
    {"id": "application-1", "direction": "Source", "source_type": "Loan", "amount": "12000", "currency": "CAD", "status": "Funding application", "date": "2026-01"},
    {"id": "received-1", "direction": "Source", "source_type": "Loan", "amount": "12000", "currency": "CAD", "status": "Funds received", "date": "2026-01", "annual_rate": 6, "periods": 36, "payments_per_year": 12, "defer_periods": 3},
    {"id": "use-1", "direction": "Use", "source_type": "Working capital use", "amount": "5000", "currency": "CAD", "status": "Approved commitment", "date": "2026-01"},
]}))
revision = development.apply_capital_to_forecast(business_id, capital, frappe.as_json(["received-1"]), 1)
snapshot = planning.data(planning.get(planning.REV, planning.access(business_id), revision))
assert any(row.get("capital_item_id") == "received-1" and row["kind"] == "draw" for row in snapshot["model"]["lines"])
assert not any(row.get("capital_item_id") == "application-1" for row in snapshot["model"]["lines"])
assert any(row["kind"] == "repayment" for row in snapshot["model"]["lines"])
assert any(row["label"].startswith("Capitalized deferred interest") for row in snapshot["model"]["lines"])
capitalized = next(row for row in snapshot["model"]["lines"] if row["label"].startswith("Capitalized deferred interest"))
assert capitalized["kind"] == "capitalized_interest"
assert not any(event["label"] == capitalized["label"] for event in snapshot["result"]["events"])

# Risk records retain contingency data. Compiler freezes selected approved records and files.
risk = development.save_record(business_id, "Business Risk", "Supplier delay", frappe.as_json({"category": "Supplier", "description": "A long lead-time machine may arrive late.", "trigger": "Supplier misses agreed dispatch date", "contingency": "Phase production and use the secondary supplier."}))
forecast_doc = planning.get(planning.REV, planning.access(business_id), revision)
forecast_doc.stage = "Published"
forecast_doc.save(ignore_permissions=True)
profile = {"title": "Lender-ready plan", "audience": "Bank or lender", "framework": "Traditional", "forecast_revision": revision, "evidence_ids": []}
frozen = development.freeze_plan(business_id, frappe.as_json(profile), frappe.as_json(["Executive summary", "Products and services", "Financial forecasts and statements", "Milestones and contingencies"]))
plan_version = frappe.get_doc(development.RECORD, frozen["version"])
assert plan_version.record_type == "Plan Version" and plan_version.status == "Frozen"
assert not development.has_permission(plan_version, frappe.session.user, "write")
assert not development.has_permission(plan_version, frappe.session.user, "delete")
assert frozen["files"]["pdf"].startswith("/private/files/")
assert frozen["files"]["docx"].startswith("/private/files/")
assert frappe.db.exists(development.RECORD, {"business_id": business_id, "record_type": "Business Risk", "name": risk})
assert not development.board(business_id)["erpnext_available"]

reader = "development-reader@example.com"
if not frappe.db.exists("User", reader):
    frappe.get_doc(dict(doctype="User", email=reader, first_name="Development Reader", enabled=1,
        send_welcome_email=0)).insert(ignore_permissions=True)
business = frappe.get_doc("Planning Business", business_id)
business.append("members", {"account": reader, "responsibility": "Reader"})
business.save(ignore_permissions=True)
frappe.set_user(reader)
reader_board = development.board(business_id)
assert reader_board["actuals"] == []
assert all(not records for records in reader_board["records"].values())
assert reader_board["evidence"] == [] and reader_board["pitch_decks"] == []
capital_doc = frappe.get_doc(development.RECORD, capital)
assert not development.has_permission(capital_doc, reader, "read")
frappe.set_user("Administrator")

frappe.db.rollback()
print("Frappe-only establishment, offerings, capital and plan compiler workflows passed")
