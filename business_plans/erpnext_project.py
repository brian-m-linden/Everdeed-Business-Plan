"""Optional, one-way conversion of plan content into ERPNext work."""

import hashlib
from datetime import date

import frappe

from . import planning

LINK = "Planning Project Link"
SOURCE_TYPES = ("Planning Action", "Business Milestone")


def idempotency_key(site, business_id, mode, title):
    value = "\0".join((site, business_id, mode, title.strip().casefold()))
    return hashlib.sha256(value.encode()).hexdigest()


def installed():
    return (
        "erpnext" in frappe.get_installed_apps()
        and frappe.db.exists("DocType", "Project")
        and frappe.db.exists("DocType", "Task")
    )


def _date(value, label):
    if not value:
        return None
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        frappe.throw(f"{label} must be a valid date")


def _items(business, plan):
    result = []
    for doctype in SOURCE_TYPES:
        for row in planning.find(doctype, business, stage="Open"):
            title = (row.record_key or "").strip()
            if not title:
                continue
            payload = planning.data(row)
            result.append(
                {
                    "id": row.name,
                    "doctype": doctype,
                    "title": title[:140],
                    "due": payload.get("due"),
                    "description": payload.get("decision")
                    or payload.get("target")
                    or "",
                    "source_doctype": doctype,
                    "source_id": row.name,
                }
            )

    covered = set()
    for row in plan.plan_sections:
        heading = (row.heading or "").strip()
        narrative = frappe.utils.strip_html_tags(row.narrative or "").strip()
        if not heading or not narrative:
            continue
        covered.add(heading.casefold())
        result.append(
            {
                "id": "section:" + row.name,
                "doctype": "Plan Section",
                "title": ("Advance: " + heading)[:140],
                "due": None,
                "description": narrative,
                "source_doctype": "Plan Section",
                "source_id": row.name,
            }
        )

    for fieldname, heading in (
        ("executive_summary", "Executive Summary"),
        ("products_and_services", "Products and Services"),
        ("target_market_and_competition", "Target Market and Competition"),
        ("sales_and_marketing", "Sales and Marketing"),
        ("operations_and_team", "Operations and Team"),
        ("financial_projections", "Financial Projections"),
        ("funding_needs", "Funding Needs"),
        ("milestones_and_risks", "Milestones and Risks"),
    ):
        narrative = (plan.get(fieldname) or "").strip()
        if not narrative or heading.casefold() in covered:
            continue
        result.append(
            {
                "id": "section:legacy:" + fieldname,
                "doctype": "Plan Section",
                "title": "Advance: " + heading,
                "due": None,
                "description": frappe.utils.strip_html_tags(narrative).strip(),
                "source_doctype": "Business Plan",
                "source_id": fieldname,
            }
        )
    return result


def options(business_id):
    if not installed():
        return {
            "available": False,
            "items": [],
            "active_revision": None,
            "company_required": False,
        }
    business = planning.access(business_id, ["Owner"])
    plan = frappe.get_doc("Business Plan", business.plan_id)
    plan.check_permission("read")
    company_field = frappe.get_meta("Project").get_field("company")
    return {
        "available": True,
        "items": _items(business, plan),
        "active_revision": business.active_revision,
        "company_required": bool(company_field and company_field.reqd),
    }


def _plan_notes(plan):
    return (
        f"Created from Business Plan {plan.name}. "
        "Selected work items are a one-time execution snapshot; "
        "the full plan and financial information remain in Business Plans."
    )


def create(business_id, values):
    if not installed():
        frappe.throw("Install ERPNext on this site to create a Project")
    if not isinstance(values, dict):
        frappe.throw("Project conversion details must be an object")

    business = planning.access(business_id, ["Owner"], True)
    if values.get("active_revision") != business.active_revision:
        frappe.throw(
            "The forecast changed. Reload Planning Desk and review the conversion again."
        )
    plan = frappe.get_doc("Business Plan", business.plan_id)
    plan.check_permission("read")

    mode = values.get("mode")
    if mode not in ("Ongoing", "Initiative"):
        frappe.throw(
            "Choose an ongoing business Project or a time-bounded initiative"
        )
    raw_title = values.get("title")
    title = raw_title.strip() if isinstance(raw_title, str) else ""
    if not title:
        frappe.throw("Enter a Project title")
    if len(title) > 140:
        frappe.throw("Project titles can be up to 140 characters")

    start = _date(values.get("start_date"), "Start date")
    end = _date(values.get("end_date"), "End date")
    if mode == "Initiative" and (not start or not end):
        frappe.throw("An initiative needs both a start date and an end date")
    if mode == "Ongoing" and end:
        frappe.throw("Leave the end date blank for an ongoing business Project")
    if start and end and end < start:
        frappe.throw("Project end date must be on or after its start date")

    if not frappe.has_permission("Project", "create") or not frappe.has_permission(
        "Task", "create"
    ):
        frappe.throw(
            "You need permission to create ERPNext Projects and Tasks",
            frappe.PermissionError,
        )

    project_meta = frappe.get_meta("Project")
    company = values.get("company") or None
    company_field = project_meta.get_field("company")
    if company_field and company_field.reqd and not company:
        frappe.throw("Select the ERPNext Company for this Project")
    if company and not frappe.db.exists("Company", company):
        frappe.throw("Select a valid ERPNext Company")

    selected = values.get("items") or []
    if isinstance(selected, str):
        selected = frappe.parse_json(selected)
    if not isinstance(selected, list) or not selected:
        frappe.throw("Select at least one planning item")
    if any(not isinstance(item, str) for item in selected):
        frappe.throw("Planning item identifiers must be text")
    available = {item["id"]: item for item in _items(business, plan)}
    if len(selected) != len(set(selected)) or any(
        item not in available for item in selected
    ):
        frappe.throw(
            "The selected planning items changed. Reload and review them again."
        )
    selected_items = [available[item] for item in selected]

    key = idempotency_key(frappe.local.site, business.name, mode, title)
    existing = frappe.get_all(
        LINK,
        filters={"idempotency_key": key},
        fields=["name", "erpnext_project"],
        limit=1,
    )
    if not existing:
        existing = frappe.get_all(
            LINK,
            filters={"business_id": business.name, "mode": mode, "title": title},
            fields=["name", "erpnext_project"],
            limit=1,
        )
    if existing:
        if frappe.db.exists("Project", existing[0].erpnext_project):
            return {
                "project": existing[0].erpnext_project,
                "link": existing[0].name,
                "existing": True,
            }
        frappe.throw(
            "A conversion link already exists, but its ERPNext Project is missing"
        )

    project = frappe.get_doc(
        {
            "doctype": "Project",
            "project_name": title,
            "status": "Open",
            "company": company,
            "expected_start_date": start,
            "expected_end_date": end if mode == "Initiative" else None,
        }
    )
    if project_meta.has_field("notes"):
        project.notes = _plan_notes(plan)
    project.insert()

    created_tasks = []
    task_meta = frappe.get_meta("Task")
    task_due_field = next(
        (
            fieldname
            for fieldname in ("exp_end_date", "expected_end_date")
            if task_meta.has_field(fieldname)
        ),
        None,
    )
    for item in selected_items:
        task_fields = {
            "doctype": "Task",
            "subject": item["title"],
            "project": project.name,
            "status": "Open",
            "is_milestone": int(item["doctype"] == "Business Milestone"),
            "description": "\n\n".join(
                part
                for part in (
                    str(item["description"] or ""),
                    f"Generated from {item['source_doctype']} {item['source_id']} "
                    f"in Business Plan {plan.name}.",
                )
                if part
            ),
        }
        if item["due"] and task_due_field:
            task_fields[task_due_field] = (
                f"{item['due']} 00:00:00"
                if task_due_field == "exp_end_date"
                else item["due"]
            )
        task = frappe.get_doc(task_fields)
        task.insert()
        created_tasks.append(task.name)

    link = frappe.get_doc(
        {
            "doctype": LINK,
            "business_id": business.name,
            "business_plan": plan.name,
            "mode": mode,
            "title": title,
            "idempotency_key": key,
            "erpnext_project": project.name,
            "source_revision": business.active_revision or "",
            "source_items": frappe.as_json(
                [
                    {"doctype": item["source_doctype"], "name": item["source_id"]}
                    for item in selected_items
                ]
            ),
            "created_by": frappe.session.user,
        }
    ).insert(ignore_permissions=True)
    return {"project": project.name, "link": link.name, "tasks": created_tasks}
