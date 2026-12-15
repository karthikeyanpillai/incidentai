from decimal import ROUND_HALF_UP, Decimal


def discount(cents: int) -> int:
    return int((Decimal(cents) * Decimal("0.15")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
