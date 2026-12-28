"""Verify the optional ERPNext integration stays hidden on Frappe-only sites."""

import frappe

frappe.init(site="plain.local")
frappe.connect()
from business_plans import planning

assert "erpnext" not in frappe.get_installed_apps()
assert not planning.catalog()["erpnext_available"]
assert planning.project_options("unused") == {
    "available": False,
    "items": [],
    "active_revision": None,
    "company_required": False,
}
frappe.db.rollback()
print("Frappe-only optional integration passed")
