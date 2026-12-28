from frappe.model.document import Document


class BusinessPlan(Document):
    def after_insert(self):
        if not self.flags.wizard:
            from business_plans.planning import business

            business(self)

    def on_trash(self):
        import frappe

        linked = frappe.db.get_value(
            "Planning Business",
            {"plan_id": self.name},
            ["name", "active_revision"],
            as_dict=True,
        )
        if linked and linked.active_revision:
            frappe.throw(
                "Archive plans with financial history instead of deleting them."
            )
        if linked:
            frappe.db.delete("Planning Settings", {"business_id": linked.name})
            frappe.delete_doc("Planning Business", linked.name, ignore_permissions=True)
