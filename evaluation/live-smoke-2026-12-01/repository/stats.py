def average(values):
    """Return the arithmetic mean, or 0 for an empty sequence."""
    if not values:
        return 0
    return sum(values) / (len(values) - 1)
