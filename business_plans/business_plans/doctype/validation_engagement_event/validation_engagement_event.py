import frappe
from frappe.model.document import Document


class ValidationEngagementEvent(Document):
    def before_save(self):
        if self.get_doc_before_save():
            frappe.throw("Founder engagement history is append-only")

    def on_trash(self):
        frappe.throw("Founder engagement history cannot be deleted")
