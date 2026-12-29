"""Checks that a single value must pass. Add a rule by writing one small class."""

from abc import ABC, abstractmethod
from datetime import date


class Rule(ABC):
    @abstractmethod
    def check(self, value: str) -> str | None:
        """Return a reason when the value is bad, or None when it is fine."""


class Required(Rule):
    def check(self, value):
        return None if value else "is missing"


class PositiveNumber(Rule):
    def check(self, value):
        try:
            number = float(value)
        except ValueError:
            return "is not a number"
        return None if 0 < number < float("inf") else "must be above zero"


class MaxDecimals(Rule):
    """Catches amounts such as 10.999, which no bank would accept."""

    def __init__(self, places: int):
        self.places = places

    def check(self, value):
        decimals = value.partition(".")[2]
        return None if len(decimals) <= self.places else f"has more than {self.places} decimals"


class OneOf(Rule):
    def __init__(self, *allowed: str):
        self.allowed = allowed

    def check(self, value):
        return None if value in self.allowed else f"must be one of {', '.join(self.allowed)}"


class Email(Rule):
    def check(self, value):
        name, at, domain = value.partition("@")
        ok = name and at and "." in domain.strip(".") and "@" not in domain and " " not in value
        return None if ok else "is not an email address"


class PastDate(Rule):
    """A date such as 2026-12-29 that is not in the future."""

    def check(self, value):
        try:
            day = date.fromisoformat(value)
        except ValueError:
            return "is not a date like 2026-12-29"
        return None if day <= date.today() else "is in the future"
