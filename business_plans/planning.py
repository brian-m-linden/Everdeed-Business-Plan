"""Site-local planning ledger. All write operations serialize on the business row."""

import csv, io, json, copy
from decimal import Decimal
from collections import defaultdict
from datetime import date
import frappe
import business_plans_finance as engine
from business_plans_library import template, OPTIONS, INDUSTRIES, VERSION
from . import config

BUS = "Planning Business"
REV = "Forecast Revision"
ACT = "Financial Actual"
BUD = "Planning Budget"
PER = "Planning Period"
SCEN = "Forecast Scenario"
ROLES = ["Owner", "Planner", "Approver", "Reviewer", "Reader"]


def pack(data):
    return json.dumps(data, default=str, ensure_ascii=False, allow_nan=False)


def data(doc):
    return json.loads(doc.payload)


def record(dt, b, key, payload, stage="Saved", ref="", **tables):
    return frappe.get_doc(
        dict(
            doctype=dt,
            business_id=b.name if b else "_library",
            record_key=key,
            payload=pack(payload),
            stage=stage,
            reference_id=ref,
            author_id=frappe.session.user,
            **tables,
        )
    ).insert(ignore_permissions=True)


def find(dt, b, **filters):
    return frappe.get_all(
        dt,
        filters=dict(business_id=b.name, **filters),
        fields=[
            "name",
            "record_key",
            "author_id",
            "stage",
            "reference_id",
            "creation",
            "payload",
        ],
        order_by="creation desc, name desc",
    )


def get(dt, b, name):
    if not isinstance(name, str) or not name:
        frappe.throw("Select a record")
    doc = frappe.get_doc(dt, name)
    if doc.business_id != b.name:
        frappe.throw("Wrong business", frappe.PermissionError)
    return doc


def business(plan, profile=None):
    b = frappe.get_doc(
        dict(
            doctype=BUS,
            plan_id=plan.name,
            principal=plan.owner,
            profile=pack(profile or {"name": plan.business_name, "legacy": True}),
        )
    ).insert(ignore_permissions=True)
    frappe.get_doc(
        dict(
            doctype="Planning Settings",
            business_id=b.name,
            payload=pack(
                dict(
                    threshold=10, cadences=["Weekly", "Monthly", "Quarterly", "Annual"]
                )
            ),
        )
    ).insert(ignore_permissions=True)
    return b


def setup():
    config.setup()
    from .funding_catalog import seed as seed_funding

    seed_funding()
    for option in OPTIONS:
        for dt, key in [
            ("Business Plan Template", option),
            ("Template Version", option + " " + VERSION),
        ]:
            if not frappe.db.exists(dt, {"record_key": key}):
                record(dt, None, key, template(option))
    for industry in INDUSTRIES:
        if not frappe.db.exists("Industry Model", {"record_key": industry}):
            record(
                "Industry Model",
                None,
                industry,
                template(OPTIONS[0], industry, True)["model"],
            )
    for p in frappe.get_all("Business Plan", fields=["name", "owner", "business_name"]):
        if not frappe.db.exists(BUS, {"plan_id": p.name}):
            business(p)


def role(b):
    u = frappe.session.user
    if u == b.principal:
        return "Owner"
    return next((m.responsibility for m in b.members if m.account == u), None)


def access(name, allowed=ROLES, lock=False):
    if not isinstance(name, str) or not name:
        frappe.throw("Select a business")
    b = frappe.get_doc(BUS, name, for_update=lock)
    if role(b) not in allowed:
        frappe.throw("Business access denied", frappe.PermissionError)
    return b


def closed(b):
    entries = {}
    for row in find(PER, b):
        if row.stage not in ("Closed", "Reopened"):
            continue
        entries.setdefault(row.record_key, row)
    return {k: data(r) for k, r in entries.items() if r.stage == "Closed"}


def compute(b, model):
    periods = closed(b)
    if not 12 <= int(model.get("horizon", 36)) <= 120:
        frappe.throw("Use a forward horizon of 12 to 120 months")
    if periods:
        base = next(iter(periods.values()))["model"]
        if any(
            str(model.get(k)) != str(base.get(k))
            for k in ("start", "currency", "fiscal")
        ):
            frappe.throw("Opening balances and calendar are locked after close")

        def balances(obj):
            return [engine.number(obj.get(k, 0)) for k in engine.BALANCES] + [
                obj.get(k) for k in ("receivables_due", "payables_due")
            ]

        if balances(base["opening"]) != balances(model["opening"]):
            frappe.throw("Opening balances are locked after close")
        model["opening"] = base["opening"]
    try:
        return engine.calculate_forecast(
            model,
            {p: x["inputs"] for p, x in periods.items()},
            {p: x["model"] for p, x in periods.items()},
        )
    except (TypeError, KeyError, ArithmeticError, IndexError, ValueError) as exc:
        frappe.throw(
            "Check assumptions and dates. " + frappe.utils.escape_html(str(exc))
        )


def current(b):
    return data(get(REV, b, b.active_revision))


def save_revision(b, model, reason, scenario="Base", activate=True):
    result = compute(b, model)
    tables = defaultdict(list)
    for r in model["lines"]:
        table = {
            "revenue": "revenue_stream",
            "payroll": "personnel_plan",
            "capex": "capital_asset_plan",
            "expenses": "expense_schedule",
        }.get(
            r["kind"],
            "financing_plan"
            if r["kind"]
            in (
                "draw",
                "credit_draw",
                "repayment",
                "distribution",
                "contribution",
                "credit_payment",
            )
            else "financial_assumption",
        )
        tables["rows_" + table].append(dict(item_label=r["label"], payload=pack(r)))
    f = record(
        "Financial Forecast", b, scenario, model, ref=b.active_revision, **tables
    )
    plan = frappe.get_doc("Business Plan", b.plan_id)
    snap = dict(
        model=model,
        result=result,
        reason=reason,
        previous=b.active_revision,
        plan_revision=str(plan.modified),
        effective=frappe.utils.today(),
        engines={
            "finance": engine.VERSION,
            "openvariance": "5949a29",
            "finbot": "dcb6bfe",
        },
    )
    rev = record(
        REV,
        b,
        scenario,
        snap,
        "Working" if activate else "Scenario",
        f.name,
        rows_financial_period_value=[
            dict(period_key=r["period"], payload=pack(r)) for r in result["months"]
        ],
    )
    record(
        "Cash Forecast",
        b,
        scenario,
        result["weeks"],
        ref=rev.name,
        rows_planned_cash_event=[
            dict(period_key=e["date"], item_label=e["label"], payload=pack(e))
            for e in result["events"]
        ],
    )
    record(SCEN, b, scenario, result["summary"], ref=rev.name)
    if activate:
        b.active_revision = rev.name
        b.save(ignore_permissions=True)
    return rev.name


def initialize(b, t):
    model = t["model"]
    save_revision(b, model, "Initial forecast")
    for label, factor in [("Optimistic", "1.15"), ("Pessimistic", "0.85")]:
        variant = copy.deepcopy(model)
        for line in variant["lines"]:
            if line["kind"] == "revenue":
                line["amount"] = str(Decimal(str(line["amount"])) * Decimal(factor))
        save_revision(b, variant, "Illustrative sales sensitivity", label, False)
    for k in t["kpis"]:
        record("Planning KPI", b, k, dict(owner=b.principal))
    record(
        "Business Milestone",
        b,
        t["milestone"],
        dict(owner=b.principal, due=model["start"] + "-01"),
        "Open",
    )


def wizard(options):
    opt = options.get("option", OPTIONS[0])
    industry = options.get("industry")
    if isinstance(industry, str):
        industry = [value.strip() for value in industry.split(",") if value.strip()]
    t = template(
        opt,
        industry,
        bool(options.get("illustrative")),
        options.get("framework"),
    )
    if options.get("copy_from"):
        other = access(options["copy_from"], ["Owner"])
        original = frappe.get_doc("Business Plan", other.plan_id)
        t["sections"] = [
            dict(heading=r.heading, narrative=r.narrative, guidance=r.guidance)
            for r in original.plan_sections
        ]
        t["model"] = current(other)["model"]
        t["original"] = {
            k: original.get(k)
            for k in config.CONTEXT
            if k not in ("figures", "plan_sections", "business_name")
        }
        t["attribution"] = original.library_source
    model = t["model"]
    if options.get("stage") == "Established" and not options.get("copy_from"):
        model["opening"].update(
            {k: 0 for k in engine.BALANCES if k not in model["opening"]}
        )
    if not options.get("copy_from"):
        model.update(
            start=engine.month(options["start"]),
            currency=options["currency"],
            fiscal=int(options["fiscal"]),
        )
    return t


@frappe.whitelist(methods=["POST"])
def create(options, preview=1):
    frappe.has_permission("Business Plan", "create", throw=True)
    opt = frappe.parse_json(options)
    t = wizard(opt)
    if int(preview):
        return t
    if opt.get("legacy"):
        b = access(opt["legacy"], ["Owner"], True)
        if b.active_revision:
            frappe.throw("Already configured")
    else:
        plan = frappe.get_doc(
            dict(
                doctype="Business Plan",
                plan_title=opt["name"],
                business_name=opt["name"],
                plan_sections=t["sections"],
                library_source=t["attribution"],
                pitch_guidance=t["pitch"],
                **t.get("original", {}),
            )
        )
        plan.flags.wizard = True
        plan.insert()
        b = business(plan)
    b.profile = pack(
        dict(
            name=frappe.db.get_value("Business Plan", b.plan_id, "business_name"),
            stage=opt["stage"],
            jurisdiction=opt["jurisdiction"],
            framework=t["framework"],
            industry=t["industry"],
            industries=t.get("industries", [t["industry"]]),
            industry_guidance=t.get("industry_guidance", []),
            version=VERSION,
            illustrative=t["illustrative"],
        )
    )
    initialize(b, t)
    return b.name


def header(row):
    return {
        k: row.get(k)
        for k in (
            "name",
            "record_key",
            "author_id",
            "creation",
            "reference_id",
            "stage",
        )
    }


@frappe.whitelist()
def catalog():
    account = frappe.session.user
    ids = frappe.get_all(
        "Planning Member", filters={"account": account}, pluck="parent"
    )
    rows = frappe.get_all(
        BUS,
        or_filters={"principal": account, "name": ["in", ids or ["-"]]},
        fields=["name", "profile", "plan_id"],
    )
    return dict(
        can_create=bool(frappe.has_permission("Business Plan", "create")),
        erpnext_available=(
            "erpnext" in frappe.get_installed_apps()
            and bool(frappe.db.exists("DocType", "Project"))
            and bool(frappe.db.exists("DocType", "Task"))
        ),
        options=OPTIONS,
        industries=INDUSTRIES,
        businesses=[
            dict(id=r.name, plan=r.plan_id, **json.loads(r.profile)) for r in rows
        ],
    )


@frappe.whitelist()
def project_options(business_id):
    from . import erpnext_project

    return erpnext_project.options(business_id)


@frappe.whitelist(methods=["POST"])
def create_erpnext_project(business_id, values):
    from . import erpnext_project

    return erpnext_project.create(business_id, frappe.parse_json(values))


@frappe.whitelist()
def erpnext_accounting_companies(business_id):
    from . import erpnext_accounting

    return erpnext_accounting.companies(business_id)


@frappe.whitelist()
def erpnext_accounting_options(business_id, company):
    from . import erpnext_accounting

    return erpnext_accounting.account_options(business_id, company)


@frappe.whitelist(methods=["POST"])
def erpnext_accounting_preview(
    business_id, company, from_period, to_period, mapping, auto_sync=0
):
    from . import erpnext_accounting

    return erpnext_accounting.preview(
        business_id, company, from_period, to_period, mapping, auto_sync
    )


@frappe.whitelist(methods=["POST"])
def erpnext_accounting_sync(business_id, token, replace=0):
    from . import erpnext_accounting

    return erpnext_accounting.sync(business_id, token, replace)


def comparison(b, p, row, previous):
    def at(rows, period):
        return next((x for x in rows if x["period"] == period), {})

    budgets = [m for r in find(BUD, b, stage="Approved") for m in data(r)["months"]]
    targets = dict(
        budget=at(budgets, p),
        forecast=at(previous, p),
        prior_year=at(previous, engine.month(p, -12)),
    )
    return {
        k: {
            name: engine.analyse_variance(row[k], other.get(k))
            for name, other in targets.items()
        }
        for k in (
            "revenue",
            "expenses",
            "payroll",
            "direct",
            "gross_profit",
            "operating_profit",
            "net_income",
            "cash",
        )
    }


@frappe.whitelist()
def view(business_id, revision=None):
    b = access(business_id)
    who = role(b)
    if who == "Reader":
        if not b.approved_revision:
            frappe.throw("No published forecast")
        rev = data(get(REV, b, b.approved_revision))
        return dict(
            role=who, result=rolling(rev["result"]), currency=rev["model"]["currency"]
        )
    snap = data(get(REV, b, revision or b.active_revision))
    periods = closed(b)
    state = dict(
        role=who,
        plan=b.plan_id,
        active=b.active_revision,
        approved=b.approved_revision,
        independent=b.independent,
        revision=revision or b.active_revision,
        model=snap["model"],
        result=rolling(snap["result"]),
        reason=snap["reason"],
        profile=json.loads(b.profile),
        history=[header(r) for r in find(REV, b)],
        closed=sorted(periods),
        decisions={p: v["comparison"] for p, v in periods.items()},
        members=[
            dict(account=m.account, responsibility=m.responsibility) for m in b.members
        ]
        if who == "Owner"
        else [],
        scenarios=[],
        pending=[],
        records={},
    )
    seen = set()
    for r in find(SCEN, b):
        if r.record_key not in seen:
            state["scenarios"].append(
                dict(scenario=r.record_key, revision=r.reference_id, **data(r))
            )
            seen.add(r.record_key)
    for dt in [PER, BUD]:
        state["pending"] += [
            dict(doctype=dt, kind=data(r)["kind"], **header(r))
            for r in find(dt, b, stage="Pending")
        ]
    state["period_history"] = [
        dict(
            **header(r),
            operation=data(r)["kind"],
            reason=data(r).get("reason"),
            approver=data(r).get("approved_by"),
        )
        for r in find(PER, b)
    ]
    for dt in [
        "Planning Action",
        "Business Milestone",
        "Planning KPI",
        "Planning Review",
        "Predictive Forecast",
        ACT,
        BUD,
        "Actuals Import",
    ]:
        state["records"][dt] = [dict(**header(r), details=data(r)) for r in find(dt, b)]
    if who == "Owner":
        state["legacy"] = [
            dict(
                metric=r.metric,
                period=r.period_label,
                amount=r.amount,
                currency=r.currency,
            )
            for r in frappe.get_doc("Business Plan", b.plan_id).figures
        ]
    return state


def parse_actuals(raw, mapping):
    reader = csv.DictReader(io.StringIO(raw.lstrip("\ufeff")))
    if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
        raise ValueError("Missing or duplicate columns")
    result = {}
    for row in reader:
        cells = {
            mapping.get(k, k): v
            for k, v in row.items()
            if mapping.get(k, k) != "ignore"
        }
        if len(cells) != len([k for k in row if mapping.get(k, k) != "ignore"]):
            raise ValueError("Duplicate mapping")
        p = engine.month(cells.pop("period", ""))
        if p in result:
            raise ValueError("Duplicate period " + p)
        if not set(cells) <= set(engine.FLOWS) or not {
            "revenue",
            "direct",
            "expenses",
            "payroll",
        } <= set(cells):
            raise ValueError(
                "Map period, revenue, direct, payroll and expenses. Mark unused fields ignore."
            )
        if any(
            v is None or not v.strip() or engine.number(v) < 0 for v in cells.values()
        ):
            raise ValueError("Enter an explicit zero or a positive amount")
        result[p] = {k: str(engine.number(v)) for k, v in cells.items()}
    if not result:
        raise ValueError("No rows")
    return result


def import_rows(b, args, preview):
    try:
        rows = parse_actuals(args["csv"], args.get("mapping", {}))
    except (ValueError, ArithmeticError, TypeError, csv.Error) as exc:
        frappe.throw("Invalid import. " + frappe.utils.escape_html(str(exc)))
    locked = closed(b)
    prior = {}
    for r in find(ACT, b):
        prior.setdefault(r.record_key, data(r))
    status = {}
    start = current(b)["model"]["start"]
    for p, v in rows.items():
        if p < start:
            frappe.throw("Actual precedes the plan start")
        status[p] = (
            "New" if p not in prior else "Duplicate" if prior[p] == v else "Replace"
        )
        if p in locked and status[p] != "Duplicate":
            frappe.throw("Reopen the period first")
    if preview:
        return dict(
            rows=rows,
            status=status,
            totals={
                k: str(sum(engine.number(v[k]) for v in rows.values()))
                for k in next(iter(rows.values()))
            },
        )
    if "Replace" in status.values() and not args.get("replace"):
        frappe.throw("Confirm replacements")
    batch = record(
        "Actuals Import",
        b,
        args.get("source", "Manual"),
        dict(
            rows=rows,
            status=status,
            source_details=args.get("source_details") or {},
        ),
    )
    for p, v in rows.items():
        if status[p] != "Duplicate":
            record(ACT, b, p, v, ref=batch.name)
    return status


def request(b, a):
    snap = current(b)
    kind = a["kind"]
    key = a["period"]
    periods = closed(b)
    model = snap["model"]
    if kind == "Budget":
        if int(key[-2:]) != int(model["fiscal"]):
            frappe.throw("Choose the first fiscal month")
        rows = [
            x
            for x in snap["result"]["months"]
            if key <= x["period"] < engine.month(key, 12) and x["kind"] == "Forecast"
        ]
        if len(rows) != 12:
            frappe.throw("A full future fiscal year is required")
        if find(BUD, b, record_key=key, stage="Approved"):
            frappe.throw("Budget already frozen")
        return record(
            BUD, b, key, dict(months=rows, kind=kind), "Pending", b.active_revision
        )
    if kind == "Close":
        if key != engine.month(model["start"], len(periods)):
            frappe.throw("Close the next open month")
        entries = find(ACT, b, record_key=key)
        if not entries:
            frappe.throw("Record actuals first")
        payload = dict(
            kind=kind, actual=entries[0].name, inputs=data(entries[0]), model=model
        )
    elif kind == "Reopen":
        if key != max(periods, default=None) or not a.get("reason"):
            frappe.throw("Reopen latest closed month with a reason")
        payload = dict(kind=kind, reason=a["reason"])
    else:
        frappe.throw("Unknown request")
    return record(PER, b, key, payload, "Pending", b.active_revision)


def approve(b, dt, name):
    if dt not in (BUD, PER):
        frappe.throw("Invalid request")
    doc = get(dt, b, name)
    if doc.stage != "Pending" or doc.reference_id != b.active_revision:
        frappe.throw("Outdated request")
    if b.independent and doc.author_id == frappe.session.user:
        frappe.throw("Another approver is required")
    if not b.independent and role(b) != "Owner":
        frappe.throw("Owner approval required")
    payload = data(doc)
    p = doc.record_key
    payload["approved_by"] = frappe.session.user
    if dt == BUD:
        if find(BUD, b, record_key=p, stage="Approved"):
            frappe.throw("Budget already frozen")
        doc.stage = "Approved"
    else:
        snap = current(b)
        if payload["kind"] == "Close":
            if find(ACT, b, record_key=p)[0].name != payload["actual"]:
                frappe.throw("Actuals changed")
            doc.stage = "Closed"
        else:
            doc.stage = "Reopened"
        doc.payload = pack(payload)
        doc.save(ignore_permissions=True)
        result = compute(b, snap["model"])
        if doc.stage == "Closed":
            row = next(r for r in result["months"] if r["period"] == p)
            payload["comparison"] = comparison(b, p, row, snap["result"]["months"])
            record(
                "Planning Review",
                b,
                p,
                dict(
                    cadence="Monthly",
                    comparison=payload["comparison"],
                    prior=b.active_revision,
                ),
                "Open",
                doc.name,
            )
        else:
            for review in find("Planning Review", b, record_key=p):
                frappe.db.set_value("Planning Review", review.name, "stage", "Revisit")
        save_revision(b, snap["model"], payload["kind"] + " " + p)
    doc.payload = pack(payload)
    doc.save(ignore_permissions=True)


def predict_job(business_id, user, revision):
    frappe.set_user(user)
    b = access(business_id, ["Owner", "Planner"])
    if b.active_revision != revision:
        return
    values = {p: entry["inputs"]["revenue"] for p, entry in closed(b).items()}
    result = engine.predict_series(
        values,
        frappe.conf.business_plans_prophet_python,
        int(current(b)["model"]["horizon"]),
    )
    b = access(business_id, ["Owner", "Planner"], True)
    if b.active_revision == revision:
        record("Predictive Forecast", b, "Revenue", result, "Suggested", revision)


@frappe.whitelist(methods=["POST"])
def change(business_id, action, arguments):
    a = frappe.parse_json(arguments)
    allowed = {
        "members": ["Owner"],
        "approve": ["Owner", "Approver"],
        "publish": ["Owner"],
        "review": ["Owner", "Planner", "Reviewer"],
        "complete": ["Owner", "Planner", "Reviewer"],
        "reject": ["Owner", "Approver"],
    }
    b = access(business_id, allowed.get(action, ["Owner", "Planner"]), True)
    if b.active_revision != a.get("active"):
        frappe.throw("Forecast changed. Reload Planning Desk.")
    if action == "members":
        if (
            b.independent
            and not a.get("independent")
            and any(find(dt, b, stage="Pending") for dt in (PER, BUD))
        ):
            frappe.throw("Resolve outstanding approvals before changing approval mode")
        members = a["members"]
        if len({x["account"] for x in members}) != len(members):
            frappe.throw("Duplicate member")
        for m in members:
            if m["responsibility"] not in ROLES[1:] or m["account"] in (
                "Guest",
                b.principal,
            ):
                frappe.throw("Invalid member")
        if a.get("independent") and not any(
            m["responsibility"] == "Approver" for m in members
        ):
            frappe.throw("Assign an approver first")
        b.set(
            "members",
            [
                dict(account=m["account"], responsibility=m["responsibility"])
                for m in members
            ],
        )
        b.independent = int(bool(a.get("independent")))
        b.save(ignore_permissions=True)
    elif action in ("save", "scenario", "promote"):
        snap = current(b)
        model = (
            data(get(REV, b, a["revision"]))["model"]
            if action == "promote"
            else a["model"]
        )
        if action == "promote" and closed(b):
            model["opening"] = snap["model"]["opening"]
        if any(
            str(model[k]) != str(snap["model"][k])
            for k in ("currency", "fiscal", "start")
        ):
            frappe.throw("Keep the original calendar and currency")
        if action == "scenario" and (not a.get("label") or a["label"] == "Base"):
            frappe.throw("Choose a scenario name")
        if not a.get("reason"):
            frappe.throw("Describe the change")
        return save_revision(
            b,
            model,
            a["reason"],
            a["label"] if action == "scenario" else "Base",
            action != "scenario",
        )
    elif action == "publish":
        rev = get(REV, b, a["revision"])
        if rev.stage != "Published":
            rev.stage = "Published"
            rev.save(ignore_permissions=True)
        b.approved_revision = rev.name
        b.save(ignore_permissions=True)
    elif action in ("preview", "import"):
        return import_rows(b, a, action == "preview")
    elif action == "request":
        req = request(b, a)
        if not b.independent and role(b) == "Owner":
            approve(b, req.doctype, req.name)
        return req.name
    elif action == "approve":
        approve(b, a["doctype"], a["id"])
    elif action == "reject":
        if a["doctype"] not in (PER, BUD):
            frappe.throw("Unknown request")
        doc = get(a["doctype"], b, a["id"])
        if doc.stage != "Pending":
            frappe.throw("Not pending")
        doc.stage = "Rejected"
        doc.save(ignore_permissions=True)
    elif action == "review":
        dt = a["type"]
        if dt not in (
            "Planning Review",
            "Planning Action",
            "Business Milestone",
            "Planning KPI",
        ):
            frappe.throw("Unknown item")
        if a["owner"] not in [b.principal] + [m.account for m in b.members]:
            frappe.throw("Assign to a business member")
        record(
            dt,
            b,
            a["label"],
            dict(
                owner=a["owner"],
                due=date.fromisoformat(a["due"]),
                cadence=a["cadence"],
                decision=a["decision"],
                target=a.get("target"),
                actual=a.get("actual"),
                period=a.get("period"),
            ),
            "Open",
            b.active_revision,
        )
    elif action == "complete":
        if a["type"] not in (
            "Planning Review",
            "Planning Action",
            "Business Milestone",
            "Planning KPI",
        ):
            frappe.throw("Unknown item")
        doc = get(a["type"], b, a["id"])
        doc.stage = "Done"
        doc.payload = pack(
            dict(
                data(doc), resolution=a["resolution"], completed_by=frappe.session.user
            )
        )
        doc.save(ignore_permissions=True)
    elif action == "predict":
        if len(closed(b)) < 12:
            frappe.throw("Close at least twelve months first")
        if not frappe.conf.get("business_plans_prophet_python"):
            frappe.throw("Configure the isolated Prophet environment first")
        frappe.enqueue(
            "business_plans.planning.predict_job",
            business_id=b.name,
            user=frappe.session.user,
            revision=b.active_revision,
            queue="long",
            enqueue_after_commit=True,
        )
    elif action == "accept":
        pred = get("Predictive Forecast", b, a["id"])
        if pred.reference_id != b.active_revision:
            frappe.throw("Generate a current prediction")
        model = current(b)["model"]
        model["predictions"] = {
            r["period"]: max(0, r["amount"]) for r in data(pred)["suggestions"]
        }
        save_revision(b, model, "Accepted revenue prediction " + pred.name)
    else:
        frappe.throw("Unsupported action")


@frappe.whitelist(methods=["POST"])
def advisor(business_id, feature, question, include_finance=0, fields=""):
    from .catalog import ADVISORS
    from .service import invoke

    b = access(business_id, ["Owner"])
    if feature not in ADVISORS:
        frappe.throw("Unknown prompt")
    plan = frappe.get_doc("Business Plan", b.plan_id)
    plan.check_permission("read")
    extra = {}
    if int(include_finance):
        state = view(b.name)
        extra = dict(
            summary=state["result"]["summary"],
            assumptions=state["model"]["lines"] if feature == "Assumptions" else [],
            scenarios=state["scenarios"],
            latest=state["decisions"].get(max(state["closed"], default=""), {}),
        )
    return invoke(
        feature,
        frappe._dict(selected_context=fields, extra_instructions=question),
        plan,
        extra,
    )


@frappe.whitelist()
def advisor_data_disclosure(business_id, feature, include_finance=0, fields=""):
    from .catalog import ADVISORS
    from .service import disclosure_info

    access(business_id, ["Owner"])
    if feature not in ADVISORS:
        frappe.throw("Unknown prompt")
    template = frappe.get_doc(config.TEMPLATE, feature)
    selected = {item.strip() for item in (fields or "").split(",") if item.strip()}
    permitted = {
        item.strip() for item in (template.permitted_context or "").split(",")
    }
    return disclosure_info(
        feature,
        selected & permitted & set(config.CONTEXT),
        include_finance=bool(int(include_finance)),
    )


@frappe.whitelist(methods=["POST"])
def connect_deck(name, business_id, revision, metric, period, modified):
    from .service import pitch

    deck, plan = pitch("Business Pitch Deck", name)
    b = access(business_id, ["Owner"])
    rev = get(REV, b, revision)
    if (
        rev.stage != "Published"
        or b.plan_id != plan.name
        or str(deck.modified) != modified
    ):
        frappe.throw("Select a published revision of this plan and reload the deck")
    deck_rows(rev, metric, period)
    if deck.finance_metric and deck.finance_metric != metric:
        for slide in deck.slides:
            if slide.chart_metric == deck.finance_metric:
                slide.chart_metric = metric
                if slide.title == deck.finance_metric.replace("_", " ").title():
                    slide.title = metric.replace("_", " ").title()
    deck.flags.internal = True
    deck.finance_revision = revision
    deck.finance_metric = metric
    deck.finance_period = period
    deck.flags.refresh_source = True
    if not any(s.chart_metric == metric for s in deck.slides):
        deck.append(
            "slides", dict(title=metric.replace("_", " ").title(), chart_metric=metric)
        )
    deck.save()


def deck_rows(rev, metric, period):
    snap = data(rev)
    if metric not in (
        "revenue",
        "net_income",
        "gross_profit",
        "cash",
        "operating_profit",
        "gap",
        "debt",
        "expenses",
    ):
        frappe.throw("Select a financial metric")
    rows = [
        dict(
            metric=metric,
            period=r["period"],
            kind=r["kind"],
            currency=snap["model"]["currency"],
            amount=float(r[metric]),
        )
        for r in snap["result"]["months"]
        if r["period"] >= period
    ][:8]
    if not rows or rows[0]["period"] != period:
        frappe.throw("Select an included month")
    return rows


@frappe.whitelist()
def available_charts(name):
    from .service import pitch

    deck, plan = pitch("Business Pitch Deck", name)
    bid = frappe.db.get_value(BUS, {"plan_id": plan.name}, "name")
    b = access(bid, ["Owner"])
    return dict(
        business_id=bid,
        items=[
            dict(
                id=r.name,
                label=r.record_key,
                first=data(r)["result"]["months"][0]["period"],
            )
            for r in find(REV, b, stage="Published")
        ],
    )


def rolling(result):
    """Rebase to today's opening while preserving the dated monthly forecast."""
    start = next(r for r in result["months"] if r["kind"] == "Forecast")
    today = frappe.utils.today()
    if start["period"] <= today[:7] <= result["months"][-1]["period"]:
        first = start["period"] + "-01"
        opening = engine.number(start["opening_cash"]) + sum(
            engine.number(x["amount"])
            for x in result["events"]
            if first <= x["date"] < today
        )
        result["weeks"] = json.loads(
            pack(
                engine.schedule_cashflows(
                    result["events"], today, opening, start["reserve"]
                )
            )
        )
    return result
