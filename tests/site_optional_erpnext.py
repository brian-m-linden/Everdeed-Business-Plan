"""Verify the optional ERPNext integration stays hidden on Frappe-only sites."""

import frappe

frappe.init(site="plain.local")
frappe.connect()
from business_plans import planning, erpnext_crm, validation

assert "erpnext" not in frappe.get_installed_apps()
assert not erpnext_crm.installed()
assert not planning.catalog()["erpnext_available"]
assert planning.project_options("unused") == {
    "available": False,
    "items": [],
    "active_revision": None,
    "company_required": False,
}
business_id = planning.create(
    frappe.as_json(
        dict(
            name="EverDeed Lifecycle Test",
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
opportunity_id = validation.create_validation(
    business_id,
    frappe.as_json(
        dict(
            title="Lifecycle test opportunity",
            opportunity="Validate a customer problem.",
            target_group="Purchasing teams",
        )
    ),
)
alternative_id = validation.add_alternative(
    opportunity_id,
    frappe.as_json(
        {
            "alternative_name": "Do nothing",
            "alternative_type": "Do nothing",
            "customer_group": "Purchasing teams",
            "why_chosen": "No information recorded yet.",
        }
    ),
)
board = validation.board(business_id)
assert not board["erpnext_crm_available"]
assert not board["erpnext_project_available"]
assert board["validations"][0]["lifecycle_stage"] == "Conceptualize"
assert board["validations"][0]["alternatives"][0]["name"] == alternative_id
update = validation.stakeholder_update(opportunity_id, "Lender")
assert update["review_required"] and "Lender" in update["audience"]
frappe.db.rollback()
print("Frappe-only optional integration passed")
