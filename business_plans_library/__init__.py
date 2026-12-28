"""Independent, versioned plan templates. No Frappe dependency."""

import json
from pathlib import Path

VERSION = "2026.1"
SOURCE = "Adapted from U.S. Small Business Administration sample business plans (public domain US government text). Historical examples only. Financial assumptions, KPIs and guidance are illustrative additions by Business Plans."
EXAMPLES = json.loads(
    Path(__file__).with_name("examples.json").read_text(encoding="utf8")
)
OPTIONS = ["Blank Traditional", "Blank Lean", *EXAMPLES]
INDUSTRIES = ["Professional services", "Manufacturing"]
GUIDES = {
    "Executive Summary": "What do you sell, to whom, and why now?",
    "Company Description": "Describe the mission, team, ownership and operating model.",
    "Market Research": "Identify buyers, competitors, demand and evidence.",
    "Service Line": "Describe pricing, delivery, lifecycle and intellectual property.",
    "Marketing & Sales": "How will customers find, buy and return?",
    "Funding request": "State the amount, timing and intended use of funds.",
    "Financial projections": "Explain key drivers and the principal risks to cash.",
    "Appendix": "List evidence, permits and supporting material.",
    "Identity": "Explain the business in one sentence.",
    "Problem": "What difficulty do customers face?",
    "Our solution": "How does the product improve the situation?",
    "Target market": "Who will buy first?",
    "The competition": "What alternatives exist?",
    "Revenue streams": "How and when do customers pay?",
    "Marketing activities": "Where can you reach buyers?",
    "Expenses": "Which costs move with sales?",
    "Team and key roles": "Who is accountable for delivery?",
    "Milestones": "What will you prove next, and by when?",
}


def template(option, industry=None, illustrative=False, framework=None):
    if option not in OPTIONS:
        raise ValueError("Unknown template")
    framework = framework or ("Lean" if "Lean" in option else "Traditional")
    industry = industry or INDUSTRIES[int(option in ("Toys", "Lean toys"))]
    if industry not in INDUSTRIES or framework not in ("Lean", "Traditional"):
        raise ValueError("Invalid model")
    headings = list(GUIDES)[:8] if framework == "Traditional" else list(GUIDES)[8:]
    contents = EXAMPLES.get(option, {})
    headings += [k for k in contents if k not in headings]
    factory = industry == INDUSTRIES[1]

    def line(label, kind, amount, **kw):
        return dict(label=label, kind=kind, amount=amount if illustrative else 0, **kw)

    lines = (
        [
            line("Toy units", "revenue", 25, quantity=800, basis="units"),
            line("Materials bought", "purchases", 8, quantity=800),
            line("Materials used", "consumption", 8, quantity=800),
            line("Workshop equipment", "capex", 9000, frequency="once", life=60),
        ]
        if factory
        else [
            line(
                "Billable hours", "revenue", 100, quantity=150, basis="hours", delay=1
            ),
            line("Contract support", "direct", 0, percent=10 if illustrative else 0),
        ]
    )
    lines += [
        line(
            "Staff",
            "payroll",
            60000,
            basis="salary",
            quantity=1,
            burden=12,
            frequency="semimonthly",
        ),
        line("Overhead", "expenses", 2500, day=1),
    ]
    capital = 30000 if illustrative else 0
    return dict(
        option=option,
        version=VERSION,
        industry=industry,
        framework=framework,
        attribution=SOURCE,
        illustrative=illustrative,
        sections=[
            dict(heading=k, guidance=GUIDES[k], narrative=contents.get(k, ""))
            for k in headings
        ],
        kpis=[
            "Gross margin",
            "Sales",
            "Inventory days" if factory else "Receivable days",
        ],
        milestone="Validate first production run" if factory else "Sign first client",
        pitch="Demonstrate unit economics and inventory needs."
        if factory
        else "Explain expertise, client outcomes and utilization.",
        model=dict(
            lines=lines,
            opening=dict(cash=capital, equity=capital),
            reserve=5000 if illustrative else 0,
            horizon=36,
        ),
    )
