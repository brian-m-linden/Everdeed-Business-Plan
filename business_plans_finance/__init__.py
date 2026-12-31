"""Monthly linked statements adapted from OpenVariance. See NOTICE.txt."""

from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from collections import defaultdict
from .prediction import predict_series as predict_series
from .currency import CURRENCY_PRECISION, CURRENCIES

D = Decimal
ZERO = D(0)
VERSION = "0.3.0"
BALANCES = "cash receivables inventory assets payables debt credit equity".split()
FLOWS = "revenue direct expenses payroll purchases consumption capex disposal proceeds draw repayment credit_draw credit_payment contribution distribution interest capitalized_interest tax depreciation".split()
STOCK = set(
    BALANCES + "reserve available_credit total_assets total_liabilities gap".split()
)


def number(value):
    n = D(str(value))
    if not n.is_finite() or abs(n) > D("1e18"):
        raise ValueError("Invalid financial amount")
    return n


def month(start, i=0):
    d = date.fromisoformat(start + "-01")
    y, m = divmod(d.year * 12 + d.month - 1 + i, 12)
    return f"{y:04}-{m + 1:02}"


def dated(period, day):
    y, m = map(int, period.split("-"))
    return date(y, m, min(int(day), monthrange(y, m)[1]))


def dates(row, p, start):
    """Finbot-derived recurrence rules. Preserve the anchor across short months."""
    anchor = date.fromisoformat(row.get("start") or start + "-01")
    end = min(dated(p, 31), date.fromisoformat(row.get("end") or "9999-12-31"))
    first = max(anchor, dated(p, 1))
    freq = row.get("frequency", "monthly")
    if freq not in ("once", "weekly", "biweekly", "semimonthly", "monthly", "annual"):
        raise ValueError("Unsupported frequency")
    if first > end:
        return []
    if freq == "once":
        return [anchor] if first <= anchor <= end else []
    if freq in ("weekly", "biweekly"):
        step = 7 if freq == "weekly" else 14
        cur = first + timedelta(days=(anchor - first).days % step)
        out = []
        while cur <= end:
            out.append(cur)
            cur += timedelta(days=step)
        return out
    if freq == "annual" and anchor.month != first.month:
        return []
    days = [int(row.get("day") or anchor.day)]
    if freq == "semimonthly":
        days = [int(row.get("day") or 15), int(row.get("second_day") or 31)]
    return sorted({dated(p, d) for d in days if first <= dated(p, d) <= end})


def analyse_variance(actual, comparison):
    if actual is None or comparison is None:
        return dict(delta=None, percent=None)
    a, b = number(actual), number(comparison)
    return dict(
        delta=a - b,
        percent=((a - b) * 100 / abs(b)).quantize(D(".01"), ROUND_HALF_UP)
        if b
        else None,
    )


def reconcile_statements(v):
    gap = (
        v["cash"]
        + v["receivables"]
        + v["inventory"]
        + v["assets"]
        - v["payables"]
        - v["debt"]
        - v["credit"]
        - v["equity"]
    )
    cash = (
        v["cash"]
        - v["opening_cash"]
        - v["operating_cf"]
        - v["investing_cf"]
        - v["financing_cf"]
    )
    if gap or cash:
        raise ValueError(f"{v['period']} balance gap {gap}, cash gap {cash}")
    return dict(balance_gap=gap, cash_gap=cash)


def schedule_cashflows(events, start, opening, reserve=0):
    start = date.fromisoformat(start)
    cash = number(opening)
    weeks = []
    for i in range(13):
        end = start + timedelta(days=6)
        rows = [e for e in events if str(start) <= e["date"] <= str(end)]
        incoming = sum(
            (number(e["amount"]) for e in rows if number(e["amount"]) > 0), ZERO
        )
        outgoing = -sum(
            (number(e["amount"]) for e in rows if number(e["amount"]) < 0), ZERO
        )
        close = cash + incoming - outgoing
        weeks.append(
            dict(
                start=str(start),
                end=str(end),
                opening=cash,
                receipts=incoming,
                payments=outgoing,
                closing=close,
                reserve=number(reserve),
                gap=max(ZERO, number(reserve) - close),
                estimated=any(e["estimated"] for e in rows),
            )
        )
        start = end + timedelta(days=1)
        cash = close
    return weeks


def summarize(rows, fiscal, quarter=False):
    groups = defaultdict(list)
    for r in rows:
        y, m = map(int, r["period"].split("-"))
        groups[
            f"FY{y - int(m < fiscal)}"
            + (f" Q{(m - fiscal) % 12 // 3 + 1}" if quarter else "")
        ].append(r)
    out = []
    for key, group in groups.items():
        v = {
            k: (group[-1][k] if k in STOCK else sum(r[k] for r in group))
            for k in group[0]
            if k
            not in (
                "period",
                "kind",
                "margin",
                "break_even",
                "opening_cash",
                "opening_equity",
            )
        }
        v.update(
            period=key,
            kind=group[0]["kind"] if group[0]["kind"] == group[-1]["kind"] else "Mixed",
            opening_cash=group[0]["opening_cash"],
            opening_equity=group[0]["opening_equity"],
            margin=100 * v["gross_profit"] / v["revenue"] if v["revenue"] else None,
        )
        reconcile_statements(v)
        out.append(v)
    return out


def calculate_forecast(model, actuals=None, locked=None):
    current = model
    locked = locked or {}
    actuals = actuals or {}
    start = month(model["start"])
    horizon = int(model.get("horizon", 36))
    fiscal = int(model.get("fiscal", 1))
    if not 1 <= horizon <= 120 or not 1 <= fiscal <= 12:
        raise ValueError("Check horizon and fiscal month")
    currency = model.get("currency", "USD")
    precision = CURRENCY_PRECISION[currency]

    def money(x):
        return number(x).quantize(D(1).scaleb(-precision), ROUND_HALF_UP)

    opening = model["opening"]
    if not all(k in opening for k in ("cash", "equity")):
        raise ValueError("Opening cash and equity required")
    prev = {k: money(opening.get(k, 0)) for k in BALANCES}
    reconcile_statements(
        dict(
            prev,
            period="Opening",
            opening_cash=prev["cash"],
            operating_cf=0,
            investing_cf=0,
            financing_cf=0,
        )
    )
    reserve = money(model.get("reserve", 0))
    lines = model["lines"]
    if len({r["label"] for r in lines}) != len(lines):
        raise ValueError("Use unique line names")
    logs = []
    events = []
    rows = []
    checks = []
    assets = {}
    last_actual = max(actuals, default="")

    def event(d, amount, label, estimated, kind):
        if amount:
            events.append(
                dict(
                    date=str(d),
                    amount=amount,
                    label=label,
                    estimated=estimated,
                    kind=kind,
                )
            )

    if any(
        prev[k] < 0
        for k in ("assets", "debt", "credit", "receivables", "payables", "inventory")
    ):
        raise ValueError("Negative opening asset or liability")
    for k, sign in (("receivables", 1), ("payables", -1)):
        due = opening.get(k + "_due") or start + "-01"
        if due < start + "-01":
            raise ValueError("Opening settlement before plan")
        event(
            date.fromisoformat(due),
            sign * prev[k],
            k,
            not opening.get(k + "_due"),
            "operating",
        )
    if last_actual and (
        min(actuals) < start or month(start, len(actuals) - 1) != last_actual
    ):
        raise ValueError("Close contiguous periods starting at the plan start")
    for i in range(horizon + len(actuals)):
        p = month(start, i)
        model = locked.get(p, current)
        lines = model["lines"]
        reserve = money(model.get("reserve", 0))
        actual = actuals.get(p, {})
        v = dict.fromkeys(FLOWS, ZERO)
        postings = []
        for r in sorted(lines, key=lambda r: r["kind"] != "revenue"):
            k = r["kind"]
            if k not in FLOWS:
                raise ValueError("Unknown line type " + k)
            if actual and k not in actual:
                continue
            ds = dates(r, p, start)
            factor = number(r.get("quantity", 1))
            rate = number(r.get("amount", 0))
            if r.get("percent") not in (None, ""):
                if k == "revenue":
                    raise ValueError("Revenue cannot be a percentage of itself")
                base = (
                    actual.get(
                        "revenue", model.get("predictions", {}).get(p, v["revenue"])
                    )
                    if not actual or k != "revenue"
                    else v["revenue"]
                )
                rate = number(base) * number(r["percent"]) / 100
            if k == "payroll":
                if r.get("basis") == "salary":
                    rate /= dict(
                        monthly=12,
                        weekly=52,
                        biweekly=26,
                        semimonthly=24,
                        annual=1,
                        once=1,
                    )[r.get("frequency", "monthly")]
                if r.get("basis") == "hourly":
                    rate *= number(r.get("hours", 1))
                factor *= 1 + number(r.get("burden", 0)) / 100
            anchor = date.fromisoformat(r.get("start") or start + "-01")
            age = max(0, (int(p[:4]) - anchor.year) * 12 + int(p[-2:]) - anchor.month)
            season = r.get("season") or [1] * 12
            if len(season) != 12:
                raise ValueError("Season needs twelve monthly factors")
            amount = money(
                rate
                * factor
                * (1 + number(r.get("growth", 0)) / 100) ** age
                * number(season[int(p[-2:]) - 1])
            )
            if p in r.get("overrides", {}):
                ds = [dated(p, r.get("day") or 1)]
                amount = money(r["overrides"][p])
            for d in ds:
                v[k] += amount
                postings.append((k, d, amount, r))
        if p in model.get("predictions", {}) and not actual:
            v["revenue"] = money(model["predictions"][p])
            source = next((r for r in lines if r["kind"] == "revenue"), {})
            postings = [t for t in postings if t[0] != "revenue"] + [
                (
                    "revenue",
                    dated(p, source.get("day") or 1),
                    v["revenue"],
                    dict(source, label="Accepted forecast"),
                )
            ]
        if actual:
            for key in ("revenue", "expenses", "direct", "payroll"):
                if key not in actual:
                    raise ValueError(f"{p} missing {key}")
            for key, value in actual.items():
                if key not in FLOWS:
                    raise ValueError("Unknown actual " + key)
                v[key] = money(value)
                source = dict(next((r for r in lines if r["kind"] == key), {}))
                source.setdefault("label", "Actual " + key)
                postings = [t for t in postings if t[0] != key] + [
                    (
                        key,
                        dated(p, source.get("day") or 1),
                        v[key],
                        dict(source, label="Actual " + key),
                    )
                ]
        for k, d, amount, r in postings:
            if amount < 0:
                raise ValueError("Use positive amounts and the appropriate flow type")
            if k == "capex" and amount:
                life = int(r.get("life") or 60)
                if life < 1:
                    raise ValueError("Invalid asset life")
                assets[(r["label"], i, d)] = [
                    amount,
                    money(amount / life),
                    life,
                    r.get("dispose"),
                    money(r.get("sale", 0)),
                ]
            if k in ("depreciation", "consumption", "disposal", "capitalized_interest"):
                logs.append(
                    dict(period=p, line=r["label"], kind=k, amount=amount, due=None)
                )
                continue
            delay = int(
                r.get(
                    "delay",
                    model.get("collection", 0)
                    if k == "revenue"
                    else model.get("payment", 0)
                    if k in ("purchases", "expenses", "direct")
                    else 0,
                )
            )
            if not 0 <= delay <= 120:
                raise ValueError("Invalid settlement delay")
            due = dated(month(p, delay), r.get("settle_day") or d.day)
            if due < d:
                raise ValueError("Settlement precedes recognition")
            cat = (
                "investing"
                if k in ("capex", "proceeds")
                else "financing"
                if k
                in (
                    "draw",
                    "repayment",
                    "credit_draw",
                    "credit_payment",
                    "contribution",
                    "distribution",
                )
                else "operating"
            )
            if delay and cat != "operating":
                raise ValueError("Date investment and financing on payment day")
            sign = (
                1
                if k in ("revenue", "contribution", "draw", "credit_draw", "proceeds")
                else -1
            )
            event(
                due,
                sign * amount,
                r["label"],
                not (r.get("day") or r.get("start") or r.get("settle_day"))
                or bool(actual),
                cat,
            )
            logs.append(
                dict(period=p, line=r["label"], kind=k, amount=amount, due=str(due))
            )
        for key, a in assets.items():
            if a[3] == p and not ("disposal" in actual or "proceeds" in actual):
                v["disposal"] += a[0]
                v["proceeds"] += a[4]
                event(dated(p, 1), a[4], key[0] + " sale", True, "investing")
                a[0] = 0
            elif a[0]:
                charge = a[0] if a[2] == 1 else min(a[0], a[1])
                a[0] -= charge
                a[2] -= 1
                if "depreciation" not in actual:
                    v["depreciation"] += charge
        if "interest" not in actual:
            scheduled_loan_interest = any(
                line.get("capital_item_id")
                and line.get("kind") in ("interest", "capitalized_interest")
                and (line.get("start") or start + "-01")[:7] <= p
                and (not line.get("overrides") or p in line["overrides"])
                for line in lines
            )
            debt_interest = ZERO if scheduled_loan_interest else prev["debt"] * number(model.get("rate", 0))
            credit_interest = prev["credit"] * number(model.get("credit_rate", 0))
            interest = money((debt_interest + credit_interest) / 1200)
            v["interest"] += interest
            event(dated(p, 31), -interest, "Interest", True, "operating")
        v["interest"] += v["capitalized_interest"]
        v["gross_profit"] = v["revenue"] - v["direct"] - v["consumption"]
        v["operating_profit"] = (
            v["gross_profit"] - v["expenses"] - v["payroll"] - v["depreciation"]
        )
        pretax = v["operating_profit"] - v["interest"] + v["proceeds"] - v["disposal"]
        if not 0 <= int(model.get("tax_delay", 0)) <= 120:
            raise ValueError("Invalid tax delay")
        if "tax" not in actual:
            tax = money(max(ZERO, pretax) * number(model.get("tax_rate", 0)) / 100)
            v["tax"] += tax
            event(
                dated(
                    month(p, int(model.get("tax_delay", 0))), model.get("tax_day", 31)
                ),
                -tax,
                "Tax",
                True,
                "operating",
            )
        v["net_income"] = pretax - v["tax"]
        paid = [e for e in events if e["date"][:7] == p]
        ops = [e["amount"] for e in paid if e["kind"] == "operating"]
        v["receivables"] = (
            prev["receivables"] + v["revenue"] - sum(x for x in ops if x > 0)
        )
        v["payables"] = (
            prev["payables"]
            + sum(
                v[k]
                for k in (
                    "expenses",
                    "direct",
                    "purchases",
                    "payroll",
                    "tax",
                )
            )
            + v["interest"] - v["capitalized_interest"]
            + sum(x for x in ops if x < 0)
        )
        v["inventory"] = prev["inventory"] + v["purchases"] - v["consumption"]
        v["assets"] = prev["assets"] + v["capex"] - v["depreciation"] - v["disposal"]
        v["debt"] = prev["debt"] + v["draw"] + v["capitalized_interest"] - v["repayment"]
        v["credit"] = prev["credit"] + v["credit_draw"] - v["credit_payment"]
        v["available_credit"] = money(model.get("limit", 0)) - v["credit"]
        for k in ("inventory", "assets", "debt", "credit", "available_credit"):
            if v[k] < 0:
                raise ValueError(f"{p}: negative {k}")
        v["opening_equity"] = prev["equity"]
        v["equity"] = (
            prev["equity"] + v["net_income"] + v["contribution"] - v["distribution"]
        )
        v["opening_cash"] = prev["cash"]
        v["cash"] = prev["cash"] + sum(e["amount"] for e in paid)
        v["operating_cf"] = (
            v["net_income"]
            + v["depreciation"]
            + v["capitalized_interest"]
            + v["disposal"]
            - v["proceeds"]
            - (v["receivables"] - prev["receivables"])
            - (v["inventory"] - prev["inventory"])
            + v["payables"]
            - prev["payables"]
        )
        v["investing_cf"] = v["proceeds"] - v["capex"]
        v["financing_cf"] = (
            v["draw"]
            + v["credit_draw"]
            + v["contribution"]
            - v["distribution"]
            - v["repayment"]
            - v["credit_payment"]
        )
        v.update(
            period=p,
            kind="Actual" if actual else "Forecast",
            total_assets=v["cash"] + v["assets"] + v["inventory"] + v["receivables"],
            total_liabilities=v["debt"] + v["credit"] + v["payables"],
            reserve=reserve,
            gap=max(ZERO, reserve - v["cash"]),
            margin=100 * v["gross_profit"] / v["revenue"] if v["revenue"] else None,
            break_even=money(
                (v["expenses"] + v["payroll"] + v["depreciation"])
                * v["revenue"]
                / v["gross_profit"]
            )
            if v["gross_profit"] > 0
            else None,
        )
        checks.append(reconcile_statements(v))
        rows.append(v)
        prev = v
    future = rows[len(actuals) :]
    weeks = schedule_cashflows(
        events, future[0]["period"] + "-01", future[0]["opening_cash"], reserve
    )
    return dict(
        version=VERSION,
        months=rows,
        quarters=summarize(rows, fiscal, True),
        years=summarize(rows, fiscal),
        weeks=weeks,
        events=sorted(events, key=lambda e: e["date"]),
        detail=logs,
        checks=checks,
        summary=compare_scenarios({"current": future})["current"],
    )


def compare_scenarios(scenarios):
    out = {}
    for name, rows in scenarios.items():
        totals = {
            k: sum(number(r[k]) for r in rows)
            for k in ("revenue", "operating_profit", "net_income", "gross_profit")
        }
        out[name] = dict(
            totals,
            margin=100 * totals["gross_profit"] / totals["revenue"]
            if totals["revenue"]
            else None,
            ending_cash=rows[-1]["cash"],
            minimum_cash=min(number(r["cash"]) for r in rows),
            funding_gap=max(number(r["gap"]) for r in rows),
            first_shortfall=next(
                (r["period"] for r in rows if number(r["gap"]) > 0), None
            ),
            break_even_date=next(
                (
                    r["period"]
                    for r in rows
                    if number(r["revenue"]) and number(r["operating_profit"]) >= 0
                ),
                None,
            ),
        )
    return out
