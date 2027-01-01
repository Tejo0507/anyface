from contextlib import closing
from urllib.parse import urlencode

from web_helpers import post_form

from anyface import App
from anyface.web import WebApp


def test_a_default_with_a_line_break_gets_a_text_box():
    app = App()

    @app
    def show(text: str = "first\nsecond") -> str:
        return text

    @app
    def plain(text: str = "one line") -> str:
        return text

    with closing(WebApp(list(app.specs.values()), "Tools")) as web:
        form = web.handle_get("/run/show").body.decode()
        assert ">first\nsecond</textarea>" in form
        plain_form = web.handle_get("/run/plain").body.decode()
        assert '<input dir="auto" type="text"' in plain_form
        assert 'value="one line"' in plain_form
        body = urlencode({"text": "first\r\nsecond"}).encode()
        page = post_form(web, "/run/show", "application/x-www-form-urlencoded", body)
        assert "first\nsecond" in page.body.decode()
        assert "first\r\nsecond" not in page.body.decode()
