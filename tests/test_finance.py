from unittest import TestCase
from decimal import Decimal as D
from business_plans_finance import calculate_forecast, dates, month, analyse_variance
from business_plans_library import template, OPTIONS
import os


class Finance(TestCase):
    def test_examples(self):
        for option in OPTIONS:
            model = template(option, illustrative=True)["model"]
            model.update(start="2024-03", currency="CAD", fiscal=4)
            result = calculate_forecast(model)
            self.assertEqual(len(result["checks"]), 36)
            self.assertEqual(len(result["weeks"]), 13)
            self.assertEqual(result["quarters"][1]["period"], "FY2024 Q1")
            for r in result["months"]:
                self.assertEqual(
                    r["cash"] - r["opening_cash"],
                    sum(
                        e["amount"]
                        for e in result["events"]
                        if e["date"].startswith(r["period"])
                    ),
                )
            self.assertEqual(
                result["weeks"][-1]["closing"],
                model["opening"]["cash"]
                + sum(
                    e["amount"]
                    for e in result["events"]
                    if e["date"] <= result["weeks"][-1]["end"]
                ),
            )
            model["lines"].clear()
            self.assertTrue(template(option)["model"]["lines"])

    def test_startup(self):
        m = dict(
            start="2024-01",
            opening=dict(cash=10000, equity=10000),
            reserve=8000,
            lines=[
                dict(
                    label="Units",
                    kind="revenue",
                    quantity=100,
                    amount=50,
                    frequency="once",
                    delay=1,
                ),
                dict(label="Rent", kind="expenses", amount=3000, frequency="once"),
            ],
        )
        a, b = calculate_forecast(m)["months"][:2]
        self.assertEqual(
            [a["net_income"], a["cash"], a["receivables"], a["gap"], b["cash"]],
            [2000, 7000, 5000, 1000, 12000],
        )
        m["lines"][0]["delay"] = 0
        self.assertEqual(calculate_forecast(m)["months"][0]["cash"], 12000)
        m["lines"][0]["quantity"] = 0
        m["lines"][1]["amount"] = 15000
        row = calculate_forecast(m)["months"][0]
        self.assertEqual((row["cash"], row["credit"]), (-5000, 0))
        m["opening"]["cash"] = 0
        with self.assertRaises(ValueError):
            calculate_forecast(m)
        self.assertEqual(analyse_variance(4000, 4500)["percent"], D("-11.11"))
        self.assertIsNone(analyse_variance(4000, 0)["percent"])
        self.assertIsNone(analyse_variance(0, None)["delta"])

    def test_dates_and_asset(self):
        row = dict(start="2024-01-04", frequency="biweekly")
        self.assertEqual([d.day for d in dates(row, "2024-02", "2024-01")], [1, 15, 29])
        row.update(frequency="semimonthly")
        self.assertEqual([d.day for d in dates(row, "2024-02", "2024-01")], [15, 29])
        m = dict(
            start="2024-01",
            opening=dict(cash=0, equity=0),
            rate=12,
            lines=[
                dict(
                    label="Press",
                    kind="capex",
                    amount=1200,
                    life=12,
                    frequency="once",
                    dispose="2024-04",
                    sale=950,
                ),
                dict(label="Loan", kind="draw", amount=1200, frequency="once"),
            ],
        )
        rows = calculate_forecast(m)["months"]
        self.assertEqual(rows[1]["interest"], 12)
        self.assertEqual(rows[3]["assets"], 0)
        self.assertEqual(rows[3]["net_income"], 38)

    def test_actual_capex_without_forecast_driver(self):
        model = dict(
            start="2025-01",
            horizon=12,
            opening=dict(cash=1000, equity=1000),
            lines=[],
        )
        actuals = {
            "2025-01": {
                "revenue": 0,
                "direct": 0,
                "expenses": 0,
                "payroll": 0,
                "capex": 250,
                "depreciation": 0,
            }
        }
        row = calculate_forecast(model, actuals)["months"][0]
        self.assertEqual((row["capex"], row["assets"], row["cash"]), (250, 250, 750))

    def test_prediction(self):
        from business_plans_finance import predict_series

        with self.assertRaises(ValueError):
            predict_series({}, "unused")
        if not os.environ.get("PROPHET_PYTHON"):
            self.skipTest("Configure PROPHET_PYTHON")
        sample = {month("2022-01", i): 1200 + 200 * (i % 12) for i in range(36)}
        for n in (12, 24, 36):
            p = predict_series(
                dict(list(sample.items())[:n]), os.environ["PROPHET_PYTHON"]
            )
            self.assertEqual(
                p["training_end"][:7], month("2022-01", n - p["holdout"] - 1)
            )
            self.assertEqual(p["seasonal"], n >= 24)
            self.assertEqual(len(p["suggestions"]), 36)
            if n == 36:
                self.assertEqual(p["baseline_mae"], 0)
