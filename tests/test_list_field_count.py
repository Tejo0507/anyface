from contextlib import closing

from anyface.app import App
from anyface.web import WebApp


def test_a_list_field_has_a_place_for_its_item_count():
    app = App()

    @app
    def pick(names: list[str]) -> list[str]:
        return names

    @app
    def note(text: str) -> str:
        return text

    with closing(WebApp(list(app.specs.values()), "Tools")) as web:
        body = web.handle_get("/run/pick").body.decode()
        assert "data-list-count" in body
        assert 'class="list-count"' in body
        assert 'aria-live="polite"' in body
        assert "updateListCount" in body
        assert 'class="list-count"' not in web.handle_get("/run/note").body.decode()
