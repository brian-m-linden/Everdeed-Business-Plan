import frappe

frappe.init(site="studio.local")
frappe.connect()
from business_plans import service

for user in ["alice@example.com", "bob@example.com"]:
    frappe.get_doc(
        dict(
            doctype="User",
            email=user,
            first_name=user.split("@")[0],
            send_welcome_email=0,
            roles=[dict(role="Pitch Author")],
        )
    ).insert()
frappe.set_user("alice@example.com")
plan = frappe.get_doc(
    dict(doctype="Business Plan", plan_title="Example", business_name="Harbour")
).insert()
deck = frappe.get_doc(
    dict(doctype="Business Pitch Deck", pitch_title="Test", business_plan=plan.name)
).insert()
assert not service.status(deck.doctype, deck.name)["stale"]
frappe.set_user("bob@example.com")
assert not frappe.get_list("Business Pitch Deck")
assert not frappe.has_permission("Business Pitch Deck", "read", deck)
assert not frappe.has_permission("Business Plan", "read", plan)
assert not frappe.has_permission("AI Provider Connection", "read")
frappe.db.rollback()
print("Author permissions passed")
