import enum

import pytest

from anyface import App


class Level(enum.Enum):
    LOW = "low"
    HIGH = "high"


def one_option():
    app = App()

    @app
    def show(level: Level = Level.LOW) -> str:
        return level.name

    return app


def several_options():
    app = App()

    @app
    def show(level: Level = Level.LOW, name: str = "x") -> str:
        return level.name

    return app


def test_one_option_is_suggested(capsys):
    with pytest.raises(SystemExit) as stopped:
        one_option().run(["HIGH"], prog="tool")
    assert stopped.value.code == 2
    assert "Did you mean --level HIGH?" in capsys.readouterr().err


def test_several_options_suggest_the_one_that_fits(capsys):
    with pytest.raises(SystemExit) as stopped:
        several_options().run(["HIGH"], prog="tool")
    assert stopped.value.code == 2
    assert "Did you mean --level HIGH?" in capsys.readouterr().err


def test_no_match_keeps_the_message(capsys):
    with pytest.raises(SystemExit) as stopped:
        several_options().run(["MIDDLE"], prog="tool")
    assert stopped.value.code == 2
    shown = capsys.readouterr().err
    assert "unrecognized arguments: MIDDLE" in shown
    assert "Did you mean" not in shown
