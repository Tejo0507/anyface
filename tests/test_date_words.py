from datetime import date

import pytest

from anyface import App
from anyface import convert
from anyface.convert import to_date


class FixedDate(date):
    @classmethod
    def today(cls):
        return cls(2026, 12, 8)


@pytest.fixture(autouse=True)
def fixed_today(monkeypatch):
    monkeypatch.setattr(convert, "date", FixedDate)


def test_date_words():
    assert to_date("today") == date(2026, 12, 8)
    assert to_date("TOMORROW") == date(2026, 12, 9)
    assert to_date(" Yesterday ") == date(2026, 12, 7)
    assert to_date("2027-01-02") == date(2027, 1, 2)


def test_another_word_is_still_an_error():
    with pytest.raises(ValueError, match="is not a date"):
        to_date("next week")


def test_date_words_on_the_command_line(capsys):
    app = App()

    @app
    def report(day: date):
        return {"day": day}

    assert app.run(["--day", "tomorrow"], prog="tool") == 0
    assert "2026-12-09" in capsys.readouterr().out
