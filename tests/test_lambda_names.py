from contextlib import closing

import pytest

from anyface.app import App
from anyface.launcher import load, named_functions, run_target
from anyface.web import WebApp


def write_tools(tmp_path):
    path = tmp_path / "tools.py"
    lines = [
        "shout = lambda text: text.upper()",
        "whisper = lambda text: text.lower()",
        "def greet(name):",
        "    return name",
        "hello = greet",
    ]
    path.write_text(chr(10).join(lines))
    return path


def test_two_lambdas_get_their_variable_names(tmp_path, capsys):
    path = write_tools(tmp_path)
    names = [name for name, _ in named_functions(load(str(path)))]
    assert names == ["shout", "whisper", "greet"]
    with pytest.raises(SystemExit):
        run_target([str(path), "--help"])
    out = capsys.readouterr().out
    assert "shout" in out and "whisper" in out
    assert "greet" in out


def test_lambda_name_in_web_form_and_by_colon(tmp_path, capsys):
    path = write_tools(tmp_path)
    app = App()
    for name, func in named_functions(load(str(path))):
        app(func, name=name)
    with closing(WebApp(list(app.specs.values()), "Tools")) as web:
        assert "shout" in web.handle_get("/").body.decode()
    run_target([f"{path}:shout", "--text", "hi"])
    assert "HI" in capsys.readouterr().out
