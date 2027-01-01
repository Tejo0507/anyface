from contextlib import closing
from dataclasses import dataclass

import pytest

from anyface import App
from anyface.web import WebApp


@dataclass
class Size:
    """How large the picture gets."""

    width: int = 800
    height: int = 600


@dataclass
class Plain:
    width: int = 800


def make_app(model):
    app = App()

    @app
    def resize(size: model) -> int:
        return size.width

    return app


def test_dataclass_description_in_web_form_and_help(capsys):
    app = make_app(Size)
    with closing(WebApp(list(app.specs.values()), "Tools")) as web:
        form = web.handle_get("/run/resize").body.decode()
    assert "How large the picture gets." in form
    with pytest.raises(SystemExit) as error:
        app.run(["--help"], prog="tool")
    assert error.value.code == 0
    assert "How large the picture gets." in capsys.readouterr().out


def test_no_description_looks_as_before(capsys):
    app = make_app(Plain)
    with closing(WebApp(list(app.specs.values()), "Tools")) as web:
        form = web.handle_get("/run/resize").body.decode()
    assert "Plain(width" not in form
    with pytest.raises(SystemExit):
        app.run(["--help"], prog="tool")
    assert "Plain(width" not in capsys.readouterr().out


def test_pydantic_description_in_web_form_and_help(capsys):
    pydantic = pytest.importorskip("pydantic")

    class PydanticSize(pydantic.BaseModel):
        """How large the picture gets."""

        width: int = 800
        height: int = 600

    app = make_app(PydanticSize)
    with closing(WebApp(list(app.specs.values()), "Tools")) as web:
        form = web.handle_get("/run/resize").body.decode()
    assert "How large the picture gets." in form
    with pytest.raises(SystemExit):
        app.run(["--help"], prog="tool")
    assert "How large the picture gets." in capsys.readouterr().out
