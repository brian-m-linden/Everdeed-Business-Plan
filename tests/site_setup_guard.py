"""Ensure the Desk can open safely while the setup DocType awaits migration."""

from unittest.mock import patch

import frappe

frappe.init(site="plain.local")
frappe.connect()

from business_plans import planning

with patch.object(frappe.db, "table_exists", return_value=False):
    state = planning.setup_state()
    assert state["required"] and not state["available"]
    assert state["status"] == "Setup tables need migration"

frappe.db.rollback()
print("Setup migration guard passed")
