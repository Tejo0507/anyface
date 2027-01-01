import builtins
from contextlib import closing

from anyface.app import App
from anyface.web import WebApp
from tests.web_helpers import post_form


def make_app():
    app = App()

    @app
    def greet() -> str:
        return "Hello " + input("Name? ")

    return app


def test_input_gets_a_clear_error_in_the_web_form():
    app = make_app()
    with closing(WebApp(list(app.specs.values()), "Tools")) as web:
        body = post_form(web, "/run/greet", "application/x-www-form-urlencoded", b"").body.decode()
    assert "parameter instead of input()" in body


def test_input_still_works_on_the_command_line(monkeypatch, capsys):
    monkeypatch.setattr(builtins, "input", lambda prompt="": "Ada")
    make_app().run(["greet"], prog="tool")
    assert "Hello Ada" in capsys.readouterr().out
