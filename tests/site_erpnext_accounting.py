"""ERPNext v16 General Ledger to planning actuals integration check."""

from unittest.mock import patch
import json

import frappe

frappe.init(site="erp.local")
frappe.connect()
from business_plans import erpnext_accounting, planning

assert "erpnext" in frappe.get_installed_apps()
business_id = planning.create(
    frappe.as_json(
        dict(
            name="ERPNext Accounting Sync Test",
            option="Blank Lean",
            start="2025-01",
            currency="CAD",
            fiscal=1,
            stage="Startup",
            jurisdiction="Neutral",
            illustrative=False,
        )
    ),
    preview=0,
)
accounts = ["Sales - EAS", "COGS - EAS", "Rent - EAS", "Wages - EAS", "Equipment - EAS"]
mapping = {
    accounts[0]: "revenue",
    accounts[1]: "direct",
    accounts[2]: "expenses",
    accounts[3]: "payroll",
    accounts[4]: "capex",
}
entries = [
    frappe._dict(name="GL-1", posting_date="2025-01-10", account=accounts[0], debit=0, credit=5000, voucher_type="Sales Invoice", voucher_no="SINV-1"),
    frappe._dict(name="GL-2", posting_date="2025-01-11", account=accounts[1], debit=700, credit=0, voucher_type="Purchase Invoice", voucher_no="PINV-1"),
    frappe._dict(name="GL-3", posting_date="2025-01-12", account=accounts[2], debit=1200, credit=0, voucher_type="Journal Entry", voucher_no="JV-1"),
    frappe._dict(name="GL-4", posting_date="2025-01-13", account=accounts[3], debit=800, credit=0, voucher_type="Journal Entry", voucher_no="JV-2"),
    frappe._dict(name="GL-5", posting_date="2025-01-14", account=accounts[4], debit=250, credit=0, voucher_type="Purchase Invoice", voucher_no="PINV-2"),
]
company = frappe._dict(name="ERPNext Accounting Test Co", default_currency="CAD")

real_get_list = frappe.get_list


def list_side_effect(doctype, *args, **kwargs):
    if doctype == "Account":
        return accounts
    if doctype == "GL Entry":
        return entries if kwargs.get("limit_start", 0) == 0 else []
    return real_get_list(doctype, *args, **kwargs)


with (
    patch.object(erpnext_accounting, "_company_rows", return_value=[company]),
    patch.object(frappe, "has_permission", return_value=True),
    patch.object(frappe, "get_list", side_effect=list_side_effect),
):
    preview = erpnext_accounting.preview(
        business_id, company.name, "2025-01", "2025-02", mapping, auto_sync=1
    )
    assert preview["rows"]["2025-01"] == {
        "revenue": "5000.00",
        "direct": "700.00",
        "expenses": "1200.00",
        "payroll": "800.00",
        "capex": "250.00",
    }
    assert preview["rows"]["2025-02"]["revenue"] == "0.00"
    assert preview["source"]["ledger_rows"] == 5
    assert preview["source"]["vouchers"] == 5
    assert preview["status"]["2025-01"] == "New"
    result = erpnext_accounting.sync(business_id, preview["token"])
    assert result["status"]["2025-01"] == "New"
    saved = frappe.get_doc(
        "Planning Settings", {"business_id": planning.access(business_id).name}
    )
    assert json.loads(saved.payload)["erpnext_accounting"]["auto_sync"]
    payload = json.loads(saved.payload)
    payload["erpnext_accounting"]["auto_sync_last_checked"] = "2024-12"
    saved.payload = json.dumps(payload)
    saved.save(ignore_permissions=True)
    entries[0].credit = 5100
    entries.append(
        frappe._dict(name="GL-6", posting_date="2025-03-08", account=accounts[0], debit=0, credit=6500, voucher_type="Sales Invoice", voucher_no="SINV-2")
    )
    with patch.object(frappe.utils, "today", return_value="2025-04-15"):
        scheduled = erpnext_accounting.scheduled_sync()
    assert scheduled >= 1
    assert len(
        planning.find(planning.ACT, planning.access(business_id), record_key="2025-01")
    ) == 1
    assert planning.find(planning.ACT, planning.access(business_id), record_key="2025-03")
    saved.reload()
    assert json.loads(saved.payload)["erpnext_accounting"]["auto_sync_conflicts"] == [
        "2025-01"
    ]
    repeated = erpnext_accounting.preview(
        business_id, company.name, "2025-01", "2025-02", mapping, auto_sync=1
    )
    assert repeated["status"]["2025-01"] == "Replace"
    january_revisions = len(
        planning.find(planning.ACT, planning.access(business_id), record_key="2025-01")
    )
    assert erpnext_accounting.sync(business_id, repeated["token"], replace=1)["status"][
        "2025-01"
    ] == "Replace"
    assert len(
        planning.find(planning.ACT, planning.access(business_id), record_key="2025-01")
    ) == january_revisions + 1
    saved.reload()
    assert not json.loads(saved.payload)["erpnext_accounting"]["auto_sync_conflicts"]
    repeated = erpnext_accounting.preview(
        business_id, company.name, "2025-01", "2025-02", mapping, auto_sync=1
    )
    assert repeated["status"]["2025-01"] == "Duplicate"
    january_revisions = len(
        planning.find(planning.ACT, planning.access(business_id), record_key="2025-01")
    )
    erpnext_accounting.sync(business_id, repeated["token"], replace=1)
    assert len(
        planning.find(planning.ACT, planning.access(business_id), record_key="2025-01")
    ) == january_revisions
    stale = erpnext_accounting.preview(
        business_id, company.name, "2025-01", "2025-02", mapping, auto_sync=1
    )
    entries[0].credit = 5200
    try:
        erpnext_accounting.sync(business_id, stale["token"])
    except frappe.ValidationError:
        pass
    else:
        raise AssertionError("Sync accepted a changed ledger after preview")

frappe.db.rollback()
print("ERPNext General Ledger actuals sync passed")
