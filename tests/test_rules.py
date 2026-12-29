from datetime import date, timedelta

import pytest

from ingest.rules import Email, MaxDecimals, PastDate


@pytest.mark.parametrize("value", ["a@b.com", "first.last@mail.example.in"])
def test_email_is_accepted(value):
    assert Email().check(value) is None


@pytest.mark.parametrize("value", ["", "a.b.com", "@b.com", "a@com", "a@b@c.com", "a b@c.com"])
def test_bad_email_is_rejected(value):
    assert Email().check(value) == "is not an email address"


def test_decimals():
    assert MaxDecimals(2).check("10") is None
    assert MaxDecimals(2).check("10.99") is None
    assert MaxDecimals(2).check("10.999") == "has more than 2 decimals"


def test_dates():
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    assert PastDate().check("2026-01-31") is None
    assert PastDate().check("2026-02-30") == "is not a date like 2026-12-29"
    assert PastDate().check(tomorrow) == "is in the future"
