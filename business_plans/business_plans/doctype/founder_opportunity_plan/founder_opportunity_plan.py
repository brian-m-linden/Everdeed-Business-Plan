import frappe
from frappe.model.document import Document


class FounderOpportunityPlan(Document):
    def validate(self):
        old = self.get_doc_before_save()
        if old and (self.validation != old.validation or self.business_id != old.business_id or self.founder_id != old.founder_id):
            frappe.throw("Founder opportunity plans cannot be moved between founders or opportunities")

    def on_trash(self):
        frappe.throw("Founder opportunity plans are preserved with their opportunity")
