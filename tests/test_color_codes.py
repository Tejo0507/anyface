from contextlib import closing

from anyface.app import App
from anyface.web import WebApp
from tests.web_helpers import post_form

RED = chr(27) + "[31mred" + chr(27) + "[0m done"


def make_app():
    app = App()

    @app
    def status() -> str:
        return RED

    @app
    def rows() -> list[dict]:
        return [{"message": RED}]

    return app


def test_color_codes_are_plain_text_in_the_web_form():
    app = make_app()
    with closing(WebApp(list(app.specs.values()), "Tools")) as web:
        for name in ("status", "rows"):
            body = post_form(web, f"/run/{name}", "application/x-www-form-urlencoded", b"").body.decode()
            assert "red done" in body
            assert chr(27) not in body
            assert "[31m" not in body


def test_color_codes_stay_on_the_command_line(capsys):
    make_app().run(["status"], prog="tool")
    assert chr(27) in capsys.readouterr().out
