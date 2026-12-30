"""Keep prompt seed names valid for the Frappe AI Prompt Template DocType."""

import json
from pathlib import Path
import unittest

from business_plans.catalog import PROMPTS


class PromptTemplateContractTest(unittest.TestCase):
    def test_every_shipped_prompt_is_allowed_by_feature_select(self):
        root = Path(__file__).resolve().parents[1]
        path = root / "business_plans" / "business_plans" / "doctype" / "ai_prompt_template" / "ai_prompt_template.json"
        doctype = json.loads(path.read_text())
        field = next(item for item in doctype["fields"] if item["fieldname"] == "feature")
        allowed = set(field["options"].splitlines())
        self.assertFalse(set(PROMPTS) - allowed, "Prompt features missing from Select: {}".format(sorted(set(PROMPTS) - allowed)))


if __name__ == "__main__":
    unittest.main()
