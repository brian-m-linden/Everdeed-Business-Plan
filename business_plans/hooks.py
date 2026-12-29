app_name = "business_plans"
app_title = "Business Plans"
app_publisher = "Brian Linden"
app_description = (
    "Create business plans, pitch decks and private rehearsals in Frappe Desk."
)
app_email = ""
app_license = ""

after_install = "business_plans.planning.setup"
after_migrate = "business_plans.planning.setup"
scheduler_events = {
    "daily": ["business_plans.erpnext_accounting.scheduled_sync"],
}
doctype_js = {
    name: "public/js/studio.js"
    for name in (
        "Business Plan",
        "Business Pitch Deck",
        "Business Elevator Pitch",
        "Business Pitch Script",
        "Business Pitch Rehearsal",
        "Business Plans AI Settings",
        "AI Provider Connection",
        "AI Prompt Template",
    )
}

# Apply owner checks to document reads in addition to the owner-only role permissions.
has_permission = {
    name: "business_plans.records.private_pitch"
    for name in (
        "Business Pitch Deck",
        "Business Elevator Pitch",
        "Business Pitch Script",
        "Business Pitch Rehearsal",
    )
}
doctype_js["Planning Desk"] = "public/js/planning.js"
