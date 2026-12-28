"""Run only against two disposable Bench sites with Business Plans installed."""

import os
import frappe

first = os.environ.get("PITCH_TEST_SITE", "studio.local")
second = os.environ.get("PITCH_OTHER_SITE", "second.local")
assert first != second
token = "pitch:" + frappe.generate_hash(length=24)
for site in (first, second, first):
    frappe.init(site=site)
    frappe.connect()
    from business_plans import config
    from frappe.desk.form.meta import get_meta

    assert "pitch_studio_registered" in get_meta("Business Plan").get("__js")
    assert frappe.db.exists("Workspace", "Business Plans")
    if site == first and not frappe.cache.get_value(token):
        frappe.cache.set_value(token, "first-site", expires_in_sec=120)
        doc = frappe.get_doc(
            dict(doctype="Business Plan", plan_title=token, business_name="Example")
        ).insert()
        frappe.get_doc(
            dict(
                doctype=config.CONNECTION,
                connection_id=token,
                provider_type="openai",
                model="model",
                api_key="placeholder",
            )
        ).insert()
        frappe.get_doc(
            dict(
                doctype="Business Pitch Rehearsal",
                business_plan=doc.name,
                pitch_title=token,
            )
        ).insert()
        t = frappe.get_doc(config.TEMPLATE, "Script")
        tenant_business = frappe.db.get_value(
            "Planning Business", {"plan_id": doc.name}, "name"
        )
        assert tenant_business
        from business_plans import planning

        private_rev = planning.record(
            planning.REV, planning.access(tenant_business), "Isolation", {"site": token}
        ).name
        t.instructions = token
        t.save()
        frappe.db.commit()
    elif site == second:
        assert frappe.cache.get_value(token) is None
        assert not frappe.db.exists("Planning Business", tenant_business)
        assert not frappe.db.exists("Forecast Revision", private_rev)
        assert not frappe.db.exists(config.CONNECTION, token)
        assert not frappe.db.exists("Business Plan", dict(plan_title=token))
        assert not frappe.db.exists("Business Pitch Rehearsal", dict(pitch_title=token))
        assert frappe.get_doc(config.TEMPLATE, "Script").instructions != token
    else:
        assert frappe.cache.get_value(token) == "first-site"
        frappe.cache.delete_value(token)
        frappe.delete_doc("Forecast Revision", private_rev)
        for dt in ("Business Pitch Rehearsal", "Business Plan", config.CONNECTION):
            filters = (
                {"pitch_title": token}
                if dt == "Business Pitch Rehearsal"
                else (
                    {"plan_title": token} if dt == "Business Plan" else {"name": token}
                )
            )
            frappe.delete_doc(dt, frappe.db.get_value(dt, filters, "name"))
        t = frappe.get_doc(config.TEMPLATE, "Script")
        t.update(config.defaults("Script"))
        t.save()
        frappe.db.commit()
    frappe.destroy()
print("Two-site isolation passed")
