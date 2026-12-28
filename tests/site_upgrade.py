"""Run on the disposable site with the v0.2 fixture before and after migration."""
import frappe

frappe.init(site="studio.local")
frappe.connect()
if not frappe.db.exists(
    "Business Plan", {"plan_title": "Legacy", "business_name": "Original"}
):
    plan = frappe.get_doc(
        dict(
            doctype="Business Plan",
            plan_title="Legacy",
            business_name="Original",
            figures=[
                dict(metric="Sales", period_label="January", kind="Forecast", currency="CAD", amount=123)
            ],
        )
    ).insert()
    deck = frappe.get_doc(
        dict(
            doctype="Business Pitch Deck",
            pitch_title="Old",
            business_plan=plan.name,
            slides=[dict(title="Old", chart_metric="Sales")],
        )
    ).insert()
    deck.reviewed = 1
    deck.save()
    frappe.db.commit()
    print("Seeded legacy planning fixture")
else:
    import json
    from business_plans import service
    plan = frappe.get_doc("Business Plan", {"plan_title":"Legacy","business_name":"Original"})
    deck = frappe.get_doc("Business Pitch Deck", {"pitch_title":"Old","business_plan":plan.name})
    linked = frappe.get_all("Planning Business",filters={"plan_id":plan.name},fields=["principal","active_revision"])
    assert len(linked)==1 and linked[0].principal==plan.owner and not linked[0].active_revision
    assert plan.figures[0].amount==123 and deck.reviewed
    assert json.loads(deck.chart_snapshot)[0]["amount"]==123
    assert not service.status(deck.doctype,deck.name)["stale"]
    print("Legacy author, figures, snapshot and review passed")
