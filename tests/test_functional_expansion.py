from decimal import Decimal
import unittest

from business_plans_finance.capital import dilution_rounds, loan_schedule
from business_plans_library import INDUSTRIES, OPTIONS, template


class FunctionalExpansionTest(unittest.TestCase):
    def test_all_industry_starters_are_editable_financial_models(self):
        self.assertEqual(len(INDUSTRIES), 9)
        for industry in INDUSTRIES:
            model = template(OPTIONS[0], industry, illustrative=True)
            self.assertEqual(model["industries"], [industry])
            self.assertTrue(model["model"]["lines"])
            self.assertTrue(model["kpis"])
        self.assertIn("Subscriptions", {row["label"] for row in template(OPTIONS[0], "Software and SaaS")["model"]["lines"]})

    def test_industry_models_can_be_combined_without_recommending_marketing(self):
        result = template(OPTIONS[0], ["Manufacturing", "E-commerce"], True)
        self.assertEqual(result["industries"], ["Manufacturing", "E-commerce"])
        labels = {row["label"] for row in result["model"]["lines"]}
        self.assertIn("Toy units", labels)
        self.assertIn("Online orders", labels)
        self.assertFalse(any("marketing" in text.lower() or "sales strategy" in text.lower() for text in result["industry_guidance"]))

    def test_zero_rate_amortization_reconciles_principal(self):
        rows = loan_schedule("12000", "0", 12)
        self.assertEqual(sum(Decimal(row["principal"]) for row in rows), Decimal("12000.00"))
        self.assertEqual(Decimal(rows[-1]["closing_balance"]), Decimal("0"))

    def test_deferred_interest_is_capitalized_and_loan_reaches_zero(self):
        rows = loan_schedule("12000", "6", 36, 12, 3)
        self.assertEqual(len([row for row in rows if Decimal(row["payment"]) > 0]), 33)
        self.assertGreater(Decimal(rows[2]["closing_balance"]), Decimal("12000"))
        self.assertEqual(Decimal(rows[-1]["closing_balance"]), Decimal("0"))

    def test_equity_round_dilution_is_sequential(self):
        rows = dilution_rounds(100, [{"pre_money": 1_000_000, "investment": 250_000}, {"pre_money": 2_000_000, "investment": 500_000}])
        self.assertEqual(rows[0]["founder_ownership_percent"], "80.0000")
        self.assertEqual(rows[1]["founder_ownership_percent"], "64.0000")


if __name__ == "__main__":
    unittest.main()
