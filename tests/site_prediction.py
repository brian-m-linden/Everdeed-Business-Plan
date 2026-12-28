"""Isolated historical forecast check on the disposable site."""

import frappe, os

frappe.init(site="studio.local")
frappe.connect()
from business_plans import planning as api
from business_plans_finance import month

frappe.conf.business_plans_prophet_python = os.environ.get(
    "PROPHET_PYTHON", "/tmp/pred/bin/python"
)
bid = api.create(
    dict(
        option="Blank Lean",
        start="2023-04",
        fiscal=4,
        currency="CAD",
        name="Seasonal",
        stage="Established",
        jurisdiction="Neutral",
        illustrative=False,
    ),
    0,
)


def change(action, **args):
    return api.change(bid, action, dict(active=api.access(bid).active_revision, **args))


periods = [month("2023-04", i) for i in range(24)]
raw = "period,sales,direct,payroll,expenses\n" + "\n".join(
    f"{p},{2000 + 100 * (i % 12)},100,500,200" for i, p in enumerate(periods)
)
change("import", csv=raw, mapping={"sales": "revenue"})
for p in periods:
    change("request", period=p, kind="Close")
before = api.view(bid)
api.predict_job(bid, frappe.session.user, before["active"])
state = api.view(bid)
assert before["active"] == state["active"]
suggestion = state["records"]["Predictive Forecast"][0]
assert suggestion["details"]["seasonal"]
change("accept", id=suggestion["name"])
after = api.view(bid)
assert before["result"]["months"][:24] == after["result"]["months"][:24]
assert after["active"] != before["active"]
assert after["result"]["months"][24]["revenue"] != "0.00"
frappe.db.rollback()
print("24 closes, real Prophet worker and explicit acceptance passed")
