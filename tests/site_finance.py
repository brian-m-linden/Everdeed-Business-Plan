"""Use only a disposable migrated Bench. Changes roll back."""

import frappe, json

frappe.init(site="studio.local")
frappe.connect()
from business_plans import planning as api, service, export


def call(action, **kwargs):
    b = api.access(bid)
    return api.change(bid, action, dict(active=b.active_revision, **kwargs))


businesses = []
for option in api.OPTIONS:
    options = dict(
        option=option,
        start="2025-01",
        fiscal=1,
        currency="CAD",
        name=option,
        stage="Startup",
        jurisdiction="Neutral",
        illustrative=True,
    )
    bid = api.create(options, 0)
    state = api.view(bid)
    assert len(state["scenarios"]) == 3
    businesses.append(bid)
    print(option, bid)
b = api.access(bid)
model = state["model"]
model.update(
    opening=dict(cash=10000, equity=10000),
    reserve=8000,
    lines=[
        dict(
            label="Units",
            amount=50,
            quantity=100,
            kind="revenue",
            delay=1,
            frequency="once",
        ),
        dict(label="Rent", amount=3000, kind="expenses", frequency="once"),
    ],
)
rev = call("save", model=model, reason="Test")
call("request", kind="Budget", period="2025-01")
call("publish", revision=rev)
d = frappe.get_doc(
    dict(doctype="Business Pitch Deck", business_plan=b.plan_id, pitch_title="Lender")
).insert()
api.connect_deck(d.name, bid, rev, "revenue", "2025-01", str(d.modified))
d.reload()
assert json.loads(d.chart_snapshot)[0]["amount"] == 5000
d.reviewed = 1
d.save()
export.download(d.name, "pptx")
model["lines"][0]["quantity"] = 90
call("save", model=model, reason="Revised")
assert service.status(d.doctype, d.name)["stale"]
raw = "period,revenue,direct,expenses,payroll\n2025-01,4000,0,3000,0"
assert call("preview", csv=raw)["status"]["2025-01"] == "New"
call("import", csv=raw)
assert call("import", csv=raw)["2025-01"] == "Duplicate"
call("request", kind="Close", period="2025-01")
s = api.view(bid)
assert str(s["decisions"]["2025-01"]["revenue"]["budget"]["delta"]) == "-1000.00"
assert str(s["decisions"]["2025-01"]["revenue"]["forecast"]["percent"]) == "-11.11"
assert s["result"]["months"][1]["cash"] == "11000.00"
call("request", kind="Reopen", period="2025-01", reason="Correction")
assert not api.closed(b)
frappe.get_doc(
    dict(
        doctype="User",
        email="approval@example.com",
        first_name="Approver",
        send_welcome_email=0,
        roles=[dict(role="Planning User")],
    )
).insert()
call(
    "members",
    members=[dict(account="approval@example.com", responsibility="Approver")],
    independent=True,
)
req = call("request", kind="Close", period="2025-01")
try:
    call("approve", doctype=api.PER, id=req)
except frappe.ValidationError:
    pass
else:
    raise AssertionError("Self-approval")
frappe.set_user("approval@example.com")
call("approve", doctype=api.PER, id=req)
assert api.view(bid)["closed"] == ["2025-01"]
assert [r["id"] for r in api.catalog()["businesses"]] == [bid]
try:
    api.view(businesses[0])
except frappe.PermissionError:
    pass
else:
    raise AssertionError("Cross-business read")
frappe.set_user("Administrator")
call(
    "members",
    members=[dict(account="approval@example.com", responsibility="Reader")],
    independent=False,
)
snap = api.view(bid)
scenario = snap["scenarios"][1]["revision"]
call("promote", revision=scenario, reason="Review alternate")
assert (
    api.view(bid)["records"][api.BUD][0]["details"]["months"][0]["revenue"] == "5000.00"
)
frappe.set_user("approval@example.com")
public = api.view(bid, scenario)
assert public["result"]["months"][0]["revenue"] == "5000.00" and "model" not in public
try:
    call("save", model=model, reason="Forbidden")
except frappe.PermissionError:
    pass
else:
    raise AssertionError("Reader write")
frappe.set_user("Administrator")
from unittest.mock import patch
from business_plans import config

frappe.get_doc(
    dict(
        doctype=config.CONNECTION,
        connection_id="test-connection",
        provider_type="openai",
        api_key="test",
        model="example",
    )
).insert()
settings = frappe.get_single(config.SETTINGS)
settings.update(
    dict(
        enabled=1,
        default_provider="test-connection",
        max_tokens=4096,
        timeout_seconds=60,
    )
).save()
before = api.current(api.access(bid))
with patch.object(
    service.providers,
    "request",
    return_value=('{"advice":"Check price assumptions."}', (5, 8)),
):
    assert api.advisor(bid, "Assumptions", "Review", 1)["result"]["advice"]
assert before == api.current(api.access(bid))
frappe.db.rollback()
print("Finance passed")
