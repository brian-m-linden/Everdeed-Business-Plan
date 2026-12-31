"""Run with the Frappe v16 bench Python on a disposable Frappe-only site."""
import os
from unittest.mock import patch

import frappe

frappe.init(site=os.environ.get("PITCH_TEST_SITE", "plain.local"), sites_path=os.environ.get("FRAPPE_SITES_PATH", "."))
frappe.connect()

from business_plans import development, planning, validation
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

# Risk records retain contingency data. Compiler freezes selected approved records and files.
risk = development.save_record(business_id, "Business Risk", "Supplier delay", frappe.as_json({"category": "Supplier", "description": "A long lead-time machine may arrive late.", "trigger": "Supplier misses agreed dispatch date", "contingency": "Phase production and use the secondary supplier."}))
forecast_doc = planning.get(planning.REV, planning.access(business_id), revision)
forecast_doc.stage = "Published"
forecast_doc.save(ignore_permissions=True)
profile = {"title": "Lender-ready plan", "audience": "Bank or lender", "framework": "Traditional", "forecast_revision": revision, "evidence_ids": []}
frozen = development.freeze_plan(business_id, frappe.as_json(profile), frappe.as_json(["Executive summary", "Products and services", "Financial forecasts and statements", "Milestones and contingencies"]))
plan_version = frappe.get_doc(development.RECORD, frozen["version"])
assert plan_version.record_type == "Plan Version" and plan_version.status == "Frozen"
assert frozen["files"]["pdf"].startswith("/private/files/")
assert frozen["files"]["docx"].startswith("/private/files/")
assert frappe.db.exists(development.RECORD, {"business_id": business_id, "record_type": "Business Risk", "name": risk})
assert not development.board(business_id)["erpnext_available"]

frappe.db.rollback()
print("Frappe-only establishment, offerings, capital and plan compiler workflows passed")
