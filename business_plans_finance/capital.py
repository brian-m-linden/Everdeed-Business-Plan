"""Deterministic capital planning helpers with currency-safe decimal arithmetic."""

from decimal import Decimal, ROUND_HALF_UP


def money(value):
    return Decimal(str(value or "0")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def loan_schedule(principal, annual_rate, periods, payments_per_year=12, defer_periods=0):
    principal, annual_rate = money(principal), Decimal(str(annual_rate or 0)) / Decimal("100")
    periods, payments_per_year, defer_periods = int(periods), int(payments_per_year), int(defer_periods)
    if principal <= 0 or periods < 1 or payments_per_year not in (1, 4, 12, 26, 52) or not 0 <= defer_periods < periods:
        raise ValueError("Enter a positive principal, a valid term and repayment frequency")
    rate = annual_rate / payments_per_year
    financed = money(principal * (Decimal(1) + rate) ** defer_periods)
    repay_periods = periods - defer_periods
    payment = money(financed / repay_periods) if rate == 0 else money(financed * rate / (Decimal(1) - (Decimal(1) + rate) ** (-repay_periods)))
    balance, rows = principal, []
    for period in range(1, periods + 1):
        interest = money(balance * rate)
        if period <= defer_periods:
            balance = money(balance + interest)
            rows.append({"period": period, "payment": "0.00", "principal": "0.00", "interest": str(interest), "closing_balance": str(balance)})
            continue
        due = min(payment, balance + interest)
        principal_paid = money(due - interest)
        balance = max(Decimal(0), money(balance - principal_paid))
        rows.append({"period": period, "payment": str(due), "principal": str(principal_paid), "interest": str(interest), "closing_balance": str(balance)})
    return rows


def dilution_rounds(initial_ownership, rounds):
    ownership = Decimal(str(initial_ownership))
    if not 0 <= ownership <= 100:
        raise ValueError("Ownership must be from 0 to 100 percent")
    result = []
    for row in rounds:
        pre = Decimal(str(row.get("pre_money") or 0)); investment = Decimal(str(row.get("investment") or 0))
        if pre <= 0 or investment < 0:
            raise ValueError("Each equity round needs a positive pre-money valuation")
        ownership *= pre / (pre + investment)
        result.append({"post_money": str(money(pre + investment)), "founder_ownership_percent": str(ownership.quantize(Decimal("0.0001"))), "investment": str(money(investment))})
    return result
