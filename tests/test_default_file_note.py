from contextlib import closing
from pathlib import Path

from anyface import App
from anyface.web import WebApp


def form_for(app):
    with closing(WebApp(list(app.specs.values()), "Tools")) as web:
        return web.handle_get("/run/show").body.decode()


def test_a_default_file_is_named_without_its_folder():
    app = App()

    @app
    def show(file: Path = Path("private/notes.txt")) -> str:
        return str(file)

    form = form_for(app)
    assert "notes.txt is used if no file is chosen." in form
    assert "private" not in form


def test_required_and_none_fields_look_as_before():
    app = App()

    @app
    def show(file: Path) -> str:
        return str(file)

    assert "is used if no file is chosen" not in form_for(app)

    app = App()

    @app
    def show(file: Path | None = None) -> str:
        return str(file)

    assert "is used if no file is chosen" not in form_for(app)
