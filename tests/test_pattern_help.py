from __future__ import annotations

from contextlib import closing
from html import unescape
from typing import Annotated

import pytest

from anyface import App, Limits
from anyface.web import WebApp


PATTERN = r"[A-Z]{3}"
HELP = f"pattern {PATTERN!r}"


def pattern_app() -> App:
    app = App()

    @app
    def book(code: Annotated[str, "Three uppercase letters.", Limits(pattern=PATTERN)]) -> str:
        return code

    return app


def test_cli_help_shows_the_required_pattern(capsys):
    with pytest.raises(SystemExit) as caught:
        pattern_app().run(["--help"])

    assert caught.value.code == 0
    assert HELP in capsys.readouterr().out


def test_web_form_shows_the_required_pattern():
    app = pattern_app()
    with closing(WebApp(list(app.specs.values()), "Tools")) as web:
        form = web.handle_get("/run/book").body.decode()

    assert "Three uppercase letters." in form
    assert HELP in unescape(form)
    assert 'pattern="' not in form


def test_invalid_value_keeps_the_existing_pattern_error(capsys):
    with pytest.raises(SystemExit):
        pattern_app().run(["abc"])

    assert "code: must match the pattern [A-Z]{3}" in capsys.readouterr().err
