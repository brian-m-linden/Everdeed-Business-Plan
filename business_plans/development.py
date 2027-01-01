"""Connected business development workflows: establishment, offerings, capital,
risks and frozen business plan outputs.

The module deliberately stores user-authored structured payloads in one
business-scoped ledger DocType.  It reuses the planning ledger for forecast
revisions and Planning Action for operational handoffs.
"""

import hashlib
import io
import json
import re
from copy import deepcopy
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

import frappe
from frappe.model.document import Document

from . import planning
from business_plans_finance.capital import loan_schedule, dilution_rounds, money

RECORD = "Business Development Record"
TYPES = ("Establishment", "Offering", "Capital Plan", "Business Risk", "Plan Profile", "Plan Version")
EDITORS = ("Owner", "Planner", "Approver", "Reviewer")
STATUS = {
    "Establishment": ("Researching", "In progress", "Ready", "Needs review"),
    "Offering": ("Prospective", "Active", "Discontinued"),
    "Capital Plan": ("Draft", "Reviewed", "Active"),
    "Business Risk": ("Open", "Monitoring", "Activated", "Resolved"),
    "Plan Profile": ("Draft", "Ready"),
    "Plan Version": ("Frozen",),
}
ESTABLISHMENT_MANAGED_FIELDS = frozenset({
    "source_text", "source_hash", "retrieved_at", "source_quote", "source_confirmed",
    "reviewed_by", "reviewed_at", "source_record", "erpnext_task", "erpnext_task_created_at",
})
CANADA_JURISDICTIONS = [
    "Alberta", "British Columbia", "Manitoba", "New Brunswick", "Newfoundland and Labrador",
    "Northwest Territories", "Nova Scotia", "Nunavut", "Ontario", "Prince Edward Island",
    "Quebec", "Saskatchewan", "Yukon",
]
PROVINCE_DOMAINS = {
    "Alberta": ["alberta.ca"], "British Columbia": ["gov.bc.ca", "bcregistry.gov.bc.ca"],
    "Manitoba": ["gov.mb.ca"], "New Brunswick": ["gnb.ca"],
    "Newfoundland and Labrador": ["gov.nl.ca"], "Northwest Territories": ["gov.nt.ca"],
    "Nova Scotia": ["novascotia.ca"], "Nunavut": ["nunavutlegalregistries.ca", "gov.nu.ca"], "Ontario": ["ontario.ca"],
    "Prince Edward Island": ["princeedwardisland.ca"], "Quebec": ["quebec.ca", "registreentreprises.gouv.qc.ca"],
    "Saskatchewan": ["saskatchewan.ca", "isc.ca"], "Yukon": ["yukon.ca"],
}
FEDERAL_DOMAINS = ["canada.ca", "ised-isde.canada.ca", "cra-arc.gc.ca"]
ESTABLISHMENT_AREAS = [
    "Structure and ownership", "Business registration and incorporation", "Tax registration",
    "Business banking", "Licences, permits and certifications", "Insurance", "Professional services",
    "Premises, utilities and equipment", "Supplier arrangements", "Employment obligations",
    "Intellectual property", "Initial operational setup",
]
SECTIONS = [
    "Executive summary", "Company description", "Business structure and ownership", "Products and services",
    "Market research", "Commercial validation", "Competitive alternatives", "Sales and marketing strategy",
    "Operations and delivery", "Management and personnel", "Financial forecasts and statements",
    "Sources and uses of funds", "Business establishment", "Funding application requirements", "Milestones and contingencies", "Supporting evidence and appendices",
]


class DevelopmentRecord(Document):
    def validate(self):
        if self.record_type not in TYPES:
            frappe.throw("Choose a valid business development record type")
        if self.record_type == "Plan Version" and self.get_doc_before_save():
            frappe.throw("Frozen business plan versions are immutable")
        b = planning.access(self.business_id, EDITORS if self.record_type != "Plan Version" else ("Owner", "Planner", "Approver", "Reviewer", "Reader"))
        if self.get_doc_before_save() and self.business_id != self.get_doc_before_save().business_id:
            frappe.throw("Business development records cannot be moved between businesses", frappe.PermissionError)
        if self.record_type == "Plan Version" and not self.flags.get("freeze_plan"):
            frappe.throw("Create frozen plan versions through the reviewed compiler")
        if self.record_type == "Establishment" and not self.flags.get("establishment_workflow"):
            proposed = decode(self.payload).get("requirements", [])
            before = self.get_doc_before_save()
            previous = {r.get("id"): r for r in decode(before.payload).get("requirements", [])} if before else {}
            for requirement in proposed:
                old = previous.get(requirement.get("id"), {})
                for fieldname in ESTABLISHMENT_MANAGED_FIELDS:
                    if requirement.get(fieldname) != old.get(fieldname):
                        frappe.throw("Official-source captures, verification details and ERPNext task links can only be changed through their reviewed workflows", frappe.PermissionError)
        if self.record_type == "Offering":
            data = decode(self.payload)
            if data.get("validation"):
                from .validation import get_validation
                opportunity = get_validation(data["validation"], EDITORS)
                if opportunity.business_id != b.name:
                    frappe.throw("Offering validation must belong to this business", frappe.PermissionError)
        self.owner = self.owner or frappe.session.user

    def on_trash(self):
        if self.record_type == "Plan Version":
            frappe.throw("Frozen business plan versions are retained as history")


def decode(value):
    try:
        obj = json.loads(value or "{}")
        if not isinstance(obj, dict):
            raise ValueError()
        return obj
    except (TypeError, ValueError):
        frappe.throw("The saved business development record is invalid")


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str, allow_nan=False)


def has_permission(doc, user=None, ptype=None, **kwargs):
    try:
        b = frappe.get_doc(planning.BUS, doc.business_id)
        role = planning.role(b, user or frappe.session.user)
        if not role:
            return False
        if doc.record_type == "Plan Version" and ptype in ("write", "delete", "create"):
            return False
        if ptype == "delete":
            return role == "Owner" and doc.record_type != "Plan Version"
        if ptype in ("write", "create"):
            return role in EDITORS and doc.record_type != "Plan Version"
        return role in EDITORS
    except Exception:
        return False


def permission_query(user=None):
    user = user or frappe.session.user
    ids = frappe.get_all("Planning Member", filters={"account": user}, pluck="parent")
    if user == "Administrator":
        return ""
    names = [frappe.db.escape(x) for x in ids]
    names = ",".join(names) or "'__none__'"
    return f"(`tab{RECORD}`.`business_id` IN ({names}) OR `tab{RECORD}`.`business_id` IN (SELECT `name` FROM `tabPlanning Business` WHERE `principal`={frappe.db.escape(user)}))"


def business_list():
    return planning.catalog()["businesses"]


@frappe.whitelist()
def board(business_id):
    b = planning.access(business_id)
    result = {"business": {"name": b.name, "plan_id": b.plan_id, "profile": decode(b.profile)}, "role": planning.role(b), "erpnext_available": "erpnext" in frappe.get_installed_apps() and bool(frappe.db.exists("DocType", "Item")), "active_revision": b.active_revision, "revisions": [{"name": r.name, "record_key": r.record_key, "stage": r.stage} for r in planning.find(planning.REV, b, stage="Published")], "actuals": [{"name": r.name, "period": r.record_key, "payload": decode(r.payload)} for r in planning.find(planning.ACT, b)], "records": {}}
    reader = result["role"] == "Reader"
    for kind in TYPES:
        if reader:
            result["records"][kind] = []
            continue
        result["records"][kind] = [dict(name=r.name, title=r.title, status=r.status, payload=decode(r.payload), modified=r.modified) for r in frappe.get_all(RECORD, filters={"business_id": b.name, "record_type": kind}, fields=["name", "title", "status", "payload", "modified"], order_by="modified desc")]
    for plan in result["records"]["Capital Plan"]:
        items = plan["payload"].get("items", [])
        totals = {}
        for item in items:
            currency = item.get("currency") or "CAD"; group = totals.setdefault(currency, {"uses": Decimal(0), "received": Decimal(0)})
            if item.get("direction") == "Use": group["uses"] += Decimal(str(item.get("amount") or 0))
            elif item.get("direction", "Source") == "Source" and item.get("status") == "Funds received": group["received"] += Decimal(str(item.get("amount") or 0))
        plan["funding_summary"] = {currency: {"uses": str(money(values["uses"], currency)), "received": str(money(values["received"], currency)), "unfunded_uses_after_received": str(money(max(Decimal(0), values["uses"] - values["received"]), currency))} for currency, values in totals.items()}
    if reader:
        result["actuals"] = []
    from .validation import VALIDATION, EVIDENCE
    result["validation_opportunities"] = frappe.get_all(VALIDATION, filters={"business_id": b.name}, fields=["name", "title", "lifecycle_stage"])
    result["evidence"] = [] if reader else frappe.get_all(EVIDENCE, filters={"business_id": b.name}, fields=["name", "question", "source_type", "evidence_date", "source_name", "direction", "evidence_level", "summary", "file", "sensitive"], order_by="evidence_date desc")
    result["pitch_decks"] = [] if reader else frappe.get_all("Business Pitch Deck", filters={"business_plan": b.plan_id, "owner": frappe.session.user}, fields=["name", "pitch_title", "audience", "reviewed", "modified"], order_by="modified desc")
    from . import funding
    result["funding_applications"] = funding.board(b.name).get("applications", [])
    return result


@frappe.whitelist(methods=["POST"])
def save_record(business_id, record_type, title, payload, name=None, status=None):
    b = planning.access(business_id, EDITORS, True)
    if record_type not in TYPES or record_type == "Plan Version":
        frappe.throw("This record is created only through its dedicated reviewed workflow")
    obj = frappe.parse_json(payload)
    if not isinstance(obj, dict):
        frappe.throw("Record details must be an object")
    if status and status not in STATUS[record_type]:
        frappe.throw("Choose a valid status")
    if record_type == "Business Risk":
        for fieldname, doctype in (("opportunity", "Product Validation"), ("milestone", "Business Milestone"), ("scenario", "Forecast Scenario")):
            if obj.get(fieldname):
                linked = planning.get(doctype, b, obj[fieldname])
                if fieldname == "opportunity" and linked.business_id != b.name:
                    frappe.throw("Risk opportunity must belong to this business", frappe.PermissionError)
        if obj.get("project"):
            if "erpnext" not in frappe.get_installed_apps() or not frappe.db.exists("Project", obj["project"]):
                frappe.throw("Select an existing ERPNext Project")
            if not frappe.db.exists("Planning Project Link", {"business_id": b.name, "erpnext_project": obj["project"]}):
                frappe.throw("Select a Project already linked to this Planning Business", frappe.PermissionError)
            frappe.get_doc("Project", obj["project"]).check_permission("read")
    if record_type == "Establishment":
        region = obj.get("region") or ""
        obj["jurisdiction_domains"] = list(dict.fromkeys(FEDERAL_DOMAINS + PROVINCE_DOMAINS.get(region, [])))
        previous = frappe.get_doc(RECORD, name) if name else None
        old_requirements = {r.get("id"): r for r in decode(previous.payload).get("requirements", [])} if previous else {}
        managed = {"source_text", "source_hash", "retrieved_at", "source_quote", "source_confirmed", "reviewed_by", "reviewed_at", "source_record", "erpnext_task", "erpnext_task_created_at"}
        for requirement in obj.get("requirements", []):
            old = old_requirements.get(requirement.get("id"), {})
            for fieldname in managed:
                if fieldname in old:
                    requirement[fieldname] = old[fieldname]
                else:
                    requirement.pop(fieldname, None)
    if name:
        doc = frappe.get_doc(RECORD, name)
        if doc.business_id != b.name or doc.record_type != record_type:
            frappe.throw("Business development record belongs to another business", frappe.PermissionError)
        doc.title, doc.payload = title, canonical(obj)
        if status: doc.status = status
        doc.save()
    else:
        doc = frappe.get_doc(dict(doctype=RECORD, business_id=b.name, record_type=record_type, title=title, status=status or STATUS[record_type][0], payload=canonical(obj))).insert()
    return doc.name


@frappe.whitelist(methods=["POST"])
def activate_contingency(business_id, risk_name):
    b = planning.access(business_id, EDITORS, True); doc = planning.get(RECORD, b, risk_name)
    if doc.record_type != "Business Risk": frappe.throw("Select a business risk")
    obj = decode(doc.payload)
    if not obj.get("contingency") or not obj.get("trigger"):
        frappe.throw("Record an observable trigger and contingency action before activating it")
    existing = frappe.get_all("Planning Action", filters={"business_id": b.name, "reference_id": doc.name, "record_key": "risk-contingency"}, pluck="name")
    if not existing:
        planning.record("Planning Action", b, "risk-contingency", {"title": "Contingency: " + doc.title, "due": obj.get("review_date"), "owner": obj.get("responsible") or b.principal, "risk": doc.name, "trigger": obj["trigger"], "contingency": obj["contingency"]}, "Open", doc.name)
    doc.status = "Activated"; doc.save()
    return existing[0] if existing else frappe.get_all("Planning Action", filters={"business_id": b.name, "reference_id": doc.name, "record_key": "risk-contingency"}, pluck="name")[0]


@frappe.whitelist(methods=["POST"])
def start_establishment(business_id, country="Canada", region=None, municipality=None, existing=0):
    b = planning.access(business_id, EDITORS, True)
    if country == "Canada" and region and region not in CANADA_JURISDICTIONS:
        frappe.throw("Choose a Canadian province or territory")
    if frappe.db.exists(RECORD, {"business_id": b.name, "record_type": "Establishment"}):
        return frappe.db.get_value(RECORD, {"business_id": b.name, "record_type": "Establishment"}, "name")
    canada_sources = {
        "Structure and ownership": "https://www.canada.ca/en/services/business/start/planning.html",
        "Business registration and incorporation": "https://www.canada.ca/en/services/business/start/register-with-gov.html",
        "Tax registration": "https://www.canada.ca/en/services/taxes/business-registration.html",
        "Licences, permits and certifications": "https://www.canada.ca/en/services/business/permits.html",
        "Employment obligations": "https://www.canada.ca/en/services/business/hire.html",
        "Intellectual property": "https://ised-isde.canada.ca/site/canadian-intellectual-property-office/en",
    }
    requirements = []
    for item in ESTABLISHMENT_AREAS:
        requirements.append({"id": frappe.generate_hash(length=12), "area": item, "classification": "Unknown", "status": "Research needed", "description": "Confirm whether this applies to this business and its current plans.", "source_url": canada_sources.get(item, "https://www.canada.ca/en/services/business/start.html") if country == "Canada" else "", "retrieved_at": None, "source_quote": "", "explanation": "", "deadline": None, "estimated_cost": None, "currency": decode(b.profile).get("currency", "CAD"), "dependencies": [], "responsible": "", "satisfied_evidence": ""})
    data = {"country": country, "region": region or "", "municipality": municipality or "", "existing_business": bool(int(existing)), "requirements": requirements, "jurisdiction_domains": FEDERAL_DOMAINS + PROVINCE_DOMAINS.get(region, []), "source_note": "Starting points only. Confirm applicability with the relevant official authority; this is not legal or tax advice."}
    return save_record(b.name, "Establishment", "Business establishment and launch preparation", data, status="Researching")


@frappe.whitelist(methods=["POST"])
def research_establishment_source(business_id, record_name, requirement_id, url):
    b = planning.access(business_id, EDITORS)
    doc = planning.get(RECORD, b, record_name)
    if doc.record_type != "Establishment": frappe.throw("Select an establishment record")
    obj = decode(doc.payload)
    requirement = next((r for r in obj.get("requirements", []) if r.get("id") == requirement_id), None)
    if not requirement: frappe.throw("Requirement not found")
    allowed = list(dict.fromkeys(obj.get("jurisdiction_domains", []) + FEDERAL_DOMAINS))
    from .funding import fetch_source
    body, digest = fetch_source(url, allowed)
    requirement.update(source_url=url, source_text=body, source_hash=digest, retrieved_at=frappe.utils.now_datetime().isoformat(), source_quote="", source_confirmed=False)
    doc.payload = canonical(obj); doc.flags.establishment_workflow = True; doc.save()
    return {"hash": digest, "retrieved_at": requirement["retrieved_at"], "text": body[:6000], "message": "Source retrieved. Confirm a relevant exact passage before using it as a verified requirement."}


@frappe.whitelist(methods=["POST"])
def confirm_establishment_requirement(business_id, record_name, requirement_id, classification, status, explanation, quote="", deadline=None, estimated_cost=None, responsible=""):
    b = planning.access(business_id, EDITORS, True); doc = planning.get(RECORD, b, record_name)
    if doc.record_type != "Establishment": frappe.throw("Select an establishment record")
    obj = decode(doc.payload); req = next((x for x in obj.get("requirements", []) if x.get("id") == requirement_id), None)
    if not req: frappe.throw("Requirement not found")
    if classification not in ("Mandatory", "Conditional", "Recommended", "Unknown"): frappe.throw("Invalid requirement classification")
    if status not in ("Research needed", "To do", "In progress", "Satisfied", "Not applicable"): frappe.throw("Invalid requirement status")
    if status == "Not applicable" and not (explanation or "").strip(): frappe.throw("Explain why this requirement does not apply")
    if classification != "Unknown" and (not req.get("source_hash") or not quote or quote not in req.get("source_text", "")):
        frappe.throw("Confirm an exact passage from a retrieved source before classifying a requirement")
    if status == "Satisfied" and not ((req.get("satisfied_evidence") or "").strip() or (explanation or "").strip()):
        frappe.throw("Record the evidence or explanation for a completed requirement")
    req.update(classification=classification, status=status, explanation=explanation, source_quote=quote, source_confirmed=bool(quote and quote in req.get("source_text", "")), deadline=deadline or None, estimated_cost=str(estimated_cost) if estimated_cost not in (None, "") else None, responsible=responsible, reviewed_by=frappe.session.user, reviewed_at=frappe.utils.now_datetime().isoformat())
    doc.payload = canonical(obj); doc.flags.establishment_workflow = True; doc.save(); return doc.name


@frappe.whitelist(methods=["POST"])
def requirement_to_action(business_id, record_name, requirement_id, due=None, task_title=None):
    b = planning.access(business_id, EDITORS, True); doc = planning.get(RECORD, b, record_name); obj = decode(doc.payload)
    req = next((r for r in obj.get("requirements", []) if r.get("id") == requirement_id), None)
    if not req: frappe.throw("Requirement not found")
    title = task_title or req["area"]
    existing = frappe.get_all("Planning Action", filters={"business_id": b.name, "reference_id": record_name, "record_key": requirement_id}, pluck="name")
    if existing: return existing[0]
    return planning.record("Planning Action", b, requirement_id, {"title": title, "due": due or req.get("deadline"), "owner": req.get("responsible") or b.principal, "source": "Establishment", "requirement": req}, "Open", record_name).name


@frappe.whitelist(methods=["POST"])
def requirement_to_erpnext_task(business_id, record_name, requirement_id, due=None):
    b = planning.access(business_id, ("Owner", "Planner"), True)
    if "erpnext" not in frappe.get_installed_apps() or not frappe.db.exists("DocType", "Task"):
        frappe.throw("ERPNext Tasks are unavailable. Create a Planning Action instead.")
    if not frappe.has_permission("Task", "create"):
        frappe.throw("You do not have ERPNext Task creation permission", frappe.PermissionError)
    doc = planning.get(RECORD, b, record_name)
    if doc.record_type != "Establishment": frappe.throw("Select an establishment record")
    obj = decode(doc.payload); req = next((r for r in obj.get("requirements", []) if r.get("id") == requirement_id), None)
    if not req: frappe.throw("Requirement not found")
    if req.get("erpnext_task") and frappe.db.exists("Task", req["erpnext_task"]): return req["erpnext_task"]
    task = frappe.get_doc(dict(doctype="Task", subject=req["area"], description=(req.get("description") or "") + ("\n\nPlanning business: " + b.name), status="Open", exp_end_date=due or req.get("deadline") or None)).insert()
    req["erpnext_task"] = task.name; req["erpnext_task_created_at"] = frappe.utils.now_datetime().isoformat()
    doc.payload = canonical(obj); doc.flags.establishment_workflow = True; doc.save()
    return task.name



@frappe.whitelist(methods=["POST"])
def calculate_financing(business_id, principal, annual_rate, periods, payments_per_year=12, defer_periods=0, founder_ownership=100, equity_rounds="[]", currency=None):
    business = planning.access(business_id, EDITORS)
    currency = currency or json.loads(business.profile or "{}").get("currency", "CAD")
    schedule = loan_schedule(principal, annual_rate, periods, payments_per_year, defer_periods, currency)
    rounds = frappe.parse_json(equity_rounds)
    return {"loan_schedule": schedule, "equity_dilution": dilution_rounds(founder_ownership, rounds), "total_interest": str(money(sum((Decimal(r["interest"]) for r in schedule), Decimal(0)), currency))}


@frappe.whitelist(methods=["POST"])
def apply_offering_to_forecast(business_id, offering_name, monthly_units, start_period=None, include_direct_cost=1):
    b = planning.access(business_id, ("Owner", "Planner"), True)
    if not b.active_revision: frappe.throw("Configure a working forecast first")
    doc = planning.get(RECORD, b, offering_name)
    if doc.record_type != "Offering": frappe.throw("Select an offering")
    offering = decode(doc.payload); units = Decimal(str(monthly_units or 0))
    currency = planning.current(b)["model"].get("currency", "CAD")
    if (offering.get("currency") or currency) != currency:
        frappe.throw("Offering currency must match the forecast currency. Review the offering or forecast before applying it.")
    price, direct = Decimal(str(offering.get("price") or 0)), Decimal(str(offering.get("direct_cost") or 0))
    if units <= 0 or price < 0 or direct < 0: frappe.throw("Enter positive monthly units and non-negative price and cost")
    model = deepcopy(planning.current(b)["model"])
    model.setdefault("lines", [])
    start = start_period or model.get("start")
    if not re.fullmatch(r"\d{4}-\d{2}", str(start)): frappe.throw("Choose a forecast start month")
    model["lines"] = [line for line in model["lines"] if line.get("offering_id") != offering_name]
    model["lines"].append({"label": offering["name"] + " sales", "kind": "revenue", "amount": str(price), "quantity": str(units), "basis": offering.get("unit") or "units", "frequency": "monthly", "start": start + "-01", "offering_id": offering_name})
    if int(include_direct_cost) and direct:
        model["lines"].append({"label": offering["name"] + " direct costs", "kind": "direct", "amount": str(direct), "quantity": str(units), "frequency": "monthly", "start": start + "-01", "offering_id": offering_name})
    rev = planning.save_revision(b, model, "Founder-reviewed offering assumptions", "Base", True)
    capacity = offering.get("max_capacity")
    return {"revision": rev, "capacity_warning": bool(capacity not in (None, "") and units > Decimal(str(capacity))), "monthly_units": str(units), "recorded_capacity": capacity}


@frappe.whitelist(methods=["POST"])
def apply_establishment_cost(business_id, establishment_name, requirement_id, amount, start_period, reviewed=0):
    b = planning.access(business_id, ("Owner", "Planner"), True)
    if planning.role(b) != "Owner" or int(reviewed) != 1: frappe.throw("The business owner must review and confirm this forecast change", frappe.PermissionError)
    doc = planning.get(RECORD, b, establishment_name); obj = decode(doc.payload)
    req = next((r for r in obj.get("requirements", []) if r.get("id") == requirement_id), None)
    if not req or not req.get("estimated_cost"): frappe.throw("Save an establishment cost estimate first")
    if not b.active_revision: frappe.throw("Configure a working forecast first")
    model = deepcopy(planning.current(b)["model"])
    model_currency = model.get("currency", "CAD")
    if (req.get("currency") or model_currency) != model_currency:
        frappe.throw("Establishment cost currency must match the forecast currency. Review the requirement or forecast before applying it.")
    model["lines"].append({"label": req["area"] + " setup cost", "kind": "expenses", "amount": str(money(amount, model_currency)), "frequency": "once", "start": str(start_period) + "-01", "day": 1, "establishment_requirement": requirement_id})
    return planning.save_revision(b, model, "Owner-reviewed establishment cost", "Base", True)


@frappe.whitelist(methods=["POST"])
def apply_capital_to_forecast(business_id, capital_name, line_ids, reviewed=0):
    b = planning.access(business_id, ("Owner", "Planner"), True)
    if planning.role(b) != "Owner" or int(reviewed) != 1: frappe.throw("The business owner must review and confirm this forecast change", frappe.PermissionError)
    doc = planning.get(RECORD, b, capital_name)
    if doc.record_type != "Capital Plan": frappe.throw("Select a capital plan")
    if not b.active_revision: frappe.throw("Configure a working forecast first")
    chosen = set(frappe.parse_json(line_ids)); obj = decode(doc.payload); model = deepcopy(planning.current(b)["model"])
    model_currency = model.get("currency", "CAD")
    for item in obj.get("items", []):
        if item.get("id") not in chosen: continue
        if (item.get("currency") or model_currency) != model_currency:
            frappe.throw("Capital item currency must match the forecast currency. Review the item or forecast before applying it.")
        if item.get("direction") == "Use": frappe.throw("A use of funds is not a cash source")
        if item.get("status") != "Funds received": frappe.throw("Only funds received may be added to forecast cash; applications and offers remain uncertain")
        kind = "draw" if item.get("source_type") in ("Loan", "Credit facility") else "contribution"
        model["lines"] = [line for line in model["lines"] if line.get("capital_item_id") != item.get("id")]
        effective = str(item.get("date") or model["start"])
        effective_date = effective + "-01" if len(effective) == 7 else effective
        model["lines"].append({"label": "Received " + item.get("source_type", "funding") + " " + str(item.get("id"))[:6], "kind": kind, "amount": str(money(item.get("amount"), model_currency)), "frequency": "once", "start": effective_date, "capital_item_id": item.get("id")})
        if kind == "draw" and item.get("periods"):
            schedule = loan_schedule(item["amount"], item.get("annual_rate", 0), item["periods"], item.get("payments_per_year", 12), item.get("defer_periods", 0), model_currency)
            principal_by_month, interest_by_month, capitalized_by_month = {}, {}, {}
            start_date = date.fromisoformat(effective_date)
            for payment in schedule:
                freq = int(item.get("payments_per_year", 12))
                if freq in (12, 4, 1):
                    months_elapsed = (payment["period"] - 1) * (12 // freq)
                    year, month_num = divmod(start_date.year * 12 + start_date.month - 1 + months_elapsed, 12)
                    period_key = f"{year:04}-{month_num + 1:02}"
                else:
                    from datetime import timedelta
                    days = 14 if freq == 26 else 7
                    d = start_date + timedelta(days=days * (payment["period"] - 1))
                    period_key = d.strftime("%Y-%m")
                principal_by_month[period_key] = str(money(Decimal(principal_by_month.get(period_key, "0")) + Decimal(payment["principal"]), model_currency))
                if int(payment["period"]) <= int(item.get("defer_periods", 0)):
                    capitalized_by_month[period_key] = str(money(Decimal(capitalized_by_month.get(period_key, "0")) + Decimal(payment["interest"]), model_currency))
                else:
                    interest_by_month[period_key] = str(money(Decimal(interest_by_month.get(period_key, "0")) + Decimal(payment["interest"]), model_currency))
            if capitalized_by_month:
                model["lines"].append({"label": "Capitalized deferred interest " + str(item.get("id"))[:6], "kind": "capitalized_interest", "amount": "0", "frequency": "monthly", "start": effective_date, "overrides": capitalized_by_month, "capital_item_id": item.get("id")})
            model["lines"].append({"label": "Loan principal repayments " + str(item.get("id"))[:6], "kind": "repayment", "amount": "0", "frequency": "monthly", "start": effective_date, "overrides": principal_by_month, "capital_item_id": item.get("id")})
            model["lines"].append({"label": "Loan interest " + str(item.get("id"))[:6], "kind": "interest", "amount": "0", "frequency": "monthly", "start": effective_date, "overrides": interest_by_month, "capital_item_id": item.get("id")})
    if not chosen: frappe.throw("Select at least one received funding item")
    return planning.save_revision(b, model, "Owner-reviewed received capital", "Base", True)


def plan_content(b, profile):
    selections = profile.get("sections") or SECTIONS
    if any(s not in SECTIONS for s in selections): frappe.throw("Invalid business plan section selection")
    if profile.get("funding_application") and "Funding application requirements" not in selections:
        frappe.throw("Select Funding application requirements before including a funding application")
    plan = frappe.get_doc("Business Plan", b.plan_id)
    content = {}
    mapping = {
        "Executive summary": ("executive_summary",), "Company description": ("company_description",),
        "Business structure and ownership": ("business_structure",), "Products and services": ("products_and_services",),
        "Market research": ("target_market_and_competition",), "Sales and marketing strategy": ("sales_and_marketing",),
        "Operations and delivery": ("operations_and_team",), "Management and personnel": ("operations_and_team",),
        "Financial forecasts and statements": ("financial_projections",), "Sources and uses of funds": ("funding_needs",),
        "Milestones and contingencies": ("milestones_and_risks",),
    }
    for section in selections:
        existing = next((x.narrative for x in (plan.get("plan_sections") or []) if x.heading == section and x.narrative), "")
        content[section] = {"narrative": existing or next((plan.get(f) for f in mapping.get(section, ()) if plan.get(f)), ""), "records": []}
        translation = (profile.get("section_translations") or {}).get(section) or {}
        if translation.get("founder_words") and translation.get("decision_ready_version"):
            content[section]["translation_audience"] = translation.get("ai_audience") or "Founder-authored"
            content[section].update(
                narrative=translation["decision_ready_version"],
                founder_words=translation["founder_words"],
                translation_status="Founder reviewed",
            )
        if section == "Commercial validation":
            from .validation import VALIDATION
            content[section]["records"] = [dict(name=x.name, title=x.title, stage=x.lifecycle_stage, summary=x.current_work, uncertainty=x.uncertainty) for x in frappe.get_all(VALIDATION, filters={"business_id": b.name}, fields=["name", "title", "lifecycle_stage", "current_work", "uncertainty"])]
        if section == "Competitive alternatives":
            from .validation import ALTERNATIVE
            content[section]["records"] = [dict(name=x.name, title=x.alternative_name, type=x.alternative_type, customer_group=x.customer_group, solves=x.solves, tradeoffs=x.tradeoffs, price_or_cost=x.price_or_cost, evidence=x.evidence) for x in frappe.get_all(ALTERNATIVE, filters={"business_id": b.name}, fields=["name", "alternative_name", "alternative_type", "customer_group", "solves", "tradeoffs", "price_or_cost", "evidence"])]
        if section == "Products and services":
            content[section]["records"] = [dict(title=x.title, status=x.status, **decode(x.payload)) for x in frappe.get_all(RECORD, filters={"business_id": b.name, "record_type": "Offering"}, fields=["title", "status", "payload"])]
        if section == "Business establishment":
            content[section]["records"] = [dict(title=x.title, **decode(x.payload)) for x in frappe.get_all(RECORD, filters={"business_id": b.name, "record_type": "Establishment"}, fields=["title", "payload"])]
        if section == "Funding application requirements" and profile.get("funding_application"):
            app = frappe.get_doc("Funding Application", profile["funding_application"])
            app.check_permission("read")
            if app.business_id != b.name:
                frappe.throw("The selected funding application belongs to another business", frappe.PermissionError)
            content[section]["records"] = [{
                "application": app.application_title,
                "channel": frappe.db.get_value("Funding Channel", app.channel, "channel_name"),
                "status": app.status,
                "requirements": [{
                    "requirement": row.requirement,
                    "type": row.requirement_type,
                    "confirmation": row.confirmation,
                    "applicability": row.applicability,
                    "evidence_status": row.evidence_status,
                    "evidence": row.evidence,
                    "due_date": str(row.due_date or ""),
                    "source_url": row.source_url,
                    "source_location": row.source_location,
                    "source_quote": row.source_quote,
                    "retrieved_at": str(row.retrieved_at or ""),
                } for row in app.requirements],
            }]
        if section == "Sources and uses of funds":
            content[section]["records"] = [dict(title=x.title, **decode(x.payload)) for x in frappe.get_all(RECORD, filters={"business_id": b.name, "record_type": "Capital Plan"}, fields=["title", "payload"])]
        if section == "Milestones and contingencies":
            content[section]["records"] = [dict(title=x.title, status=x.status, **decode(x.payload)) for x in frappe.get_all(RECORD, filters={"business_id": b.name, "record_type": "Business Risk"}, fields=["title", "status", "payload"])]
        if section == "Supporting evidence and appendices":
            content[section]["records"] = []
    selected_evidence = profile.get("evidence_ids") or []
    if selected_evidence and "Supporting evidence and appendices" not in selections:
        frappe.throw("Select Supporting evidence and appendices before including supporting evidence")
    if selected_evidence:
        from .validation import EVIDENCE
        evidence_rows = []
        for name in selected_evidence:
            ev = frappe.get_doc(EVIDENCE, name); ev.check_permission("read")
            if ev.business_id != b.name: frappe.throw("Selected evidence belongs to another business", frappe.PermissionError)
            file_snapshot = None
            if ev.file:
                from .file_security import attached_private_file
                file_doc = attached_private_file(ev.file, EVIDENCE, ev.name)
                path = file_doc.get_full_path(); raw = open(path, "rb").read()
                file_snapshot = {"name": file_doc.file_name, "sha256": hashlib.sha256(raw).hexdigest(), "bytes": raw}
            evidence_rows.append({"record": {"id": ev.name, "question": ev.question, "type": ev.source_type, "date": str(ev.evidence_date or ""), "source": ev.source_name, "direction": ev.direction, "level": ev.evidence_level, "summary": ev.summary, "quote": ev.quote, "source_url": ev.source_url, "file_name": file_snapshot.get("name") if file_snapshot else "", "file_sha256": file_snapshot.get("sha256") if file_snapshot else ""}, "file_snapshot": file_snapshot})
        content.setdefault("Supporting evidence and appendices", {"narrative": "", "records": []})["records"] = [x["record"] for x in evidence_rows]
    else:
        evidence_rows = []
    snapshot_evidence_files = evidence_rows
    selected_decks = profile.get("deck_ids") or []
    if selected_decks and "Supporting evidence and appendices" not in selections:
        frappe.throw("Select Supporting evidence and appendices before including pitch decks")
    deck_rows = []
    for name in selected_decks:
        deck = frappe.get_doc("Business Pitch Deck", name); deck.check_permission("read")
        if deck.business_plan != b.plan_id: frappe.throw("Selected pitch deck belongs to another business", frappe.PermissionError)
        if not deck.reviewed: frappe.throw("Review a pitch deck before including it in a frozen plan")
        deck_rows.append({"title": deck.pitch_title, "audience": deck.audience, "deck_id": deck.name, "financial_revision": deck.finance_revision or "", "slides": [{"title": row.title, "body": row.body, "notes": row.notes, "chart_metric": row.chart_metric} for row in deck.slides], "chart_snapshot": deck.chart_snapshot or ""})
    if deck_rows:
        content.setdefault("Supporting evidence and appendices", {"narrative": "", "records": []})["records"].extend(deck_rows)
    revision = profile.get("forecast_revision")
    if revision:
        revision_doc = planning.get(planning.REV, b, revision)
        if revision_doc.stage != "Published": frappe.throw("Only a published forecast revision can be included")
        snap = planning.data(revision_doc)
        if "Financial forecasts and statements" in content:
            content["Financial forecasts and statements"]["approved_revision"] = {"name": revision, "result": snap.get("result"), "reason": snap.get("reason")}
    selected_periods = set(profile.get("actual_periods") or [])
    if selected_periods and "Financial forecasts and statements" not in content:
        frappe.throw("Select Financial forecasts and statements before including actuals")
    if selected_periods:
        actuals = {}
        for row in planning.find(planning.ACT, b):
            if row.record_key in selected_periods:
                actuals.setdefault(row.record_key, planning.data(row))
        if selected_periods != set(actuals): frappe.throw("One or more selected actual periods are no longer available")
        content["Financial forecasts and statements"]["selected_actuals"] = actuals
    return {"title": profile.get("title") or plan.business_name, "audience": profile.get("audience", "Internal management"), "framework": profile.get("framework", "Traditional"), "currency": decode(b.profile).get("currency", "CAD"), "business_name": plan.business_name, "sections": content, "source_plan_modified": str(plan.modified), "generated_at": frappe.utils.now_datetime().isoformat(), "_selected_evidence_files": snapshot_evidence_files}


@frappe.whitelist()
def plan_translation_disclosure(business_id):
    b = planning.access(business_id, EDITORS)
    from .service import disclosure_info
    return disclosure_info("Draft section", set(), include_finance=False)


@frappe.whitelist(methods=["POST"])
def translate_plan_section(business_id, section, founder_words, audience):
    b = planning.access(business_id, EDITORS)
    if section not in SECTIONS:
        frappe.throw("Choose a business plan section")
    founder_words = (founder_words or "").strip()
    if not founder_words:
        frappe.throw("Add your own words first so the draft can preserve what you mean")
    plan = frappe.get_doc("Business Plan", b.plan_id)
    plan.check_permission("read")
    from .service import invoke
    out = invoke(
        "Draft section",
        frappe._dict(selected_context="", extra_instructions="", audience=audience),
        plan,
        {"section": section, "audience": audience, "founder_words": founder_words},
    )
    return out


@frappe.whitelist(methods=["POST"])
def freeze_plan(business_id, profile, include_sections):
    b = planning.access(business_id, EDITORS, True); obj = frappe.parse_json(profile); selected = frappe.parse_json(include_sections)
    if obj.get("framework") not in ("Traditional", "Lean"): frappe.throw("Choose Traditional or Lean")
    for section, translation in (obj.get("section_translations") or {}).items():
        if translation.get("ai_audience") and translation["ai_audience"] != obj.get("audience", "Internal management"):
            frappe.throw(f"Review or regenerate the {section} translation for the selected audience before freezing this plan")
    obj["sections"] = selected
    snapshot = plan_content(b, obj)
    evidence_files = snapshot.pop("_selected_evidence_files", [])
    encoded = canonical(snapshot); digest = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
    snapshot["snapshot_hash"] = digest
    encoded = canonical(snapshot)
    doc = frappe.get_doc(dict(doctype=RECORD, business_id=b.name, record_type="Plan Version", title=snapshot["title"], status="Frozen", payload=encoded, reference_id=obj.get("forecast_revision") or "", reference_doctype="Forecast Revision" if obj.get("forecast_revision") else ""))
    doc.flags.freeze_plan = True; doc.insert(ignore_permissions=True)
    # Render concrete, downloadable files. The frozen JSON remains the canonical version.
    files = export_files(snapshot, digest)
    result = {}
    for ext, content in files.items():
        saved = frappe.get_doc(dict(doctype="File", file_name=f"{slug(snapshot['title'])}-business-plan-{doc.name[:8]}.{ext}", content=content, is_private=1, attached_to_doctype=RECORD, attached_to_name=doc.name)).insert(ignore_permissions=True)
        result[ext] = saved.file_url
    for item in evidence_files:
        if item.get("file_snapshot"):
            file_info = item["file_snapshot"]
            copied = frappe.get_doc(dict(doctype="File", file_name=file_info["name"], content=file_info["bytes"], is_private=1, attached_to_doctype=RECORD, attached_to_name=doc.name)).insert(ignore_permissions=True)
            if not copied.is_private or copied.attached_to_name != doc.name:
                frappe.throw("Supporting evidence could not be preserved privately", frappe.PermissionError)
    save_record(b.name, "Plan Profile", obj.get("title") or snapshot["title"], canonical({"title": obj.get("title") or snapshot["title"], "audience": obj.get("audience", "Internal management"), "framework": obj.get("framework", "Traditional"), "sections": selected, "forecast_revision": obj.get("forecast_revision") or "", "actual_periods": obj.get("actual_periods") or [], "evidence_ids": obj.get("evidence_ids") or [], "deck_ids": obj.get("deck_ids") or [], "funding_application": obj.get("funding_application") or "", "section_translations": obj.get("section_translations") or {}}), status="Ready")
    return {"version": doc.name, "hash": digest, "files": result}


def slug(value): return re.sub(r"[^A-Za-z0-9_-]+", "-", str(value)).strip("-")[:50] or "business"


def export_files(snapshot, digest):
    from docx import Document as Word
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import simpleSplit
    doc = Word(); doc.add_heading(snapshot["title"], 0); doc.add_paragraph(f"Prepared for {snapshot['audience']} · {snapshot['framework']} plan")
    def label(key):
        return str(key).replace("_", " ").replace("id", "ID").title()
    def details(value, depth=0):
        if isinstance(value, dict):
            for k, v in value.items():
                if v in (None, "", [], {}): continue
                if isinstance(v, (dict, list)):
                    yield from details(v, depth + 1)
                else:
                    yield "  " * depth + f"{label(k)}: {v}"
        elif isinstance(value, list):
            for item in value:
                yield from details(item, depth)
        else:
            yield str(value)
    for heading, section in snapshot["sections"].items():
        doc.add_heading(heading, level=1)
        if section.get("narrative"): doc.add_paragraph(str(section["narrative"]))
        if section.get("approved_revision"):
            summary = section["approved_revision"].get("result", {}).get("summary", {})
            if summary: doc.add_paragraph("Approved forecast summary: " + json.dumps(summary, ensure_ascii=False, default=str))
        for row in section.get("records", []):
            doc.add_paragraph(str(row.get("title") or row.get("summary") or row.get("name") or "Record"), style="List Bullet")
            for detail in details(row): doc.add_paragraph(detail)
        for k, v in section.items():
            if k not in ("narrative", "records", "approved_revision") and v not in (None, "", [], {}): doc.add_paragraph(f"{k.replace('_',' ').title()}: {json.dumps(v, ensure_ascii=False, default=str)}")
    doc.add_paragraph("Frozen version SHA-256: " + digest)
    word = io.BytesIO(); doc.save(word)
    pdf = io.BytesIO(); c = canvas.Canvas(pdf, pagesize=letter); width, height = letter; y = height - 48
    def draw(text, font="Helvetica", size=10):
        nonlocal y
        for line in simpleSplit(str(text), font, size, width - 96):
            if y < 54: c.showPage(); y = height - 48
            c.setFont(font, size); c.drawString(48, y, line); y -= size + 5
    draw(snapshot["title"], "Helvetica-Bold", 18); draw(f"Prepared for {snapshot['audience']} · {snapshot['framework']} plan")
    for heading, section in snapshot["sections"].items():
        y -= 8; draw(heading, "Helvetica-Bold", 13)
        if section.get("narrative"): draw(section["narrative"])
        if section.get("approved_revision"): draw(json.dumps(section["approved_revision"], ensure_ascii=False, default=str))
        for row in section.get("records", []):
            draw(str(row.get("title") or row.get("summary") or row.get("name") or "Record"), "Helvetica-Bold", 10)
            for detail in details(row): draw(detail)
    draw("Frozen version SHA-256: " + digest); c.save()
    out = {"docx": word.getvalue(), "pdf": pdf.getvalue()}
    financial = snapshot["sections"].get("Financial forecasts and statements", {}).get("approved_revision", {}).get("result")
    actuals = snapshot["sections"].get("Financial forecasts and statements", {}).get("selected_actuals", {})
    if financial or actuals:
        from openpyxl import Workbook
        book = Workbook(); sheet = book.active; sheet.title = "Forecast months"
        months = (financial or {}).get("months", []); sheet.append(list(months[0]) if months else ["period"])
        for row in months: sheet.append([row[k] for k in row])
        summary = book.create_sheet("Summary"); summary.append(["Metric", "Value"])
        for key, val in (financial or {}).get("summary", {}).items(): summary.append([key, str(val)])
        if actuals:
            actual_sheet = book.create_sheet("Selected actuals")
            actual_sheet.append(["Period", "Actual inputs"])
            for period, values in actuals.items(): actual_sheet.append([period, json.dumps(values, ensure_ascii=False, default=str)])
        buf = io.BytesIO(); book.save(buf); out["xlsx"] = buf.getvalue()
    return out


@frappe.whitelist(methods=["POST"])
def create_erpnext_item(business_id, offering_name, item_code=None, reviewed=0):
    b = planning.access(business_id, ("Owner", "Planner"), True)
    if int(reviewed) != 1: frappe.throw("Review and confirm the ERPNext Item details first")
    if "erpnext" not in frappe.get_installed_apps() or not frappe.db.exists("DocType", "Item"):
        frappe.throw("ERPNext is not installed. The offering remains available in Business Plans.")
    if not frappe.has_permission("Item", "create"): frappe.throw("You do not have ERPNext Item creation permission", frappe.PermissionError)
    rec = planning.get(RECORD, b, offering_name); data = decode(rec.payload)
    if rec.record_type != "Offering": frappe.throw("Select an offering")
    if data.get("erpnext_item") and frappe.db.exists("Item", data["erpnext_item"]): return data["erpnext_item"]
    stock_uom = frappe.db.get_value("UOM", "Nos", "name") or frappe.db.get_value("UOM", {}, "name")
    item_group = frappe.db.get_value("Item Group", "All Item Groups", "name") or frappe.db.get_value("Item Group", {}, "name")
    if not stock_uom or not item_group:
        frappe.throw("Complete ERPNext setup and add an Item Group and Unit of Measure before converting this offering")
    code = (item_code or slug(data.get("name") or rec.title)).upper()[:140]
    stock = data.get("offering_type") in ("Physical product", "Rental")
    item = frappe.get_doc(dict(doctype="Item", item_code=code, item_name=data.get("name") or rec.title, item_group=item_group, description=data.get("description", ""), is_stock_item=1 if stock else 0, stock_uom=stock_uom, standard_rate=float(data.get("price") or 0))).insert()
    data["erpnext_item"] = item.name; data["erpnext_item_created_at"] = frappe.utils.now_datetime().isoformat(); rec.payload = canonical(data); rec.save()
    return item.name


@frappe.whitelist()
def loan_calculation_self_test():
    """Small deterministic check available to a system administrator."""
    if frappe.session.user != "Administrator": frappe.throw("Administrator only", frappe.PermissionError)
    rows = loan_schedule("12000", "0", 12)
    return {"opening": "12000.00", "closing": rows[-1]["closing_balance"], "periods": len(rows)}
