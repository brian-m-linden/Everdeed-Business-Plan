"""Founder-owned capacity accounting and cooperative program coordination."""

import hashlib
import json
from datetime import timedelta
from urllib.parse import urlsplit

import frappe
from frappe.model.document import Document

from . import founder_context, planning


ACTIVITY = "Founder Capacity Activity"
COMMITMENT = "Founder Capacity Commitment"
ORG = "Support Organization"
PROGRAM = "Support Program"
REQUEST = "Coordination Request"
REQUEST_EVENT = "Coordination Request Event"
SUMMARY = "Founder Coordination Summary"
ALLOWED_ROLES = ("Owner", "Planner", "Approver", "Reviewer", "Reader")
EDIT_ROLES = ("Owner", "Planner", "Approver", "Reviewer")
MAX_TEXT = 12000


def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


def _text(value, label, required=False, limit=MAX_TEXT):
    value = "" if value is None else value
    if not isinstance(value, str):
        frappe.throw(label + " must be text")
    value = value.strip()
    if required and not value:
        frappe.throw("Enter " + label.lower())
    if len(value) > limit:
        frappe.throw(label + " is too long")
    return value


def _integer(value, label):
    try:
        number = int(value or 0)
    except (TypeError, ValueError):
        frappe.throw(label + " must be a non-negative whole number")
    if number < 0 or number > 1000000:
        frappe.throw(label + " must be between 0 and 1,000,000")
    return number


def _source_lines(value, required=False):
    lines = [line.strip() for line in (value or "").splitlines() if line.strip()]
    if required and not lines:
        frappe.throw("Add at least one official information source")
    for line in lines:
        parsed = urlsplit(line)
        if parsed.scheme not in ("https", "http") or not parsed.netloc:
            frappe.throw("Official information sources must be complete HTTP or HTTPS URLs")
    return lines


def _values(values):
    values = frappe.parse_json(values) if isinstance(values, str) else values
    if not isinstance(values, dict):
        frappe.throw("Enter a valid record")
    return values


def _checked(value):
    if isinstance(value, str):
        return value.strip().casefold() in ("1", "true", "yes", "on")
    return bool(value)


def _business(business_id, allow_reader=False):
    role = ALLOWED_ROLES if allow_reader else EDIT_ROLES
    return planning.access(business_id, role)


def _owner_record(doctype, name, business_id=None):
    doc = frappe.get_doc(doctype, name)
    if business_id and doc.business_id != business_id:
        frappe.throw("This record belongs to another Planning Business", frappe.PermissionError)
    if doc.founder_id != frappe.session.user:
        frappe.throw("This private founder record belongs to another account", frappe.PermissionError)
    _business(doc.business_id, allow_reader=True)
    return doc


def _profile_options():
    orgs = frappe.get_all(ORG, filters={"profile_status": "Ready"},
        fields=["name", "organization_name", "organization_type", "formal_cooperation"], order_by="organization_name asc")
    programs = frappe.get_all(PROGRAM, filters={"profile_status": "Ready"},
        fields=["name", "program_name", "organization"], order_by="program_name asc")
    return orgs, programs


def _organization_reference(organization, program=None):
    if not organization or not frappe.db.exists(ORG, organization):
        frappe.throw("Choose an available support organization")
    org = frappe.get_doc(ORG, organization)
    program_doc = None
    if program:
        if not frappe.db.exists(PROGRAM, program):
            frappe.throw("Choose an available support program")
        program_doc = frappe.get_doc(PROGRAM, program)
        if program_doc.organization != organization:
            frappe.throw("Choose a program belonging to the selected support organization")
    return org, program_doc


def _recipient(organization, program=None):
    org, program_doc = _organization_reference(organization, program)
    if org.profile_status != "Ready":
        frappe.throw("Complete the organization profile before creating a shareable summary")
    if program_doc and program_doc.profile_status != "Ready":
        frappe.throw("Complete the program profile before creating a shareable summary")
    return org, program_doc


def _current_period(start=None, end=None):
    today = frappe.utils.getdate(frappe.utils.today())
    if not end:
        end = today
    else:
        end = frappe.utils.getdate(end)
    if not start:
        start = end - timedelta(days=6)
    else:
        start = frappe.utils.getdate(start)
    if start > end or (end - start).days > 365:
        frappe.throw("Choose a valid period of up to one year")
    return start, end


def _capacity_context(business_id):
    context = founder_context.get_context(business_id)
    if not context.get("complete"):
        return context, None
    time = (context.get("answers") or {}).get("time") or {}
    raw_available = time.get("hours_per_week")
    try:
        available = float(raw_available) if raw_available not in (None, "") else None
    except (TypeError, ValueError):
        available = None
    return context, {"hours_per_week": available, "certainty": time.get("certainty") or "Unknown"}


def _actual_rows(business_id, founder_id, start, end):
    return frappe.get_all(ACTIVITY, filters={"business_id": business_id, "founder_id": founder_id,
        "record_type": "Actual", "activity_date": ["between", [str(start), str(end)]]},
        fields=["name", "activity_date", "resource_area", "category", "activity", "minutes", "organization", "program",
            "commitment", "opportunity", "work_item_key", "benefit_observed", "capacity_returned_minutes",
            "displaced_development_minutes", "evidence_doctype", "evidence_name", "evidence_file", "source_notes"],
        order_by="activity_date desc, creation desc")


def _commitments(business_id, founder_id, start, end):
    rows = frappe.get_all(COMMITMENT, filters={"business_id": business_id, "founder_id": founder_id,
        "status": ["in", ["Considering", "Accepted", "Active"]]},
        fields=["name", "commitment", "organization", "program", "category", "participation_requirement",
            "expected_minutes", "period", "due_date", "expected_outcome", "status", "notes"],
        order_by="due_date asc, modified desc")
    activities = frappe.get_all(ACTIVITY, filters={"business_id": business_id, "founder_id": founder_id,
        "record_type": "Actual", "commitment": ["in", [r.name for r in rows] or ["-"]],
        "activity_date": ["between", [str(start), str(end)]]},
        fields=["commitment", "minutes"])
    actual = {}
    for item in activities:
        actual[item.commitment] = actual.get(item.commitment, 0) + (item.minutes or 0)
    for row in rows:
        row["actual_minutes_recorded"] = actual.get(row.name, 0)
        days = (end - start).days + 1
        base = row.expected_minutes or 0
        if row.period == "One-time":
            comparable = base if row.due_date and start <= frappe.utils.getdate(row.due_date) <= end else None
            basis = "one-time due date within selected period" if comparable is not None else "one-time expectation is outside this period or has no due date"
        else:
            scale = {"Weekly": 7, "Monthly": 30, "Quarterly": 90}.get(row.period, days)
            comparable = round(base * days / scale)
            basis = "{} minutes per {} prorated across {} selected day(s)".format(base, (row.period or "period").lower(), days)
        row["expected_minutes_for_period"] = comparable
        row["comparison_basis"] = basis
        row["variance_minutes"] = row["actual_minutes_recorded"] - comparable if comparable is not None else None
    return rows


def _duplicate_work(rows):
    grouped = {}
    for row in rows:
        key = (row.work_item_key or "").strip().casefold()
        if not key or row.resource_area != "Administrative Effort":
            continue
        org = row.organization or "Founder-only / not linked"
        grouped.setdefault(key, []).append({"activity": row.name, "organization": org,
            "program": row.program, "date": row.activity_date, "minutes": row.minutes, "work_item": row.activity})
    return [{"work_item_key": key, "records": records,
        "organizations": sorted({x["organization"] for x in records}),
        "possible_overlap_minutes": sum(x["minutes"] or 0 for x in records)}
        for key, records in grouped.items() if len({x["organization"] for x in records}) > 1]


@frappe.whitelist()
def board(business_id, start=None, end=None):
    business = _business(business_id, allow_reader=True)
    founder = frappe.session.user
    start, end = _current_period(start, end)
    context, capacity = _capacity_context(business.name)
    activities = _actual_rows(business.name, founder, start, end)
    expected = frappe.get_all(ACTIVITY, filters={"business_id": business.name, "founder_id": founder,
        "record_type": "Expected", "activity_date": ["between", [str(start), str(end)]]},
        fields=["name", "resource_area", "category", "activity", "minutes", "organization", "program", "commitment", "activity_date"])
    period_days = (end - start).days + 1
    available_hours = (capacity or {}).get("hours_per_week")
    available_minutes = int(available_hours * 60 * period_days / 7) if available_hours is not None else None
    total_minutes = sum(r.minutes or 0 for r in activities)
    admin_minutes = sum(r.minutes or 0 for r in activities if r.resource_area == "Administrative Effort")
    planned_minutes = sum(r.minutes or 0 for r in expected)
    returned_minutes = sum(r.capacity_returned_minutes or 0 for r in activities)
    displaced_minutes = sum(r.displaced_development_minutes or 0 for r in activities)
    organization_names = {r.name: r.organization_name for r in frappe.get_all(ORG, fields=["name", "organization_name"])}
    program_names = {r.name: r.program_name for r in frappe.get_all(PROGRAM, fields=["name", "program_name"])}
    for row in activities + expected:
        row["organization_name"] = organization_names.get(row.organization, "")
        row["program_name"] = program_names.get(row.program, "")
    commitments = _commitments(business.name, founder, start, end)
    commitment_names = {r.name: r.commitment for r in commitments}
    opportunity_names = {r.name: r.title for r in frappe.get_all("Product Validation",
        filters={"business_id": business.name}, fields=["name", "title"])}
    breakdown_fields = {
        "activity": ("Activity", "activity"),
        "commitment": ("Commitment", "commitment"),
        "opportunity": ("Opportunity", "opportunity"),
        "organization": ("Organization", "organization_name"),
        "program": ("Program", "program_name"),
        "category": ("Administrative category", "category"),
    }
    breakdowns = {}
    for key, (label, fieldname) in breakdown_fields.items():
        groups = {}
        for row in activities:
            if key == "commitment":
                value = commitment_names.get(row.commitment, "Founder activity / no commitment")
            elif key == "opportunity":
                value = opportunity_names.get(row.opportunity, "No opportunity linked")
            else:
                value = row.get(fieldname) or "Not recorded"
            entry = groups.setdefault(value, {"item": value, "time_minutes": 0,
                "administrative_minutes": 0, "capacity_returned_minutes": 0,
                "displaced_development_minutes": 0, "activity_count": 0})
            entry["time_minutes"] += row.minutes or 0
            if row.resource_area == "Administrative Effort":
                entry["administrative_minutes"] += row.minutes or 0
            entry["capacity_returned_minutes"] += row.capacity_returned_minutes or 0
            entry["displaced_development_minutes"] += row.displaced_development_minutes or 0
            entry["activity_count"] += 1
        breakdowns[key] = {"label": label, "rows": sorted(groups.values(), key=lambda item: item["time_minutes"], reverse=True)}
    orgs, programs = _profile_options()
    summaries = frappe.get_all(SUMMARY, filters={"business_id": business.name, "founder_id": founder},
        fields=["name", "organization", "program", "summary_date", "snapshot_hash"], order_by="summary_date desc")
    return {"business_id": business.name, "founder_id": founder, "period_start": str(start), "period_end": str(end),
        "founder_context_complete": bool(context.get("complete")), "capacity": capacity,
        "indicators": {"period_days": period_days, "available_minutes": available_minutes, "time_minutes": total_minutes,
            "administrative_minutes": admin_minutes, "expected_minutes": planned_minutes,
            "capacity_returned_minutes": returned_minutes, "displaced_development_minutes": displaced_minutes,
            "time_remaining_minutes": max(0, available_minutes - total_minutes) if available_minutes is not None else None,
            "time_used_percent": min(100, round(100 * total_minutes / available_minutes)) if available_minutes else None,
            "administrative_percent_of_available": min(100, round(100 * admin_minutes / available_minutes)) if available_minutes else None},
        "activities": activities, "expected_activities": expected, "commitments": commitments,
        "possible_overlaps": _duplicate_work(activities), "breakdowns": breakdowns,
        "organizations": orgs, "programs": programs,
        "requests": requests(business.name), "summaries": summaries,
        "period_note": "Indicators use founder-recorded entries for the selected dates and the weekly available hours in The Founder Is a Person. Unrecorded work is not inferred."}


def _attach_private_file(doc, file_url, fieldname):
    if not file_url:
        return
    file_doc = frappe.get_doc("File", {"file_url": file_url})
    if file_doc.owner != frappe.session.user:
        frappe.throw("Attach a private file uploaded by your account", frappe.PermissionError)
    if file_doc.attached_to_name and (file_doc.attached_to_doctype != doc.doctype or file_doc.attached_to_name != doc.name):
        frappe.throw("This file is already attached to another record. Upload a private copy.", frappe.PermissionError)
    file_doc.is_private = 1
    file_doc.attached_to_doctype = doc.doctype
    file_doc.attached_to_name = doc.name
    file_doc.save(ignore_permissions=True)


@frappe.whitelist(methods=["POST"])
def add_activity(business_id, values):
    business = _business(business_id)
    values = _values(values)
    if values.get("resource_area") not in ("Time", "Administrative Effort") or values.get("record_type") not in ("Expected", "Actual"):
        frappe.throw("Choose Time or Administrative Effort and Expected or Actual")
    activity_date = frappe.utils.getdate(values.get("activity_date"))
    if values.get("record_type") == "Expected" and activity_date < frappe.utils.getdate(frappe.utils.today()):
        frappe.throw("Expected activities need a current or future date")
    if values.get("program"):
        program = frappe.get_doc(PROGRAM, values["program"])
        if values.get("organization") and values["organization"] != program.organization:
            frappe.throw("Choose a program belonging to the selected support organization")
        values["organization"] = program.organization
    if values.get("commitment"):
        commitment = _owner_record(COMMITMENT, values["commitment"], business.name)
        if values.get("organization") and values["organization"] != commitment.organization:
            frappe.throw("The selected organization does not match this commitment")
        if values.get("program") and values["program"] != commitment.program:
            frappe.throw("The selected program does not match this commitment")
        values["organization"] = commitment.organization
        values["program"] = commitment.program
    values["minutes"] = _integer(values.get("minutes"), "Minutes")
    doc = frappe.get_doc(dict(doctype=ACTIVITY, business_id=business.name, founder_id=frappe.session.user,
        activity_date=values.get("activity_date"), record_type=values["record_type"], resource_area=values["resource_area"],
        category=_text(values.get("category"), "category", True, 140), activity=_text(values.get("activity"), "activity", True),
        minutes=values["minutes"], organization=values.get("organization"), program=values.get("program"),
        commitment=values.get("commitment"), opportunity=values.get("opportunity"),
        work_item_key=_text(values.get("work_item_key"), "comparable work item", limit=140),
        evidence_doctype=values.get("evidence_doctype"), evidence_name=values.get("evidence_name"),
        evidence_file=values.get("evidence_file"), benefit_observed=_text(values.get("benefit_observed"), "benefit observed"),
        capacity_returned_minutes=_integer(values.get("capacity_returned_minutes"), "Capacity returned"),
        displaced_development_minutes=_integer(values.get("displaced_development_minutes"), "Displaced business development time"),
        source_notes=_text(values.get("source_notes"), "source notes")))
    doc.insert(ignore_permissions=True)
    _attach_private_file(doc, doc.evidence_file, "evidence_file")
    return doc.name


@frappe.whitelist(methods=["POST"])
def add_commitment(business_id, values):
    business = _business(business_id)
    values = _values(values)
    _organization_reference(values.get("organization"), values.get("program"))
    doc = frappe.get_doc(dict(doctype=COMMITMENT, business_id=business.name, founder_id=frappe.session.user,
        commitment=_text(values.get("commitment"), "commitment", True, 180), organization=values.get("organization"),
        program=values.get("program"), category=_text(values.get("category"), "administrative category", limit=140),
        participation_requirement=_text(values.get("participation_requirement"), "requirement or agreement"),
        expected_minutes=_integer(values.get("expected_minutes"), "Expected minutes"), period=values.get("period") or "Monthly",
        due_date=values.get("due_date"), expected_outcome=_text(values.get("expected_outcome"), "expected outcome"),
        status=values.get("status") or "Considering", evidence_doctype=values.get("evidence_doctype"),
        evidence_name=values.get("evidence_name"), notes=_text(values.get("notes"), "founder notes")))
    doc.insert(ignore_permissions=True)
    return doc.name


@frappe.whitelist(methods=["POST"])
def update_commitment(name, values):
    doc = _owner_record(COMMITMENT, name)
    _business(doc.business_id)
    values = _values(values)
    permitted = ("commitment", "organization", "program", "category", "participation_requirement", "expected_minutes", "period", "due_date", "expected_outcome", "status", "evidence_doctype", "evidence_name", "notes")
    for key in permitted:
        if key in values:
            setattr(doc, key, values[key])
    doc.save(ignore_permissions=True)
    return doc.name


def requests(business_id):
    rows = frappe.get_all(REQUEST, filters={"business_id": business_id, "founder_id": frappe.session.user},
        fields=["name", "organization", "program", "request_type", "subject", "details", "desired_outcome", "status", "next_follow_up", "modified"],
        order_by="modified desc")
    for row in rows:
        row["events"] = frappe.get_all(REQUEST_EVENT, filters={"request": row.name, "business_id": business_id,
            "founder_id": frappe.session.user}, fields=["event_type", "recorded_at", "details", "evidence_file"], order_by="recorded_at asc")
    return rows


@frappe.whitelist(methods=["POST"])
def add_request(business_id, values):
    business = _business(business_id)
    values = _values(values)
    _organization_reference(values.get("organization"), values.get("program"))
    doc = frappe.get_doc(dict(doctype=REQUEST, business_id=business.name, founder_id=frappe.session.user,
        organization=values.get("organization"), program=values.get("program"), request_type=values.get("request_type"),
        subject=_text(values.get("subject"), "request subject", True, 180),
        details=_text(values.get("details"), "request details", True),
        desired_outcome=_text(values.get("desired_outcome"), "desired outcome"), status="Draft",
        next_follow_up=values.get("next_follow_up"))).insert(ignore_permissions=True)
    _request_event(doc, "Request prepared", "Founder prepared this coordination request.")
    return doc.name


def _request_event(request, event_type, details, evidence_file=None):
    row = frappe.get_doc(dict(doctype=REQUEST_EVENT, request=request.name, business_id=request.business_id,
        founder_id=request.founder_id, event_type=event_type, recorded_at=frappe.utils.now_datetime(),
        details=details, evidence_file=evidence_file)).insert(ignore_permissions=True)
    _attach_private_file(row, row.evidence_file, "evidence_file")
    return row


@frappe.whitelist(methods=["POST"])
def record_request_event(name, event_type, details, next_follow_up=None, evidence_file=None):
    request = _owner_record(REQUEST, name)
    _business(request.business_id)
    allowed = ("Founder shared", "Response received", "Follow-up", "Resolution recorded", "Request withdrawn")
    if event_type not in allowed:
        frappe.throw("Choose a coordination request event")
    details = _text(details, "event details", True)
    _request_event(request, event_type, details, evidence_file)
    states = {"Founder shared": "Shared by Founder", "Response received": "Response Received",
        "Resolution recorded": "Resolved", "Request withdrawn": "Withdrawn"}
    request.status = states.get(event_type, request.status)
    request.next_follow_up = next_follow_up or request.next_follow_up
    request.flags.coordination_event = True
    request.save(ignore_permissions=True)
    return {"status": request.status}


def _artifact(business, doctype, name):
    allowed = {"Business Plan", "Forecast Revision", "Product Validation", "Validation Evidence", "Business Pitch Deck"}
    if doctype not in allowed or not isinstance(name, str):
        frappe.throw("Choose a supported planning artifact")
    doc = frappe.get_doc(doctype, name)
    if doctype == "Business Plan":
        if doc.name != business.plan_id:
            frappe.throw("This plan belongs to another business", frappe.PermissionError)
        keys = ("business_name", "executive_summary", "products_and_services", "target_market_and_competition", "sales_and_marketing", "operations_and_team", "financial_projections", "funding_needs", "milestones_and_risks")
        data = {key: doc.get(key) for key in keys if doc.get(key)}
    elif doctype == "Forecast Revision":
        doc = planning.get(planning.REV, business, name)
        payload = planning.data(doc)
        data = {"label": doc.record_key, "stage": doc.stage, "model": payload.get("model"),
            "result": payload.get("result"), "reason": payload.get("reason"), "created_at": str(doc.creation), "created_by": doc.author_id}
    elif doctype in ("Product Validation", "Validation Evidence"):
        if doc.business_id != business.name:
            frappe.throw("This validation record belongs to another business", frappe.PermissionError)
        if doctype == "Product Validation":
            data = {key: doc.get(key) for key in ("title", "opportunity", "target_group", "lifecycle_stage", "opportunity_state", "status_title", "current_work", "evidence_summary", "uncertainty", "next_action", "operational_blockers") if doc.get(key)}
        else:
            data = {key: doc.get(key) for key in ("question", "source_type", "source_name", "participant_role", "participant_relationship", "direction", "evidence_level", "evidence_date", "summary", "quote", "source_url", "sensitive") if doc.get(key)}
    else:
        if doc.business_plan != business.plan_id or doc.owner != frappe.session.user:
            frappe.throw("This pitch deck is not owned by this founder and Planning Business", frappe.PermissionError)
        data = {"pitch_title": doc.pitch_title, "audience": doc.audience, "objective": doc.objective,
            "slides": [{"title": row.title, "body": row.body, "speaker_notes": row.notes} for row in doc.slides]}
    return {"doctype": doctype, "name": name, "modified": str(doc.modified), "content": data}


def _validate_evidence_reference(business_id, doctype, name):
    if not doctype and not name:
        return
    if not doctype or not name:
        frappe.throw("Choose both the evidence type and evidence record")
    business = _business(business_id, allow_reader=True)
    allowed = {"Business Plan", "Forecast Revision", "Product Validation", "Validation Evidence", "Business Pitch Deck"}
    if doctype not in allowed:
        frappe.throw("Choose a supported business-planning evidence record")
    if doctype == "Business Plan":
        if name != business.plan_id:
            frappe.throw("This plan belongs to another Planning Business", frappe.PermissionError)
    elif doctype == "Forecast Revision":
        planning.get(planning.REV, business, name)
    else:
        doc = frappe.get_doc(doctype, name)
        if doctype in ("Product Validation", "Validation Evidence") and doc.business_id != business.name:
            frappe.throw("This evidence belongs to another Planning Business", frappe.PermissionError)
        if doctype == "Business Pitch Deck" and (doc.business_plan != business.plan_id or doc.owner != frappe.session.user):
            frappe.throw("This pitch deck is not owned by this founder and Planning Business", frappe.PermissionError)
    return True


@frappe.whitelist(methods=["POST"])
def create_summary(business_id, values):
    business = _business(business_id)
    values = _values(values)
    if not _checked(values.get("consent_confirmed")):
        frappe.throw("Confirm that you want to create a shareable copy with the selected information")
    organization = values.get("organization")
    program = values.get("program")
    organization_profile, program_profile = _recipient(organization, program)
    selected = values.get("selected_artifacts") or []
    if isinstance(selected, str):
        selected = frappe.parse_json(selected)
    if not isinstance(selected, list) or len(selected) > 50:
        frappe.throw("Choose up to 50 supporting artifacts")
    artifacts = []
    seen = set()
    for item in selected:
        if not isinstance(item, dict) or set(item) != {"doctype", "name"}:
            frappe.throw("Each selected artifact needs a record type and name")
        key = (item["doctype"], item["name"])
        if key in seen:
            frappe.throw("Select each artifact once")
        seen.add(key)
        artifacts.append(_artifact(business, *key))
    period_start, period_end = _current_period(values.get("period_start"), values.get("period_end"))
    data = board(business.name, str(period_start), str(period_end))
    commitments = data["commitments"] if _checked(values.get("include_commitments")) else []
    commitments = [row for row in commitments if row.organization == organization
        and (not program or row.program == program)]
    snapshot = {"summary_version": 1, "business": business.name, "recipient": {
            "organization": {"name": organization, "profile": {key: organization_profile.get(key) for key in ("organization_name", "organization_type", "description", "governing_organizations", "funding_organizations", "coordination_contact", "coordination_email", "coordination_phone", "resolution_path", "official_sources")}},
            "program": {"name": program, "profile": {key: program_profile.get(key) for key in ("program_name", "description", "participation_requirements", "expected_commitments", "available_services", "coordination_contact", "coordination_email", "official_sources")}} if program_profile else None},
        "period": {"start": str(period_start), "end": str(period_end)},
        "capacity": data["indicators"] if _checked(values.get("include_capacity")) else None,
        "commitments": commitments,
        "business_progress": _text(values.get("business_progress"), "business progress") if _checked(values.get("include_business_progress")) else "",
        "requested_assistance": _text(values.get("requested_assistance"), "requested assistance"),
        "outstanding_dependencies": _text(values.get("outstanding_dependencies"), "outstanding dependencies"),
        "consolidation_opportunities": _text(values.get("consolidation_opportunities"), "work to consolidate or reuse"),
        "proposed_commitment_adjustments": _text(values.get("proposed_commitment_adjustments"), "proposed commitment adjustments"),
        "selected_artifacts": artifacts,
        "founder_control": "This copy was created by the founder for their review and sharing. Business Plans did not send it to the organization.",
        "created_at": str(frappe.utils.now_datetime()), "created_by": frappe.session.user}
    packed = _json(snapshot)
    record = frappe.get_doc(dict(doctype=SUMMARY, business_id=business.name, founder_id=frappe.session.user,
        organization=organization, program=program, summary_date=frappe.utils.now_datetime(), consent_confirmed=1,
        consent_text="Founder explicitly approved creation of this shareable copy with the selected information.",
        snapshot_hash=hashlib.sha256(packed.encode()).hexdigest(), snapshot=packed)).insert(ignore_permissions=True)
    return {"name": record.name, "snapshot": snapshot, "hash": record.snapshot_hash}


@frappe.whitelist()
def export_summary(name, detailed=0):
    doc = _owner_record(SUMMARY, name)
    snapshot = frappe.parse_json(doc.snapshot or "{}")
    if not doc.consent_confirmed or not snapshot:
        frappe.throw("This summary has no confirmed share consent", frappe.PermissionError)
    if _checked(detailed):
        snapshot["supporting_records"] = snapshot.get("selected_artifacts", [])
    return {"filename": "EverDeed-Coordination-Summary-{}.json".format(doc.name), "content": _json(snapshot),
        "hash": doc.snapshot_hash, "recipient": doc.organization}


def has_permission(doc, user=None, permission_type=None, **kwargs):
    user = user or frappe.session.user
    if doc.doctype in (ORG, PROGRAM):
        return user != "Guest" and (permission_type not in ("write", "create", "delete") or "System Manager" in frappe.get_roles(user))
    if not doc or getattr(doc, "founder_id", None) != user:
        return False
    try:
        role = planning.role(frappe.get_doc("Planning Business", doc.business_id))
    except Exception:
        return False
    if not role:
        return False
    if permission_type in ("create", "write"):
        return role in EDIT_ROLES
    if permission_type == "delete":
        return False
    return True


def permission_query(user=None):
    user = frappe.db.escape(user or frappe.session.user)
    return "`founder_id`={}".format(user)


class CapacityRecord(Document):
    def before_save(self):
        old = self.get_doc_before_save()
        if old and self.doctype in (ACTIVITY, REQUEST_EVENT, SUMMARY):
            frappe.throw("Capacity evidence, request history and coordination summaries are preserved as recorded")
        if old and self.doctype == REQUEST and not self.flags.get("coordination_event"):
            frappe.throw("Record request changes as a Coordination Request event so the history stays complete")
        if old and self.doctype in (ACTIVITY, COMMITMENT, REQUEST, REQUEST_EVENT, SUMMARY) and any(
                self.get(key) != old.get(key) for key in ("founder_id", "business_id")):
            frappe.throw("Founder records cannot be moved between accounts or businesses")

    def validate(self):
        if self.doctype in (ACTIVITY, COMMITMENT, REQUEST, REQUEST_EVENT, SUMMARY):
            _business(self.business_id, allow_reader=self.doctype in (ACTIVITY, REQUEST_EVENT, SUMMARY))
            if self.founder_id != frappe.session.user:
                frappe.throw("Create private coordination records under your own founder account", frappe.PermissionError)
        if self.doctype == ACTIVITY:
            if self.record_type not in ("Expected", "Actual") or self.resource_area not in ("Time", "Administrative Effort"):
                frappe.throw("Choose a supported capacity record type and area")
            self.minutes = _integer(self.minutes, "Minutes")
            self.capacity_returned_minutes = _integer(self.capacity_returned_minutes, "Capacity returned")
            self.displaced_development_minutes = _integer(self.displaced_development_minutes, "Displaced business development time")
            if self.commitment:
                commitment = _owner_record(COMMITMENT, self.commitment, self.business_id)
                if commitment.founder_id != self.founder_id:
                    frappe.throw("The commitment belongs to another founder", frappe.PermissionError)
            if self.program:
                program = frappe.get_doc(PROGRAM, self.program)
                if self.organization and program.organization != self.organization:
                    frappe.throw("Choose a program belonging to the selected support organization")
                self.organization = program.organization
            if self.opportunity:
                if frappe.get_doc("Product Validation", self.opportunity).business_id != self.business_id:
                    frappe.throw("The opportunity belongs to another Planning Business", frappe.PermissionError)
            if self.evidence_doctype and self.evidence_name:
                _validate_evidence_reference(self.business_id, self.evidence_doctype, self.evidence_name)
            elif self.evidence_doctype or self.evidence_name:
                frappe.throw("Choose both the evidence type and evidence record")
        elif self.doctype == COMMITMENT:
            self.expected_minutes = _integer(self.expected_minutes, "Expected minutes")
            if self.status not in ("Considering", "Accepted", "Active", "Completed", "Withdrawn"):
                frappe.throw("Choose a valid commitment status")
            _organization_reference(self.organization, self.program)
            if self.program:
                program = frappe.get_doc(PROGRAM, self.program)
                if program.organization != self.organization:
                    frappe.throw("Choose a program belonging to the selected support organization")
            if self.evidence_doctype and self.evidence_name:
                _validate_evidence_reference(self.business_id, self.evidence_doctype, self.evidence_name)
            elif self.evidence_doctype or self.evidence_name:
                frappe.throw("Choose both the supporting evidence type and record")
        elif self.doctype == REQUEST:
            if self.status not in ("Draft", "Ready to Share", "Shared by Founder", "Response Received", "Resolved", "Withdrawn"):
                frappe.throw("Choose a valid coordination request status")
            _organization_reference(self.organization, self.program)
        elif self.doctype == REQUEST_EVENT:
            request = _owner_record(REQUEST, self.request, self.business_id)
            if request.founder_id != self.founder_id or self.recorded_at is None:
                frappe.throw("Request history must preserve its founder and recording time")
        elif self.doctype == SUMMARY:
            if not self.consent_confirmed or not self.snapshot or not self.snapshot_hash:
                frappe.throw("A founder-approved frozen coordination summary is required")
        elif self.doctype == ORG:
            self.official_sources = "\n".join(_source_lines(self.official_sources, self.formal_cooperation and self.profile_status == "Ready"))
            if self.formal_cooperation and self.profile_status == "Ready":
                for fieldname in ("coordination_contact", "coordination_email", "resolution_path"):
                    if not (self.get(fieldname) or "").strip():
                        frappe.throw("Formal cooperating organization onboarding needs {}".format(self.meta.get_label(fieldname).lower()))
        elif self.doctype == PROGRAM and self.profile_status == "Ready":
            self.official_sources = "\n".join(_source_lines(self.official_sources, True))
            org = frappe.get_doc(ORG, self.organization)
            if org.formal_cooperation and not org.profile_status == "Ready":
                frappe.throw("Complete the cooperating organization profile before marking its program ready")
            if not (self.coordination_contact or org.coordination_contact) or not (self.coordination_email or org.coordination_email):
                frappe.throw("A ready program needs a coordination contact and email")
            for fieldname in ("participation_requirements", "expected_commitments", "available_services", "official_sources"):
                if not (self.get(fieldname) or "").strip():
                    frappe.throw("A ready program profile needs {}".format(self.meta.get_label(fieldname).lower()))

    def on_trash(self):
        if self.doctype in (ACTIVITY, REQUEST_EVENT, SUMMARY):
            frappe.throw("This historical founder record cannot be deleted")

