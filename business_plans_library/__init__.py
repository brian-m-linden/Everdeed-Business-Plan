"""Independent, versioned plan templates. No Frappe dependency."""

import json
from pathlib import Path

VERSION = "2026.1"
SOURCE = "Adapted from U.S. Small Business Administration sample business plans (public domain US government text). Historical examples only. Financial assumptions, KPIs and guidance are illustrative additions by Business Plans."
EXAMPLES = json.loads(
    Path(__file__).with_name("examples.json").read_text(encoding="utf8")
)
OPTIONS = ["Blank Traditional", "Blank Lean", *EXAMPLES]
INDUSTRIES = [
    "Professional services", "Manufacturing", "Retail", "Restaurants and food services",
    "Trades and contracting", "Software and SaaS", "E-commerce",
    "Rental and asset-based businesses", "Other user-defined business",
]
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


INDUSTRY_MODELS = {
    "Retail": dict(kpis=["Gross margin", "Inventory days", "Sales per location"], drivers=[
        ("Retail sales", "revenue", 0, dict(quantity=0, basis="units")),
        ("Inventory purchases", "purchases", 0, dict(quantity=0)),
        ("Store occupancy", "expenses", 0, dict(frequency="monthly")),
    ], guidance="Consider inventory turnover, shrinkage, occupancy and point-of-sale costs."),
    "Restaurants and food services": dict(kpis=["Food cost percentage", "Labour cost percentage", "Revenue per service period"], drivers=[
        ("Food and beverage sales", "revenue", 0, dict(quantity=0, basis="covers")),
        ("Ingredients", "consumption", 0, dict(quantity=0)),
        ("Premises and utilities", "expenses", 0, dict(frequency="monthly")),
    ], guidance="Consider food inputs, spoilage, staffing by service period, equipment and premises."),
    "Trades and contracting": dict(kpis=["Billable utilization", "Job contribution", "Receivable days"], drivers=[
        ("Contract work", "revenue", 0, dict(quantity=0, basis="hours")),
        ("Job materials", "direct", 0, dict(quantity=0)),
        ("Vehicle and equipment", "expenses", 0, dict(frequency="monthly")),
    ], guidance="Consider job costing, travel time, deposits, retainage, tools, insurance and certification."),
    "Software and SaaS": dict(kpis=["Monthly recurring revenue", "Gross margin", "Customer churn (user-entered)"], drivers=[
        ("Subscriptions", "revenue", 0, dict(quantity=0, basis="subscriptions")),
        ("Hosting and delivery", "direct", 0, dict(quantity=0)),
        ("Software and security services", "expenses", 0, dict(frequency="monthly")),
    ], guidance="Consider subscription timing, hosting, support capacity, service reliability and renewal obligations."),
    "E-commerce": dict(kpis=["Gross margin", "Fulfilment cost per order", "Inventory days"], drivers=[
        ("Online orders", "revenue", 0, dict(quantity=0, basis="orders")),
        ("Product and fulfilment costs", "direct", 0, dict(quantity=0)),
        ("Platform and shipping", "expenses", 0, dict(frequency="monthly")),
    ], guidance="Consider product costs, fulfilment, returns, platform fees, inventory and cross-border obligations."),
    "Rental and asset-based businesses": dict(kpis=["Utilization", "Revenue per asset", "Maintenance cost per asset"], drivers=[
        ("Rental income", "revenue", 0, dict(quantity=0, basis="asset-days")),
        ("Asset purchases", "capex", 0, dict(frequency="once", life=60)),
        ("Maintenance and storage", "expenses", 0, dict(frequency="monthly")),
    ], guidance="Consider asset acquisition, useful life, utilization, maintenance, insurance and downtime."),
    "Other user-defined business": dict(kpis=["Revenue", "Contribution margin", "Cash runway"], drivers=[], guidance="Use this as a neutral starting point and add the economics that fit the actual business."),
}


def template(option, industry=None, illustrative=False, framework=None):
    if option not in OPTIONS:
        raise ValueError("Unknown template")
    framework = framework or ("Lean" if "Lean" in option else "Traditional")
    industries = [industry] if isinstance(industry, str) else (industry or [])
    if not industries:
        industries = [INDUSTRIES[int(option in ("Toys", "Lean toys"))]]
    industries = list(dict.fromkeys(industries))
    if any(i not in INDUSTRIES for i in industries) or framework not in ("Lean", "Traditional"):
        raise ValueError("Invalid model")
    headings = list(GUIDES)[:8] if framework == "Traditional" else list(GUIDES)[8:]
    contents = EXAMPLES.get(option, {})
    headings += [k for k in contents if k not in headings]
    factory = "Manufacturing" in industries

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
    for selected in industries:
        model = INDUSTRY_MODELS.get(selected)
        if not model:
            continue
        for label, kind, amount, kwargs in model["drivers"]:
            lines.append(line(label, kind, amount if illustrative else 0, **kwargs))
    capital = 30000 if illustrative else 0
    return dict(
        option=option,
        version=VERSION,
        industry=industries[0] if len(industries) == 1 else ", ".join(industries),
        industries=industries,
        framework=framework,
        attribution=SOURCE,
        illustrative=illustrative,
        sections=[
            dict(heading=k, guidance=GUIDES[k], narrative=contents.get(k, ""))
            for k in headings
        ],
        kpis=list(dict.fromkeys([
            "Gross margin",
            "Sales",
            "Inventory days" if factory else "Receivable days",
            *(kpi for i in industries for kpi in INDUSTRY_MODELS.get(i, {}).get("kpis", [])),
        ])),
        industry_guidance=[INDUSTRY_MODELS[i]["guidance"] for i in industries if i in INDUSTRY_MODELS],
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
