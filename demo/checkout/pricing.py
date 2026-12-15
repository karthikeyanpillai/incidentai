from promotions import discount


def quote(unit: int, quantity: int) -> dict:
    subtotal = unit * quantity
    savings = discount(unit) * quantity
    return {"savings": savings, "due": subtotal - savings}
