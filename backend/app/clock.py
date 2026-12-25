from datetime import date


def today() -> date:
    """Single source of 'today' for due-date, aging and promise logic. Tests replace it to simulate time."""
    return date.today()
