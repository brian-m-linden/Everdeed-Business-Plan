import unittest
from datetime import date, datetime, timezone
from decimal import Decimal
from unittest.mock import patch
from business_plans import providers


def profile(kind):
    return dict(
        type=kind,
        key="test-only",
        model="sample",
        endpoint="https://example.invalid",
        _allowed_endpoint_origins=["https://example.invalid"],
        deployment="east",
        api_version="test",
        workspace_slug="private",
    )


class Adapters(unittest.TestCase):
    def test_context_json_normalizes_frappe_values(self):
        encoded = providers.serialize({"day": date(2026, 12, 31),
            "updated": datetime(2026, 12, 31, 12, 30, tzinfo=timezone.utc),
            "amount": Decimal("123.4500")})
        self.assertEqual(encoded, '{"amount":"123.4500","day":"2026-12-31","updated":"2026-12-31T12:30:00+00:00"}')

    def test_generation_and_discovery(self):
        for p in providers.PROVIDERS:
            with (
                self.subTest(provider=p),
                patch.object(providers.requests, "Session") as session,
            ):
                send = session.return_value.__enter__.return_value.request
                response = send.return_value
                response.status_code = 200
                path, data = {
                    "anthropic": (
                        "/messages",
                        {
                            "content": [{"type": "text", "text": "ok"}],
                            "usage": {"input_tokens": 1, "output_tokens": 2},
                        },
                    ),
                    "gemini": (
                        ":generateContent",
                        {
                            "candidates": [{"content": {"parts": [{"text": "ok"}]}}],
                            "usageMetadata": {
                                "promptTokenCount": 1,
                                "candidatesTokenCount": 2,
                            },
                        },
                    ),
                    "anythingllm": ("/workspace/private/chat", {"textResponse": "ok"}),
                    "ollama": (
                        "/api/chat",
                        {
                            "message": {"content": "ok"},
                            "prompt_eval_count": 1,
                            "eval_count": 2,
                        },
                    ),
                }.get(
                    p,
                    (
                        "/chat/completions",
                        {
                            "choices": [{"message": {"content": "ok"}}],
                            "usage": {"prompt_tokens": 1, "completion_tokens": 2},
                        },
                    ),
                )
                response.json.return_value = data
                result = providers.request(profile(p), "prompt", dict(plan="evidence"))
                self.assertEqual(
                    result, ("ok", (None, None) if p == "anythingllm" else (1, 2))
                )
                url = send.call_args.args[1]
                self.assertIn(path, url)
                self.assertNotIn("test-only", url)
                self.assertIn("evidence", str(send.call_args.kwargs["json"]))
                self.assertFalse(send.call_args.kwargs["allow_redirects"])
                if p not in ("azure", "anythingllm"):
                    response.json.return_value = dict(
                        models=[dict(name="sample")], data=[dict(id="sample")]
                    )
                    self.assertEqual(
                        providers.request(profile(p), discover=True), ["sample"]
                    )
                response.status_code = 401
                with self.assertRaisesRegex(providers.ProviderError, "401"):
                    providers.request(profile(p))

    def test_missing_credentials(self):
        with self.assertRaises(ValueError):
            providers.validate(dict(profile("openai"), key=None))
        providers.validate(dict(profile("ollama"), key=None))

    def test_custom_endpoints_require_operator_approval(self):
        unapproved = profile("compatible")
        unapproved.pop("_allowed_endpoint_origins")
        with self.assertRaisesRegex(ValueError, "approved by the site operator"):
            providers.validate(unapproved)
        internal = dict(
            profile("anythingllm"), endpoint="http://anythingllm.internal:3001"
        )
        internal.pop("_allowed_endpoint_origins")
        with self.assertRaisesRegex(ValueError, "approved by the site operator"):
            providers.validate(internal)
        providers.validate(
            internal,
            allowed_endpoint_origins=["http://anythingllm.internal:3001"],
        )
