"""Keep prompt seed names valid for the Frappe AI Prompt Template DocType."""

import json
from pathlib import Path
import unittest

from business_plans.catalog import PROMPTS
from business_plans.funding_catalog import STARTERS


class PromptTemplateContractTest(unittest.TestCase):
    def test_every_shipped_prompt_is_allowed_by_feature_select(self):
        root = Path(__file__).resolve().parents[1]
        path = root / "business_plans" / "business_plans" / "doctype" / "ai_prompt_template" / "ai_prompt_template.json"
        doctype = json.loads(path.read_text())
        field = next(item for item in doctype["fields"] if item["fieldname"] == "feature")
        allowed = set(field["options"].splitlines())
        self.assertFalse(set(PROMPTS) - allowed, "Prompt features missing from Select: {}".format(sorted(set(PROMPTS) - allowed)))

    def test_funding_channel_can_store_full_seeded_source_urls(self):
        root = Path(__file__).resolve().parents[1]
        path = root / "business_plans" / "business_plans" / "doctype" / "funding_channel" / "funding_channel.json"
        doctype = json.loads(path.read_text())
        field = next(item for item in doctype["fields"] if item["fieldname"] == "official_url")
        longest_url = max(len(row[5]) for row in STARTERS)
        self.assertEqual(field["fieldtype"], "Small Text")
        self.assertGreater(longest_url, 140, "The starter catalog should exercise URLs beyond Frappe Data length")


if __name__ == "__main__":
    unittest.main()
