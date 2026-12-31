from decimal import Decimal
import unittest

from business_plans_finance.capital import dilution_rounds, loan_schedule
from business_plans_finance import calculate_forecast, CURRENCIES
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

    def test_final_loan_payment_clears_currency_rounded_principal(self):
        for principal, rate, periods in (("1000", "0", 3), ("100", "5", 12), ("10000", "5", 36)):
            rows = loan_schedule(principal, rate, periods)
            self.assertEqual(Decimal(rows[-1]["closing_balance"]), Decimal("0.00"))
        self.assertEqual(Decimal(loan_schedule("100", "5", 12, currency="JPY")[-1]["closing_balance"]), Decimal("0"))
        self.assertEqual(Decimal(loan_schedule("100", "5", 12, currency="KWD")[-1]["closing_balance"]), Decimal("0.000"))

    def test_capitalized_interest_increases_debt_without_cash_receipt(self):
        model = {"start": "2026-01", "horizon": 1, "currency": "CAD", "opening": {"cash": 0, "equity": 0},
            "lines": [
                {"label": "Loan proceeds", "kind": "draw", "amount": 12000, "frequency": "once", "start": "2026-01-01", "capital_item_id": "loan"},
                {"label": "Capitalized interest", "kind": "capitalized_interest", "amount": 60, "frequency": "once", "start": "2026-01-01", "capital_item_id": "loan"},
            ]}
        result = calculate_forecast(model)
        row = result["months"][0]
        self.assertEqual((row["cash"], row["debt"], row["interest"]), (Decimal("12000.00"), Decimal("12060.00"), Decimal("60.00")))
        self.assertEqual(row["operating_cf"], Decimal("0.00"))
        self.assertEqual([e["amount"] for e in result["events"] if e["label"] == "Capitalized interest"], [])

    def test_explicit_scheduled_interest_is_not_charged_again(self):
        model = {"start": "2026-01", "horizon": 1, "currency": "CAD", "rate": 12,
            "opening": {"cash": 12000, "equity": 0, "debt": 12000},
            "lines": [{"label": "Scheduled loan interest", "kind": "interest", "amount": 60,
                "frequency": "once", "start": "2026-01-01", "capital_item_id": "loan"}]}
        row = calculate_forecast(model)["months"][0]
        self.assertEqual(row["interest"], Decimal("60.00"))
        self.assertEqual(row["cash"], Decimal("11940.00"))

    def test_general_interest_resumes_after_explicit_schedule_ends(self):
        model = {"start": "2026-01", "horizon": 2, "currency": "CAD", "rate": 12,
            "opening": {"cash": 12000, "equity": 0, "debt": 12000},
            "lines": [{"label": "Scheduled loan interest", "kind": "interest", "amount": 0,
                "frequency": "monthly", "start": "2026-01-01", "overrides": {"2026-01": "60"}, "capital_item_id": "loan"}]}
        rows = calculate_forecast(model)["months"]
        self.assertEqual([row["interest"] for row in rows], [Decimal("60.00"), Decimal("120.00")])

    def test_supported_currency_set_is_authoritative(self):
        self.assertEqual(set(CURRENCIES), {"CAD", "USD", "EUR", "GBP", "JPY", "KWD"})

    def test_equity_round_dilution_is_sequential(self):
        rows = dilution_rounds(100, [{"pre_money": 1_000_000, "investment": 250_000}, {"pre_money": 2_000_000, "investment": 500_000}])
        self.assertEqual(rows[0]["founder_ownership_percent"], "80.0000")
        self.assertEqual(rows[1]["founder_ownership_percent"], "64.0000")


if __name__ == "__main__":
    unittest.main()
