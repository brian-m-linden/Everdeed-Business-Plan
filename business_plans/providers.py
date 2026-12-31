"""Stateless provider transport. Never log request bodies, credentials or upstream errors."""

import json
import re
from datetime import date, datetime
from decimal import Decimal
from urllib.parse import urlsplit

import requests

from .catalog import PROVIDERS

BASE = {
    "openai": "https://api.openai.com/v1",
    "anthropic": "https://api.anthropic.com/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta",
    "openrouter": "https://openrouter.ai/api/v1",
    "mistral": "https://api.mistral.ai/v1",
}
IDENT = re.compile(r"[A-Za-z0-9_:.+/-]{1,140}")


class ProviderError(Exception):
    pass


def _json_value(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, set):
        return sorted(value)
    if hasattr(value, "as_dict") and callable(value.as_dict):
        return value.as_dict()
    raise TypeError("Unsupported AI context value: " + type(value).__name__)


def serialize(value, *, pretty=False):
    """Canonical JSON for signatures, disclosures and provider payloads."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=_json_value,
        indent=2 if pretty else None, separators=None if pretty else (",", ":"), allow_nan=False)


def endpoint_origin(value):
    if not isinstance(value, str):
        raise ValueError("Check the endpoint origin")
    try:
        url = urlsplit(value or "")
        port = url.port
    except ValueError:
        raise ValueError("Check the endpoint origin") from None
    if (
        url.scheme not in ("http", "https")
        or not url.hostname
        or url.username
        or url.password
        or url.query
        or url.fragment
        or url.path not in ("", "/")
    ):
        raise ValueError("Use an endpoint origin without a path or credentials")
    if port is not None and not 1 <= port <= 65535:
        raise ValueError("Check the endpoint port")
    host = url.hostname.lower().rstrip(".")
    authority = f"[{host}]" if ":" in host else host
    if port is not None and port != (80 if url.scheme == "http" else 443):
        authority += f":{port}"
    return f"{url.scheme.lower()}://{authority}"


def validate(c, require_key=True, allowed_endpoint_origins=None):
    if allowed_endpoint_origins is None:
        allowed_endpoint_origins = c.get("_allowed_endpoint_origins", ())
    p = c["type"]
    try:
        url = urlsplit(BASE.get(p) or c.get("endpoint") or "")
        url.port
    except ValueError:
        raise ValueError("Check the provider and base URL") from None
    if (
        p not in PROVIDERS
        or not url.hostname
        or url.scheme not in ("http", "https")
        or url.username
        or url.query
        or url.fragment
    ):
        raise ValueError("Check the provider and base URL")
    if p not in BASE:
        origin = endpoint_origin(f"{url.scheme}://{url.netloc}")
        allowed = {endpoint_origin(item) for item in allowed_endpoint_origins}
        if origin not in allowed:
            raise ValueError(
                "Custom endpoints need an exact origin approved by the site operator"
            )
    if p == "azure" and (url.scheme != "https" or not c.get("api_version")):
        raise ValueError("Azure requires HTTPS and an API version")
    if require_key and p not in ("compatible", "ollama") and not c.get("key"):
        raise ValueError("Missing provider credential")
    field = {"azure": "deployment", "anythingllm": "workspace_slug"}.get(p, "model")
    value = c.get(field) or ""
    if (
        not IDENT.fullmatch(value)
        or ".." in value
        or (field != "model" and "/" in value)
    ):
        raise ValueError("Check " + field)


def request(c, system="", data=None, limit=4096, timeout=60, discover=False):
    validate(c, allowed_endpoint_origins=c.get("_allowed_endpoint_origins", ()))
    p, key = c["type"], c.get("key")
    base = (BASE.get(p) or c["endpoint"]).rstrip("/")
    model = c.get("model")
    headers = {"Authorization": "Bearer " + key} if key else {}
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": serialize(data)},
    ]
    path, listing = "/chat/completions", "/models"
    body = dict(model=model, messages=messages, max_tokens=limit)
    if p == "openai":
        body["max_completion_tokens"] = body.pop("max_tokens")
    if p == "anthropic":
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
        path = "/messages"
        body.update(system=system, messages=messages[1:])
    elif p == "gemini":
        headers = {"x-goog-api-key": key}
        path = f"/models/{model}:generateContent"
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"parts": [{"text": messages[1]["content"]}]}],
            "generationConfig": {
                "maxOutputTokens": limit,
                "responseMimeType": "application/json",
            },
        }
    elif p == "azure":
        path = f"/openai/deployments/{c['deployment']}/chat/completions?api-version={c['api_version']}"
        headers = {"api-key": key}
        body.pop("model")
        body["max_completion_tokens"] = body.pop("max_tokens")
    elif p == "ollama":
        path, listing = "/api/chat", "/api/tags"
        body = dict(
            model=model,
            messages=messages,
            stream=False,
            format="json",
            options={"num_predict": limit},
        )
    elif p == "anythingllm":
        path = f"/api/v1/workspace/{c['workspace_slug']}/chat"
        body = dict(message=system + "\n" + messages[1]["content"], mode="query")
    if discover and p in ("anythingllm", "azure"):
        raise ProviderError("Use the configured workspace or deployment")
    try:
        with requests.Session() as client:
            client.trust_env = False
            r = client.request(
                "GET" if discover else "POST",
                base + (listing if discover else path),
                headers=headers,
                json=None if discover else body,
                timeout=timeout,
                allow_redirects=False,
            )
            if not 200 <= r.status_code < 300:
                raise ProviderError(f"Provider returned HTTP {r.status_code}")
            result = r.json()
        if discover:
            if p in ("ollama", "gemini"):
                return [m["name"].removeprefix("models/") for m in result["models"]]
            return [m["id"] for m in result["data"]]
        u = result.get("usage", {})
        counts = (u.get("prompt_tokens"), u.get("completion_tokens"))
        if p == "anthropic":
            text = next(x["text"] for x in result["content"] if x["type"] == "text")
            counts = (u.get("input_tokens"), u.get("output_tokens"))
        elif p == "gemini":
            text = result["candidates"][0]["content"]["parts"][0]["text"]
            u = result.get("usageMetadata", {})
            counts = (u.get("promptTokenCount"), u.get("candidatesTokenCount"))
        elif p == "ollama":
            text = result["message"]["content"]
            counts = (result.get("prompt_eval_count"), result.get("eval_count"))
        elif p == "anythingllm":
            text = result["textResponse"]
        else:
            text = result["choices"][0]["message"]["content"]
        if not isinstance(text, str) or not text.strip() or len(text) > limit * 12:
            raise ProviderError("Empty or oversized response")
        return text, counts
    except (
        requests.RequestException,
        TypeError,
        ValueError,
        KeyError,
        IndexError,
        AttributeError,
        StopIteration,
    ):
        raise ProviderError(
            "Connection failed or unexpected provider response"
        ) from None
