"""Run via the bench Python interpreter from sites/ on a disposable test site."""

import os
import json
from unittest.mock import patch
import frappe

frappe.init(site=os.environ.get("PITCH_TEST_SITE", "studio.local"))
frappe.connect()
from business_plans import service as api, config, export
from business_plans.catalog import TYPES, OUTLINE, PROMPTS


def insert(dt, **fields):
    return frappe.get_doc(dict(doctype=dt, **fields)).insert()


def args(doc):
    return dict(doctype=doc.doctype, name=doc.name, modified=str(doc.modified))


def generate(doc, result, slide=None):
    with patch.object(
        api.providers, "request", return_value=(json.dumps(result), (15, 10))
    ):
        preview = api.generate(**args(doc), slide=slide)
        assert preview["preview"] == result
        api.apply_preview(doc.doctype, doc.name, preview["token"])
        doc.reload()


assert api.configuration()["mode"] == "local"
assert frappe.db.count(config.TEMPLATE) == len(PROMPTS)
key = "dummy-key"
p = insert(
    config.CONNECTION,
    connection_id="primary",
    provider_type="openai",
    api_key=key,
    model="test",
    data_residency="Canada (provider-operated)",
    retention_notice="Provider retains requests for 30 days.",
    operator_managed=0,
    provider_terms_url="https://example.invalid/privacy",
)
assert p.reload().get_password("api_key") == key
settings = frappe.get_single(config.SETTINGS)
settings.update(
    dict(enabled=1, default_provider=p.name, max_tokens=4096, timeout_seconds=60)
).save()
assert config.resolve("Deck")[0]["key"] == key
plan = insert(
    "Business Plan",
    plan_title="Test",
    business_name="Harbour",
    executive_summary="We make boats.",
    figures=[
        dict(
            metric="Sales",
            period_label="January",
            kind="Forecast",
            currency="USD",
            amount=1000,
        )
    ],
)
deck, elevator, script, session = [
    insert(t, pitch_title="Example", business_plan=plan.name) for t in TYPES
]
disclosure = api.data_disclosure(
    elevator.doctype, elevator.name, "Elevator"
)
assert disclosure["provider"] == "openai"
assert disclosure["data_residency"] == "Canada (provider-operated)"
assert disclosure["retention_notice"] == "Provider retains requests for 30 days."
assert not disclosure["operator_managed"] and disclosure["policy_signature"]
generate(
    elevator,
    dict(alternatives=["Meet Harbour.", "Harbour builds boats.", "We make boats."]),
)
assert elevator.option_2 == "Harbour builds boats."
usage = frappe.get_all(
    "AI Usage Log",
    filters={"feature": "Elevator", "outcome": "Success"},
    fields=["data_residency", "retention_notice", "operator_managed"],
    limit=1,
)
assert usage[0]["data_residency"] == "Canada (provider-operated)"
assert usage[0]["retention_notice"] == "Provider retains requests for 30 days."
with patch.object(
    api.providers,
    "request",
    return_value=('{"alternatives":["$900","B","C"]}', (10, 10)),
):
    assert "error" in api.generate(**args(elevator))
assert elevator.reload().option_2 == "Harbour builds boats."
with patch.object(
    api.providers,
    "request",
    side_effect=api.providers.ProviderError("Simulated outage"),
):
    assert api.generate(**args(elevator))["error"] == "Simulated outage"
assert elevator.reload().option_2 == "Harbour builds boats."
settings.enabled = 0
settings.save()
elevator.option_2 = "Manual draft"
elevator.save()
assert elevator.reload().option_2 == "Manual draft"
settings.enabled = 1
settings.save()
for scenario in ["Potential customer", "Unexpected investor encounter"]:
    script.scenario = scenario
    script.save()
    with patch.object(
        api.providers,
        "request",
        return_value=(
            json.dumps({k: scenario for k in json.loads(PROMPTS["Script"][1])}),
            (3, 2),
        ),
    ) as request:
        preview = api.generate(**args(script))
        payload = request.call_args.args[2]
        assert payload["preferences"]["scenario"] == scenario
        assert "figures" not in payload["evidence"]
        api.apply_preview(script.doctype, script.name, preview["token"])
        assert script.reload().dialogue == scenario
for action, answer, result in [
    ("turn", "", {"reply": "What do you build?"}),
    ("turn", "Boats", {"reply": "For whom?"}),
    ("coach", "", {"feedback": "Clarify your target."}),
    ("end", "Families", {"feedback": "You mentioned families."}),
]:
    with patch.object(
        api.providers, "request", return_value=(json.dumps(result), (5, 5))
    ):
        assert (
            api.rehearse(session.name, str(session.modified), action, answer) == result
        )
        session.reload()
assert session.ended and "Families" in session.transcript
generate(
    deck,
    dict(slides=[dict(title=t, body="We make boats.", notes="Pause") for t in OUTLINE]),
)
deck.slides[0].body = "Edited"
deck.slides[1].chart_metric = "Sales"
deck.save()
generate(deck, dict(title="New", body="Harbour", notes="Speak"), deck.slides[1].name)
assert deck.slides[0].body == "Edited" and deck.slides[1].chart_metric == "Sales"
deck.reviewed = 1
deck.save()
assert deck.reviewed
for kind in ["pptx", "pdf"]:
    export.download(deck.name, kind)
    data = frappe.local.response.filecontent
    assert len(data) > 1000
    if kind == "pptx":
        from io import BytesIO
        from pptx import Presentation

        slides = Presentation(BytesIO(data)).slides
        assert len(slides) == 14
        assert slides[1].notes_slide.notes_text_frame.text == "Speak"
        assert (
            next(s.chart for s in slides[1].shapes if s.has_chart).series[0].values[0]
            == 1000
        )
    else:
        assert data.startswith(b"%PDF")
    open("/tmp/bp-test." + kind, "wb").write(data)
plan.figures[0].amount = 1100
plan.save()
assert api.status(deck.doctype, deck.name)["stale"]
api.refresh_source(**args(deck))
assert not deck.reload().reviewed and "1100" in deck.chart_snapshot
api.restore("Deck")
assert frappe.get_doc(config.TEMPLATE, "Deck").revision == 2
frappe.conf.business_plans_ai = dict(
    mode="managed",
    enabled=True,
    default_provider="test",
    allowed_endpoint_origins=["http://anythingllm.internal:3001"],
    providers=[
        dict(
            id="test",
            type="anythingllm",
            endpoint="http://anythingllm.internal:3001",
            workspace_slug="harbour-plans",
            secret_ref="BP_TEST",
            data_residency="On-site / self-hosted",
            retention_notice="Operator-managed retention policy.",
            operator_managed=True,
            provider_terms_url="https://example.invalid/policy",
        )
    ],
)
os.environ.pop("BP_TEST", None)
assert "error" in api.configuration()
os.environ["BP_TEST"] = "one"
managed_connection = config.resolve("Deck")[0]
assert managed_connection["key"] == "one"
assert managed_connection["_allowed_endpoint_origins"] == [
    "http://anythingllm.internal:3001"
]
disclosure = api.data_disclosure(deck.doctype, deck.name, "Deck")
assert disclosure["provider"] == "anythingllm"
assert disclosure["workspace"] == "harbour-plans"
assert disclosure["operator_managed"]
assert disclosure["data_residency"] == "On-site / self-hosted"
os.environ["BP_TEST"] = "two"
assert config.resolve("Deck")[0]["key"] == "two"
managed_info = api.configuration()
assert managed_info["providers"]["test"]["operator_managed"]
try:
    settings.save()
except frappe.PermissionError:
    pass
else:
    raise AssertionError("managed writes allowed")
frappe.conf.business_plans_ai["mode"] = "provisioned"
config.setup()
config.setup()
assert config.resolve("Deck")[0]["key"] == "two"
provisioned = frappe.get_doc(config.CONNECTION, "test")
assert provisioned.data_residency == "On-site / self-hosted"
assert provisioned.operator_managed
frappe.db.rollback()
print("Site smoke passed")
