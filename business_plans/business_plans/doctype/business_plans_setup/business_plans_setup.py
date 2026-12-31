import frappe
from frappe.model.document import Document


class BusinessPlansSetup(Document):
    def validate(self):
        if not self.flags.get("setup_service"):
            frappe.throw("Update setup through the guided Business Plans wizard", frappe.PermissionError)
        if self.user != frappe.session.user:
            frappe.throw("Setup progress belongs to another user", frappe.PermissionError)
