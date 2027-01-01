import pytest

from anyface.convert import to_date, to_datetime


@pytest.mark.parametrize("text", ["2026-02-30", "2026-13-01", "2026-02-29"])
def test_a_day_that_does_not_exist_says_so(text):
    with pytest.raises(ValueError, match="is a date that doesn't exist"):
        to_date(text)


def test_a_date_with_a_time_that_does_not_exist_says_so():
    with pytest.raises(ValueError, match="is a date that doesn't exist"):
        to_datetime("2026-02-30T14:30")


@pytest.mark.parametrize("text", ["30-02-2026", "tomorrow", "2026/02/30"])
def test_text_in_another_form_keeps_its_message(text):
    with pytest.raises(ValueError, match="is not a date such as"):
        to_date(text)


def test_a_real_day_still_works():
    assert str(to_date("2024-02-29")) == "2024-02-29"
    assert str(to_datetime("2026-12-08T14:30")) == "2026-12-08 14:30:00"
