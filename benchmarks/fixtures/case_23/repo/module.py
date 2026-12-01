from decimal import Decimal, ROUND_HALF_UP

def discounted(price, fraction):
    amount = Decimal(price) * (1 - Decimal(fraction))
    return str(amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
