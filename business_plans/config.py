import json
import os
import frappe
from .catalog import PROMPTS, CONTEXT, INPUTS
from .providers import endpoint_origin, validate

SETTINGS = "Business Plans AI Settings"
CONNECTION = "AI Provider Connection"
TEMPLATE = "AI Prompt Template"


def deployment():
    config = frappe.conf.get("business_plans_ai", {})
    if not isinstance(config, dict) or config.get("mode", "local") not in (
        "local",
        "managed",
        "provisioned",
    ):
        frappe.throw(
            "Invalid business_plans_ai mode. Contact the deployment administrator."
        )
    return config


def mode():
    return deployment().get("mode", "local")


def editable():
    if mode() == "managed":
        frappe.throw("Deployment manages AI connections", frappe.PermissionError)


def limits(cfg):
    timeout, tokens = (
        int(cfg.get("timeout_seconds", 60)),
        int(cfg.get("max_tokens", 4096)),
    )
    if not 1 <= timeout <= 300 or not 64 <= tokens <= 32768:
        raise ValueError("Use 1–300 seconds and 64–32768 output tokens")
    return timeout, tokens


def endpoint_origins(cfg=None):
    cfg = deployment() if cfg is None else cfg
    values = cfg.get("allowed_endpoint_origins", [])
    if not isinstance(values, list):
        raise ValueError("allowed_endpoint_origins must be a list")
    try:
        origins = [endpoint_origin(value) for value in values]
    except (TypeError, ValueError):
        raise ValueError("Check approved endpoint origins") from None
    if len(origins) != len(set(origins)):
        raise ValueError("Approved endpoint origins must be unique")
    return origins


def routes(cfg):
    mapping = cfg.get("feature_routes") or {}
    if isinstance(mapping, str):
        mapping = json.loads(mapping)
    if not isinstance(mapping, dict):
        raise ValueError("Expected feature routes object")
    for feature, route in mapping.items():
        if (
            feature not in PROMPTS
            or not isinstance(route, dict)
            or set(route) - {"provider", "model"}
        ):
            raise ValueError("Invalid feature route")
    return mapping


def managed(cfg):
    allowed_origins = endpoint_origins(cfg)
    connections = {}
    for entry in cfg["providers"]:
        c = dict(entry)
        if not c["id"] or c["id"] in connections or "key" in c or "api_key" in c:
            raise ValueError("Use unique provider IDs and secret_ref")
        c["key"] = os.environ.get(c["secret_ref"]) if c.get("secret_ref") else None
        validate(c, allowed_endpoint_origins=allowed_origins)
        c["_allowed_endpoint_origins"] = allowed_origins
        connections[c["id"]] = c
    if cfg["default_provider"] not in connections:
        raise ValueError("Missing default connection")
    limits(cfg)
    for route in routes(cfg).values():
        c = connections[route.get("provider", cfg["default_provider"])]
        if route.get("model"):
            validate(dict(c, model=route["model"]))
    return connections


def resolve(feature, connection=None):
    try:
        locked = mode() == "managed"
        cfg = deployment() if locked else frappe.get_single(SETTINGS).as_dict()
        if cfg.get("enabled") not in (True, 1) and not connection:
            frappe.throw("AI is disabled. Manual editing is available.")
        route = {} if connection else routes(cfg).get(feature, {})
        name = connection or route.get("provider") or cfg.get("default_provider")
        if locked:
            c = managed(cfg)[name]
        else:
            if not name or not frappe.db.exists(CONNECTION, name):
                raise ValueError("No provider")
            doc = frappe.get_doc(CONNECTION, name)
            c = dict(
                doc.as_dict(),
                id=name,
                type=doc.provider_type,
                key=doc.get_password("api_key", raise_exception=False),
            )
        allowed_origins = endpoint_origins(deployment())
        c["_allowed_endpoint_origins"] = allowed_origins
        if route.get("model"):
            if c["type"] in ("azure", "anythingllm"):
                raise ValueError("Route to another deployment or workspace instead")
            c["model"] = route["model"]
        validate(c, allowed_endpoint_origins=allowed_origins)
        return c, limits(cfg)
    except (KeyError, TypeError, ValueError, AttributeError):
        frappe.throw(
            "Check AI provider, model, limits, routes and site secret references. No request sent."
        )


def defaults(feature):
    instructions, schema = PROMPTS[feature]
    return dict(
        feature=feature,
        instructions=instructions,
        output_structure=schema,
        active=1,
        permitted_context=", ".join(CONTEXT),
        input_variables=", ".join(INPUTS),
    )


def setup():
    for feature in PROMPTS:
        if not frappe.db.exists(TEMPLATE, feature):
            frappe.get_doc(dict(doctype=TEMPLATE, **defaults(feature))).insert(
                ignore_permissions=True
            )
    cfg = deployment()
    if mode() != "provisioned" or frappe.db.get_default("business_plans_ai_seeded"):
        return
    for name, c in managed(cfg).items():
        fields = {
            k: c.get(k)
            for k in (
                "endpoint",
                "model",
                "deployment",
                "workspace_slug",
                "api_version",
                "data_residency",
                "retention_notice",
                "operator_managed",
                "provider_terms_url",
                "input_per_million",
                "output_per_million",
            )
        }
        frappe.get_doc(
            dict(
                doctype=CONNECTION,
                connection_id=name,
                provider_type=c["type"],
                api_key=c["key"],
                **fields,
            )
        ).insert(ignore_permissions=True)
    s = frappe.get_single(SETTINGS)
    s.timeout_seconds, s.max_tokens = limits(cfg)
    s.update(
        dict(
            enabled=int(bool(cfg.get("enabled"))),
            default_provider=cfg["default_provider"],
            feature_routes=json.dumps(routes(cfg)),
        )
    )
    s.save(ignore_permissions=True)
    frappe.db.set_default("business_plans_ai_seeded", "1")
