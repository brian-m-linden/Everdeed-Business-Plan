"""Import posted ERPNext General Ledger activity as planning actuals."""

import hashlib
import json
from calendar import monthrange
from decimal import Decimal, ROUND_HALF_UP

import frappe

from . import planning
import business_plans_finance as engine

REQUIRED_FLOWS = ("revenue", "direct", "expenses", "payroll")
FLOWS = tuple(engine.FLOWS)
_CREDIT_FLOWS = {"revenue", "contribution", "draw", "credit_draw", "proceeds"}
MAX_GL_ENTRIES = 50000
PREVIEW_TTL = 900


def _money(value, currency):
    precision = engine.CURRENCY_PRECISION[currency]
    return Decimal(value).quantize(Decimal(1).scaleb(-precision), ROUND_HALF_UP)


def installed():
    return "erpnext" in frappe.get_installed_apps() and frappe.db.exists(
        "DocType", "GL Entry"
    )


def _settings(business):
    rows = frappe.get_all(
        "Planning Settings", filters={"business_id": business.name}, limit=1
    )
    return frappe.get_doc("Planning Settings", rows[0].name) if rows else None


def _saved_mapping(business):
    settings = _settings(business)
    return (
        json.loads(settings.payload or "{}").get("erpnext_accounting") or {}
        if settings
        else {}
    )


def _company_rows():
    if not frappe.has_permission("Company", "read"):
        frappe.throw("You need ERPNext Company read permission", frappe.PermissionError)
    return frappe.get_list(
        "Company",
        fields=["name", "company_name", "default_currency"],
        order_by="company_name asc",
        limit_page_length=500,
    )


def companies(business_id):
    planning.access(business_id, ["Owner", "Planner"])
    if not installed():
        return {"available": False, "companies": []}
    return {"available": True, "companies": _company_rows()}


def account_options(business_id, company):
    business = planning.access(business_id, ["Owner", "Planner"])
    if not installed():
        frappe.throw("ERPNext accounting is not installed on this site")
    if not frappe.has_permission("GL Entry", "read"):
        frappe.throw("You need General Ledger read permission", frappe.PermissionError)
    selected = next((x for x in _company_rows() if x.name == company), None)
    if not selected:
        frappe.throw("Select a Company you can access", frappe.PermissionError)
    model = planning.current(business)["model"]
    if selected.default_currency != model["currency"]:
        frappe.throw(
            "The ERPNext Company currency must match the planning business currency"
        )
    accounts = frappe.get_list(
        "Account",
        filters={"company": company, "is_group": 0, "disabled": 0},
        fields=["name", "account_name", "root_type", "account_type"],
        order_by="lft asc",
        limit_page_length=5000,
    )
    saved = _saved_mapping(business)
    mappings = saved.get("mappings", {}) if saved.get("company") == company else {}
    return {
        "company": selected,
        "accounts": accounts,
        "mappings": mappings,
        "auto_sync": bool(saved.get("auto_sync"))
        if saved.get("company") == company
        else False,
        "auto_sync_conflicts": saved.get("auto_sync_conflicts", [])
        if saved.get("company") == company
        else [],
        "auto_sync_last_checked": saved.get("auto_sync_last_checked")
        if saved.get("company") == company
        else None,
        "auto_sync_authorization_required": bool(saved.get("auto_sync_authorization_required"))
        if saved.get("company") == company
        else False,
    }


def _validate_mapping(company, mapping):
    if not isinstance(mapping, dict):
        frappe.throw("Account mappings must be an object")
    available = set(
        frappe.get_list(
            "Account",
            filters={"company": company, "is_group": 0, "disabled": 0},
            pluck="name",
            limit_page_length=5000,
        )
    )
    if not mapping or any(account not in available for account in mapping):
        frappe.throw("Map only active ledger accounts from the selected Company")
    if any(flow not in FLOWS and flow != "ignore" for flow in mapping.values()):
        frappe.throw("Map accounts to a planning flow or ignore")
    missing = set(REQUIRED_FLOWS) - set(mapping.values())
    if missing:
        frappe.throw("Map at least one account to each required flow: " + ", ".join(sorted(missing)))
    return {account: flow for account, flow in mapping.items() if flow != "ignore"}


def _period(value):
    try:
        result = engine.month(value)
    except (TypeError, ValueError, IndexError):
        frappe.throw("Use a month in YYYY-MM format")
    if result != value:
        frappe.throw("Use a month in YYYY-MM format")
    return result


def _collect(business, company, from_period, to_period, mapping):
    if not installed():
        frappe.throw("ERPNext accounting is not installed on this site")
    if not frappe.has_permission("GL Entry", "read"):
        frappe.throw("You need General Ledger read permission", frappe.PermissionError)
    from_period, to_period = _period(from_period), _period(to_period)
    if from_period < planning.current(business)["model"]["start"]:
        frappe.throw("Actuals cannot precede the plan start")
    if to_period < from_period:
        frappe.throw("End month must be on or after start month")
    month_count = (int(to_period[:4]) - int(from_period[:4])) * 12 + int(
        to_period[5:]
    ) - int(from_period[5])
    if month_count >= 120:
        frappe.throw("Choose a range shorter than 120 months")
    last_closed_month = engine.month(frappe.utils.today()[:7], -1)
    if to_period > last_closed_month:
        frappe.throw("Sync only complete months; the current month is still open")
    selected = next((x for x in _company_rows() if x.name == company), None)
    if not selected:
        frappe.throw("Select a Company you can access", frappe.PermissionError)
    if selected.default_currency != planning.current(business)["model"]["currency"]:
        frappe.throw(
            "The ERPNext Company currency must match the planning business currency"
        )
    account_flows = _validate_mapping(company, mapping)
    start = from_period + "-01"
    last_day = monthrange(int(to_period[:4]), int(to_period[5:]))[1]
    end = to_period + f"-{last_day:02}"
    filters = {
        "company": company,
        "posting_date": ["between", [start, end]],
        "is_cancelled": 0,
        "account": ["in", list(account_flows)],
    }
    fields = [
        "name",
        "posting_date",
        "account",
        "debit",
        "credit",
        "voucher_type",
        "voucher_no",
    ]
    entries, offset = [], 0
    while True:
        page = frappe.get_list(
            "GL Entry",
            filters=filters,
            fields=fields,
            order_by="posting_date asc, name asc",
            limit_start=offset,
            limit_page_length=5000,
        )
        if not page:
            break
        entries.extend(page)
        if len(entries) > MAX_GL_ENTRIES:
            frappe.throw(
                "This range contains more than 50,000 ledger rows; sync a shorter range"
            )
        offset += len(page)
    totals = {}
    digest_rows = []
    vouchers = set()
    for row in entries:
        month = str(row.posting_date)[:7]
        values = totals.setdefault(month, {flow: Decimal(0) for flow in FLOWS})
        flow = account_flows[row.account]
        debit, credit = Decimal(str(row.debit or 0)), Decimal(str(row.credit or 0))
        values[flow] += credit - debit if flow in _CREDIT_FLOWS else debit - credit
        vouchers.add((row.voucher_type or "", row.voucher_no or ""))
        digest_rows.append((row.name, month, row.account, str(debit), str(credit)))
    rows = {}
    for index in range(month_count + 1):
        period = engine.month(from_period, index)
        values = totals.get(period, {flow: Decimal(0) for flow in FLOWS})
        if any(value < 0 for value in values.values()):
            frappe.throw(
                f"{period} contains a net credit in an expense flow or net debit in revenue. "
                "Review contra accounts and correct the account mappings before syncing."
            )
        rows[period] = {
            flow: str(_money(values[flow], selected.default_currency))
            for flow in account_flows.values()
        }
    source = {
        "system": "ERPNext General Ledger",
        "company": company,
        "currency": selected.default_currency,
        "from_period": from_period,
        "to_period": to_period,
        "ledger_rows": len(entries),
        "vouchers": len(vouchers),
        "mapping": account_flows,
        "ledger_digest": hashlib.sha256(
            json.dumps(digest_rows, separators=(",", ":")).encode()
        ).hexdigest(),
    }
    return rows, source


def _csv(rows):
    included = [flow for flow in FLOWS if any(flow in values for values in rows.values())]
    lines = [",".join(("period", *included))]
    for period, values in rows.items():
        lines.append(",".join([period] + [values.get(key, "0") for key in included]))
    return "\n".join(lines)


def preview(business_id, company, from_period, to_period, mapping, auto_sync=0):
    business = planning.access(business_id, ["Owner", "Planner"])
    if isinstance(mapping, str):
        mapping = frappe.parse_json(mapping)
    rows, source = _collect(business, company, from_period, to_period, mapping)
    result = planning.import_rows(
        business,
        {"csv": _csv(rows), "source": "ERPNext · " + company},
        True,
    )
    token = frappe.generate_hash(length=32)
    cache_key = f"business-plans-erpnext-actuals:{business.name}:{frappe.session.user}:{token}"
    frappe.cache.set_value(
        cache_key,
        {
            "rows": rows,
            "source": source,
            "mapping": mapping,
            "company": company,
            "auto_sync": bool(int(auto_sync)),
        },
        expires_in_sec=PREVIEW_TTL,
    )
    return {**result, "source": source, "token": token, "expires_in": PREVIEW_TTL}


def sync(business_id, token, replace=0):
    business = planning.access(business_id, ["Owner", "Planner"], True)
    if not isinstance(token, str) or len(token) != 32:
        frappe.throw("Run a new ERPNext preview before importing")
    cache_key = f"business-plans-erpnext-actuals:{business.name}:{frappe.session.user}:{token}"
    snapshot = frappe.cache.get_value(cache_key)
    if not isinstance(snapshot, dict):
        frappe.throw("ERPNext preview expired; preview the ledger again")
    rows, source = _collect(
        business,
        snapshot["company"],
        snapshot["source"]["from_period"],
        snapshot["source"]["to_period"],
        snapshot["mapping"],
    )
    if rows != snapshot["rows"] or source["ledger_digest"] != snapshot["source"]["ledger_digest"]:
        frappe.throw("The ERPNext ledger changed after preview. Preview it again before syncing.")
    result = planning.import_rows(
        business,
        {
            "csv": _csv(rows),
            "source": "ERPNext · " + snapshot["company"],
            "source_details": source,
            "replace": int(bool(int(replace))),
        },
        False,
    )
    settings = _settings(business)
    if settings:
        payload = json.loads(settings.payload or "{}")
        prior = payload.get("erpnext_accounting") or {}
        last_checked = snapshot["source"]["to_period"]
        if prior.get("company") == snapshot["company"]:
            last_checked = max(
                last_checked, prior.get("auto_sync_last_checked") or last_checked
            )
            resolved = set(rows)
            conflicts = [
                period
                for period in prior.get("auto_sync_conflicts", [])
                if period not in resolved
            ]
        else:
            conflicts = []
        payload["erpnext_accounting"] = {
            "company": snapshot["company"],
            "mappings": snapshot["mapping"],
            "auto_sync": snapshot["auto_sync"],
            "authorized_by": frappe.session.user,
            "auto_sync_last_checked": last_checked,
            "auto_sync_conflicts": conflicts,
        }
        settings.payload = json.dumps(payload, ensure_ascii=False)
        settings.save(ignore_permissions=True)
    frappe.cache.delete_value(cache_key)
    return {"status": result, "source": source}


def scheduled_sync():
    """Reconcile new and previously imported periods without replacing actuals."""
    if not installed():
        return 0
    from_periods = frappe.get_all(
        "Planning Settings", fields=["name", "business_id", "payload"]
    )
    latest = engine.month(frappe.utils.today()[:7], -1)
    processed = 0
    session_user = frappe.session.user
    for row in from_periods:
        try:
            payload = json.loads(row.payload or "{}")
            saved = payload.get("erpnext_accounting") or {}
            if not saved.get("auto_sync") or not saved.get("company"):
                continue
            authorized_by = saved.get("authorized_by")
            if not authorized_by:
                saved["auto_sync_authorization_required"] = True
                payload["erpnext_accounting"] = saved
                settings = frappe.get_doc("Planning Settings", row.name)
                settings.payload = json.dumps(payload, ensure_ascii=False)
                settings.save(ignore_permissions=True)
                continue
            frappe.set_user(authorized_by)
            business = frappe.get_doc(planning.BUS, row.business_id)
            if planning.role(business, authorized_by) not in ("Owner", "Planner"):
                saved["auto_sync_authorization_required"] = True
                payload["erpnext_accounting"] = saved
                settings = frappe.get_doc("Planning Settings", row.name)
                settings.payload = json.dumps(payload, ensure_ascii=False)
                settings.save(ignore_permissions=True)
                continue
            if not frappe.has_permission("GL Entry", "read", user=authorized_by):
                saved["auto_sync_authorization_required"] = True
                payload["erpnext_accounting"] = saved
                settings = frappe.get_doc("Planning Settings", row.name)
                settings.payload = json.dumps(payload, ensure_ascii=False)
                settings.save(ignore_permissions=True)
                continue
            if not any(company.name == saved["company"] for company in _company_rows()):
                saved["auto_sync_authorization_required"] = True
                payload["erpnext_accounting"] = saved
                settings = frappe.get_doc("Planning Settings", row.name)
                settings.payload = json.dumps(payload, ensure_ascii=False)
                settings.save(ignore_permissions=True)
                continue
            model_start = planning.current(business)["model"]["start"]
            if model_start > latest:
                continue
            cursor = model_start
            conflicts = set(saved.get("auto_sync_conflicts") or [])
            imported = {}
            for actual in planning.find(planning.ACT, business):
                imported.setdefault(actual.record_key, (planning.data(actual), actual))
            erpnext_periods = set()
            for period, (_, actual) in imported.items():
                if not actual.reference_id:
                    continue
                try:
                    batch = planning.get("Actuals Import", business, actual.reference_id)
                    details = planning.data(batch).get("source_details") or {}
                    if details.get("system") == "ERPNext General Ledger" and details.get("company") == saved["company"]:
                        erpnext_periods.add(period)
                except Exception:
                    continue
            while cursor <= latest:
                to_period = min(engine.month(cursor, 11), latest)
                rows, source = _collect(
                    business,
                    saved["company"],
                    cursor,
                    to_period,
                    saved["mappings"],
                )
                new_rows = {}
                for period, values in rows.items():
                    prior = imported.get(period)
                    if not prior:
                        new_rows[period] = values
                    elif period in erpnext_periods and prior[0] != values:
                        conflicts.add(period)
                if new_rows:
                    source["automatic"] = True
                    source["conflicts_not_replaced"] = sorted(conflicts)
                    planning.import_rows(
                        business,
                        {
                            "csv": _csv(new_rows),
                            "source": "ERPNext · " + saved["company"] + " · Scheduled",
                            "source_details": source,
                        },
                        False,
                    )
                saved["auto_sync_last_checked"] = to_period
                saved["auto_sync_conflicts"] = sorted(conflicts)[-24:]
                saved["auto_sync_authorization_required"] = False
                cursor = engine.month(to_period, 1)
                processed += len(new_rows)
            payload["erpnext_accounting"] = saved
            settings = frappe.get_doc("Planning Settings", row.name)
            settings.payload = json.dumps(payload, ensure_ascii=False)
            settings.save(ignore_permissions=True)
        except Exception:
            frappe.log_error(
                frappe.get_traceback(),
                "Business Plans ERPNext actuals sync failed for " + row.business_id,
            )
        finally:
            frappe.set_user(session_user)
    return processed
