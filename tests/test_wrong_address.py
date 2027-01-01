from contextlib import closing

from anyface.app import App
from anyface.web import WebApp


def make_web(root_path=""):
    app = App()

    @app
    def resize() -> str:
        return "ok"

    return WebApp(list(app.specs.values()), "Tools", root_path=root_path)


def test_a_misspelled_function_is_suggested():
    with closing(make_web()) as web:
        response = web.handle_get("/run/reszie")
    assert response.status == 404
    assert 'Did you mean <a href="/run/resize">resize</a>?' in response.body.decode()


def test_the_suggestion_keeps_the_root_path():
    with closing(make_web("/tools")) as web:
        body = web.handle_get("/tools/run/reszie").body.decode()
    assert 'href="/tools/run/resize"' in body
    assert 'href="/tools/">Back to the start</a>' in body


def test_an_unrelated_address_gets_no_suggestion():
    with closing(make_web()) as web:
        body = web.handle_get("/run/<script>").body.decode()
    assert "Did you mean" not in body
    assert "<script>" not in body
