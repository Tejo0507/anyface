from contextlib import closing
from dataclasses import dataclass

from anyface import App
from anyface.forms import FormState
from anyface.web import WebApp


@dataclass
class Size:
    width: int
    height: int


def page(errors):
    app = App()

    @app
    def resize(size: Size, scale: int):
        return scale

    spec = next(iter(app.specs.values()))
    with closing(WebApp([spec], "Tools")) as web:
        return web.form_page(spec, FormState({}, errors, submitted=True)).body.decode()


def test_one_mistake_has_no_summary():
    body = page({"scale": "Write a whole number."})
    assert "error-summary" not in body
    assert "Write a whole number." in body


def test_several_mistakes_are_listed_at_the_top():
    body = page({"scale": "Write a whole number.", "size.width": "Too wide."})
    assert "There are 2 mistakes:" in body
    assert '<a href="#scale">Scale: Write a whole number.</a>' in body
    assert body.index("error-summary") < body.index('id="scale"')


def test_mistake_in_a_group_links_to_the_field():
    body = page({"size.width": "Too wide.", "size.height": "Too tall."})
    assert '<a href="#size.width">Width: Too wide.</a>' in body
    assert '<a href="#size.height">Height: Too tall.</a>' in body
    assert 'id="size.width"' in body
