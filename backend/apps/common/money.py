"""
Decimal-only monetary helpers.

Never use floating-point arithmetic for prices, fees, totals, or balances.
"""

from decimal import Decimal, ROUND_HALF_UP

MONEY_PLACES = Decimal("0.01")
ZERO_MONEY = Decimal("0.00")


def quantize_money(amount: Decimal) -> Decimal:
    """Round a Decimal monetary value to 2 decimal places using ROUND_HALF_UP."""
    return amount.quantize(MONEY_PLACES, rounding=ROUND_HALF_UP)


def calculate_percentage_fee(gross: Decimal, fee_percent: Decimal) -> Decimal:
    """Calculate a percentage fee from a Decimal gross amount and rate."""
    raw_fee = (gross * fee_percent) / Decimal("100")
    return quantize_money(raw_fee)
