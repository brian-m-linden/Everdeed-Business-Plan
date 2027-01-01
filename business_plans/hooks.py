app_name = "business_plans"
app_title = "Business Plans"
app_publisher = "Brian Linden"
app_description = "Validate opportunities, plan a business and prepare to move it forward."
app_logo_url = "/assets/business_plans/images/everdeed-business-plans.svg"
app_home = "/desk/business-plans/planning-desk"
app_email = ""
app_license = ""
add_to_apps_screen = [
    {
        "name": app_name,
        "logo": app_logo_url,
        "title": "EverDeed Business Plans",
        "route": app_home,
        "has_permission": "frappe.permissions.check_app_permission",
        "sequence_id": 40,
    }
]
app_include_css = ["/assets/business_plans/css/business_plans.css"]
web_include_css = ["/assets/business_plans/css/business_plans.css"]
app_include_js = ["/assets/business_plans/js/app_shell.js"]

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
doctype_js["Funding Desk"] = "public/js/funding_desk.js"
doctype_js["Validation Desk"] = "public/js/validation_desk.js"
doctype_js["Business Development Desk"] = "public/js/development.js"
page_js = {
    "ai-setup": "public/js/ai_setup.js",
    "business-plans-invitation": "public/js/business_plans_invitation.js",
}

has_permission["Business Development Record"] = "business_plans.development.has_permission"
has_permission["Business Plans Setup"] = "business_plans.planning.setup_has_permission"
has_permission["Business Plan Invitation"] = "business_plans.invitations.has_permission"

has_permission.update(
    {
        name: "business_plans.funding.has_permission"
        for name in (
            "Funding Organization", "Funding Channel", "Funding Application",
            "Funding Evidence", "Funding Source Record", "Funding Activity",
            "Funding AI Review", "Funding Package",
        )
    }
)
has_permission.update(
    {
        name: "business_plans.validation.has_permission"
        for name in (
            "Product Validation", "Validation Claim", "Validation Evidence",
            "Validation Experiment", "Validation Decision", "Validation Review", "Validation Prospect",
            "Validation Alternative",
            "Validation Claim Assessment",
        )
    }
)
has_permission.update(
    {
        name: "business_plans.founder_context.has_permission"
        for name in ("Founder Context", "Founder Flow Reorganization", "Founder Flow Proposal")
    }
)
has_permission.update(
    {
        name: "business_plans.engagement.has_permission"
        for name in ("Founder Opportunity Plan", "Validation Engagement Event", "Validation Engagement Proposal")
    }
)
has_permission.update(
    {
        name: "business_plans.coordination.has_permission"
        for name in (
            "Support Organization", "Support Program", "Founder Capacity Activity",
            "Founder Capacity Commitment", "Coordination Request", "Coordination Request Event",
            "Founder Coordination Summary",
        )
    }
)
permission_query_conditions = {
    "Funding Organization": "business_plans.funding.channel_query",
    "Funding Channel": "business_plans.funding.channel_query",
    "Funding Application": "business_plans.funding.permission_query",
    "Funding Evidence": "business_plans.funding.permission_query",
    "Funding Activity": "business_plans.funding.permission_query",
    "Funding AI Review": "business_plans.funding.permission_query",
    "Funding Package": "business_plans.funding.permission_query",
    "Funding Source Record": "business_plans.funding.source_query",
    "Product Validation": "business_plans.validation.permission_query",
    "Validation Claim": "business_plans.validation.permission_query",
    "Validation Evidence": "business_plans.validation.permission_query",
    "Validation Experiment": "business_plans.validation.permission_query",
    "Validation Decision": "business_plans.validation.permission_query",
    "Validation Review": "business_plans.validation.permission_query",
    "Validation Prospect": "business_plans.validation.prospect_permission_query",
    "Validation Alternative": "business_plans.validation.permission_query",
    "Validation Claim Assessment": "business_plans.validation.permission_query",
    "Founder Flow Proposal": "business_plans.founder_context.permission_query",
    "Founder Context": "business_plans.founder_context.permission_query",
    "Founder Flow Reorganization": "business_plans.founder_context.permission_query",
    "Founder Opportunity Plan": "business_plans.engagement.permission_query",
    "Validation Engagement Event": "business_plans.engagement.permission_query",
    "Validation Engagement Proposal": "business_plans.engagement.permission_query",
    "Founder Capacity Activity": "business_plans.coordination.permission_query",
    "Founder Capacity Commitment": "business_plans.coordination.permission_query",
    "Coordination Request": "business_plans.coordination.permission_query",
    "Coordination Request Event": "business_plans.coordination.permission_query",
    "Founder Coordination Summary": "business_plans.coordination.permission_query",
}
permission_query_conditions["Business Development Record"] = "business_plans.development.permission_query"
permission_query_conditions["Business Plans Setup"] = "business_plans.planning.setup_permission_query"
permission_query_conditions["Business Plan Invitation"] = "business_plans.invitations.get_permission_query_conditions"
