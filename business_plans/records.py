import hashlib
import json
import re
import frappe
from frappe.model.document import Document
from . import config
from .catalog import CONTEXT, PROMPTS, INPUTS
from .providers import validate


def names(value):
    return {s.strip() for s in (value or "").split(",") if s.strip()}


def figures(plan):
    return [
        dict(
            metric=r.metric,
            period=r.period_label,
            kind=r.kind,
            currency=r.currency,
            amount=round(r.amount, 2),
        )
        for r in plan.figures
    ]


def revisions(plan, doc=None):
    if doc and doc.get("finance_revision"):
        b = frappe.db.get_value(
            "Planning Business",
            {"plan_id": plan.name},
            ["active_revision", "approved_revision"],
        )
        return str(plan.modified), hashlib.sha256(
            str((doc.finance_revision, b)).encode()
        ).hexdigest()
    data = json.dumps([plan.financial_projections, figures(plan)], sort_keys=True)
    return str(plan.modified), hashlib.sha256(data.encode()).hexdigest()


def source(doc):
    plan = frappe.get_doc("Business Plan", doc.business_plan)
    plan.check_permission("read")
    return plan


class Settings(Document):
    def validate(self):
        config.editable()
        try:
            config.limits(self.as_dict())
            config.routes(self.as_dict())
        except ValueError:
            frappe.throw("Check timeout, token limit and feature route JSON")
        if self.enabled and not self.default_provider:
            frappe.throw("Select a default provider")


class Connection(Document):
    def validate(self):
        config.editable()
        try:
            validate(
                dict(self.as_dict(), type=self.provider_type),
                require_key=False,
                allowed_endpoint_origins=config.endpoint_origins(),
            )
        except ValueError as e:
            frappe.throw(str(e))
        old = self.get_doc_before_save()
        if old and (self.endpoint, self.provider_type) != (
            old.endpoint,
            old.provider_type,
        ):
            frappe.throw(
                "Create a separate connection for a different server or provider"
            )

    def on_trash(self):
        config.editable()


class Template(Document):
    def validate(self):
        if self.name and not self.is_new() and self.name != self.feature:
            frappe.throw("Feature cannot change")
        if not names(self.permitted_context) <= set(CONTEXT):
            frappe.throw("Unknown plan field")
        self.output_structure = PROMPTS[self.feature][1]
        self.input_variables = ", ".join(INPUTS)
        old = self.get_doc_before_save()
        self.revision = old.revision + 1 if old else 1


class Usage(Document):
    def before_insert(self):
        if not self.flags.internal:
            frappe.throw("Usage is recorded by the AI service", frappe.PermissionError)


class Pitch(Document):
    def validate(self):
        plan = source(self)
        old = self.get_doc_before_save()
        if old and old.business_plan != self.business_plan:
            frappe.throw("Start a new pitch to change business plans")
        if not names(self.selected_context) <= set(CONTEXT):
            frappe.throw("Unknown context field")
        if self.duration_seconds < 0 or (
            self.doctype == "Business Elevator Pitch" and not self.duration_seconds
        ):
            frappe.throw("Check pitch duration")
        for key in (
            "finance_revision",
            "finance_metric",
            "finance_period",
            "source_revision",
            "forecast_revision",
            "generation_history",
            "chart_snapshot",
            "transcript",
            "feedback",
            "ended",
        ):
            if self.meta.has_field(key) and not self.flags.internal:
                self.set(key, old.get(key) if old else None)
        if not old or self.flags.refresh_source:
            self.source_revision, self.forecast_revision = revisions(plan, self)
            if self.doctype == "Business Pitch Deck":
                rows = figures(plan)
                if self.finance_revision:
                    from .planning import deck_rows, REV

                    rows = [
                        r for r in rows if r["metric"] != self.finance_metric
                    ] + deck_rows(
                        frappe.get_doc(REV, self.finance_revision),
                        self.finance_metric,
                        self.finance_period,
                    )
                self.chart_snapshot = json.dumps(rows)
            self.reviewed = 0
        if self.doctype == "Business Pitch Deck":
            if not re.fullmatch("#[0-9a-fA-F]{6}", self.accent or ""):
                frappe.throw("Choose a six-digit brand colour")
            for slide in self.slides:
                if slide.chart_metric:
                    rows = [
                        r
                        for r in json.loads(self.chart_snapshot)
                        if r["metric"] == slide.chart_metric
                    ]
                    if (
                        not 1 <= len(rows) <= 8
                        or len({r["currency"] for r in rows}) != 1
                    ):
                        frappe.throw(
                            "Each chart needs 1–8 matching rows in one currency"
                        )
        if old and self.meta.has_field("reviewed"):
            for field in self.meta.fields:
                k = field.fieldname
                if k == "reviewed" or field.fieldtype in ("HTML", "Section Break"):
                    continue
                if k == "slides":

                    def content(d):
                        return [
                            (s.title, s.body, s.notes, s.chart_metric) for s in d.slides
                        ]

                    changed = content(self) != content(old)
                else:
                    changed = (self.get(k) or "") != (old.get(k) or "")
                if changed:
                    self.reviewed = 0
                    break


def private_pitch(doc, user=None, **kwargs):
    if not doc.is_new() and doc.owner != (user or frappe.session.user):
        return False
    return True
