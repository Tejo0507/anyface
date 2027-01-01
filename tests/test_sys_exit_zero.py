import sys
from contextlib import closing

import pytest

from anyface.app import App
from anyface.web import WebApp
from tests.web_helpers import post_form


def make_app():
    app = App()

    @app
    def check_zero() -> None:
        print("all good")
        sys.exit(0)

    @app
    def check_none() -> None:
        sys.exit()

    @app
    def check_three() -> None:
        sys.exit(3)

    @app
    def check_text() -> None:
        sys.exit("nope")

    return app


def test_exit_zero_is_done_in_the_web_form():
    app = make_app()
    with closing(WebApp(list(app.specs.values()), "Tools")) as web:
        body = post_form(web, "/run/check-zero", "application/x-www-form-urlencoded", b"").body.decode()
    assert "all good" in body
    assert "sys.exit" not in body


def test_exit_codes_in_the_rest_api():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from anyface.rest import create_api

    app = make_app()
    client = TestClient(create_api(list(app.specs.values()), "Tools"), base_url="http://localhost")
    for name in ("check-zero", "check-none"):
        response = client.post(f"/{name}", json={})
        assert response.status_code == 200, response.text
        assert "null" in response.text
    for name in ("check-three", "check-text"):
        response = client.post(f"/{name}", json={})
        assert response.status_code != 200
