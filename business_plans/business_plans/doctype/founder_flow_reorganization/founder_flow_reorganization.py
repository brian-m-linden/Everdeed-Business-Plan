import frappe
from frappe.model.document import Document


class FounderFlowReorganization(Document):
    def on_trash(self):
        frappe.throw("Founder flow reorganization history cannot be deleted")
