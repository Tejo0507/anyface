from contextlib import closing
from pathlib import Path

from anyface import App
from anyface.web import WebApp


def test_chosen_file_can_be_taken_back():
    app = App()

    @app
    def read(upload: Path | None = None, name: str = "Ada"):
        return name

    with closing(WebApp(list(app.specs.values()), "Tools")) as web:
        body = web.handle_get("/run/read").body.decode()
    assert 'type="file"' in body
    assert "setupClearFileButtons" in body
    assert 'button.type = "button"' in body
    assert 'button.textContent = "Remove file"' in body
    assert '"Remove the chosen file for " + input.name' in body
    assert "button.hidden = !input.files.length" in body
    assert 'input.value = ""' in body
    assert 'new Event("change", { bubbles: true })' in body
