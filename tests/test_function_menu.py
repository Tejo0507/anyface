from contextlib import closing

from anyface import App
from anyface.web import WebApp, back_header


def body(app, path):
    with closing(WebApp(list(app.specs.values()), "Tools")) as web:
        return web.handle_get(path).body.decode()


def test_form_links_to_other_functions():
    app = App()

    @app
    def resize(width: int):
        return width

    @app
    def rotate(angle: int):
        return angle

    page = body(app, "/run/resize")
    assert '<details class="function-menu">' in page
    assert '<a href="/run/rotate">Rotate</a>' in page
    assert '<a href="/run/resize" aria-current="page">Resize</a>' in page


def test_one_function_has_no_menu():
    app = App()

    @app
    def resize(width: int):
        return width

    assert "function-menu" not in body(app, "/run/resize")


def test_menu_links_keep_the_root_path():
    app = App()

    @app
    def resize(width: int):
        return width

    @app
    def rotate(angle: int):
        return angle

    header = back_header("/tools", list(app.specs.values()), "resize")
    assert '<a href="/tools/run/rotate">Rotate</a>' in header
    assert '<a href="/tools/">' in header
