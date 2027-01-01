from contextlib import closing

from anyface.app import App
from anyface.web import WebApp
from tests.web_helpers import post_form


def make_app():
    app = App()

    @app
    def names() -> list[str]:
        return [f"file-{number}" for number in range(340)]

    @app
    def few() -> list[str]:
        return ["a", "b"]

    @app
    def table() -> list[dict]:
        return [{"name": "Ada"}, {"name": "Grace"}]

    return app


def run(web, name):
    return post_form(web, f"/run/{name}", "application/x-www-form-urlencoded", b"").body.decode()


def test_a_long_list_says_how_many_items_it_has():
    app = make_app()
    with closing(WebApp(list(app.specs.values()), "Tools")) as web:
        body = run(web, "names")
        assert '<p class="table-note" dir="auto">340 items.</p>' in body
        assert "items." not in run(web, "few")
        assert "2 rows." in run(web, "table")
