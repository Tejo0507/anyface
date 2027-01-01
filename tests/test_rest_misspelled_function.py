from contextlib import closing

import pytest

from anyface import App
from anyface.web import WebApp


def make_specs():
    app = App()

    @app
    def resize(width: int) -> int:
        return width

    return list(app.specs.values())


def test_a_misspelled_function_is_suggested():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from anyface.rest import create_api

    client = TestClient(create_api(make_specs(), "Tools"), base_url="http://localhost")
    answer = client.post("/reszie", json={"width": 3})
    assert answer.status_code == 404
    assert "/resize" in answer.json()["detail"]
    far = client.post("/zzzzzz", json={})
    assert far.status_code == 404
    assert far.json() == {"detail": "Not Found"}


def test_the_suggestion_works_with_web_and_api():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from anyface.combined import create_combined_app
    from anyface.rest import create_api

    specs = make_specs()
    with closing(WebApp(specs, "Tools")) as web:
        client = TestClient(
            create_combined_app(web, create_api(specs, "Tools")),
            base_url="http://localhost",
        )
        answer = client.post("/api/reszie", json={"width": 3})
    assert answer.status_code == 404
    assert "/api/resize" in answer.json()["detail"]
