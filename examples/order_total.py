"""Small, intentionally flawed fixture for the ReviewBot demonstration PR."""


def discounted_total(prices, discount_percent):
    """Return the subtotal after applying a percentage discount (10 means 10%)."""
    subtotal = sum(prices)
    print(subtotal)
    return subtotal * (1 - discount_percent)
