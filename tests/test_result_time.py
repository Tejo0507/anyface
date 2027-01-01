import re
from contextlib import closing

from anyface.app import App
from anyface.web import WebApp
from tests.web_helpers import post_form


def test_a_result_says_when_it_was_made():
    app = App()

    @app
    def answer() -> int:
        return 42

    with closing(WebApp(list(app.specs.values()), "Tools")) as web:
        body = post_form(web, "/run/answer", "application/x-www-form-urlencoded", b"").body.decode()
    match = re.search(r'Made <time datetime="([^"]+)">([^<]+)</time>', body)
    assert match is not None
    assert match.group(1).endswith("Z")
    assert match.group(2).endswith(" UTC")
