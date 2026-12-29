"""ERPNext v16 Project conversion check on a disposable ERPNext site."""

import frappe

frappe.init(site="erp.local")
frappe.connect()
assert "erpnext" in frappe.get_installed_apps()

from business_plans import planning

assert planning.catalog()["erpnext_available"]
bid = planning.create(
    frappe.as_json(
        dict(
            name="Project Conversion Test",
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
business = planning.access(bid)
plan = frappe.get_doc("Business Plan", business.plan_id)
if plan.plan_sections:
    section = plan.plan_sections[0]
else:
    section = plan.append("plan_sections", {})
section.heading = "Sales and Marketing"
section.narrative = "Set up and test the first sales channel."
plan.save()
action = planning.record(
    "Planning Action",
    business,
    "Open a sales channel",
    dict(
        owner=frappe.session.user,
        due="2026-03-15",
        decision="Prepare and launch the first sales channel.",
    ),
    "Open",
)
choices = planning.project_options(bid)
assert choices["available"] and choices["company_required"]
assert len(choices["items"]) >= 3
assert frappe.get_meta("Planning Project Link").get_field("idempotency_key").unique
items = [item["id"] for item in choices["items"]]
company = frappe.db.get_value("Company", {}, "name")
if not company:
    frappe.local.flags.ignore_chart_of_accounts = True
    try:
        company = frappe.get_doc(
            {
                "doctype": "Company",
                "company_name": "Project Conversion Test Company",
                "abbr": "PCTC",
                "default_currency": "CAD",
                "country": "Canada",
            }
        ).insert().name
    finally:
        frappe.local.flags.ignore_chart_of_accounts = False

ongoing = planning.create_erpnext_project(
    bid,
    frappe.as_json(
        dict(
            mode="Ongoing",
            title="Project Conversion Test · Operations",
            company=company,
            start_date="2026-01-01",
            end_date="",
            active_revision=business.active_revision,
            items=items,
        )
    ),
)
project = frappe.get_doc("Project", ongoing["project"])
assert "Created from Business Plan" in project.notes
assert "first sales channel" not in project.notes
tasks = frappe.get_all(
    "Task",
    filters={"project": project.name},
    fields=["subject", "is_milestone", "exp_end_date", "description"],
)
assert len(tasks) == len(items)
assert any(task.is_milestone for task in tasks)
assert any(
    task.subject == "Open a sales channel"
    and str(task.exp_end_date).startswith("2026-03-15")
    for task in tasks
)
assert any(
    task.subject == "Advance: Sales and Marketing"
    and "first sales channel" in task.description
    for task in tasks
)
assert all("Business Plan" in task.description for task in tasks)
assert planning.create_erpnext_project(
    bid,
    frappe.as_json(
        dict(
            mode="Ongoing",
            title="Project Conversion Test · Operations",
            company=company,
            start_date="2026-01-01",
            active_revision=business.active_revision,
            items=items,
        )
    ),
)["existing"]

try:
    frappe.get_doc(
        {
            "doctype": "Planning Project Link",
            "business_id": business.name,
            "business_plan": plan.name,
            "mode": "Ongoing",
            "title": "Concurrent duplicate",
            "idempotency_key": frappe.db.get_value(
                "Planning Project Link", ongoing["link"], "idempotency_key"
            ),
            "erpnext_project": "independent-project-reference",
            "created_by": frappe.session.user,
        }
    ).insert(ignore_permissions=True)
except frappe.UniqueValidationError:
    pass
else:
    raise AssertionError("Database accepted a duplicate conversion key")

initiative = planning.create_erpnext_project(
    bid,
    frappe.as_json(
        dict(
            mode="Initiative",
            title="Project Conversion Test · Launch",
            company=company,
            start_date="2026-02-01",
            end_date="2026-06-30",
            active_revision=business.active_revision,
            items=items,
        )
    ),
)
project = frappe.get_doc("Project", initiative["project"])
assert str(project.expected_start_date).startswith("2026-02-01")
assert str(project.expected_end_date).startswith("2026-06-30")
assert frappe.db.exists("Planning Project Link", initiative["link"])
frappe.db.rollback()
print("ERPNext ongoing and initiative Project conversions passed")
