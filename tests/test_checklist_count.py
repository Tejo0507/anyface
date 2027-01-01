from contextlib import closing
from typing import Literal

from anyface.app import App
from anyface.web import WebApp


def test_a_long_checklist_has_a_place_for_the_ticked_count():
    app = App()

    @app
    def pick(colors: list[Literal["red", "green", "blue", "pink", "gray"]]) -> list:
        return colors

    with closing(WebApp(list(app.specs.values()), "Tools")) as web:
        body = web.handle_get("/run/pick").body.decode()
    assert 'class="checklist-count"' in body
    assert 'aria-live="polite"' in body
    assert "updateChecklistCount" in body
