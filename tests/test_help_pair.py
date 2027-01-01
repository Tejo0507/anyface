import pytest

from anyface import App


def test_help_for_a_pair_of_the_same_type(capsys):
    app = App()

    @app
    def area(size: tuple[int, int]) -> int:
        return size[0] * size[1]

    with pytest.raises(SystemExit):
        app.run(["--help"], prog="tool")
    shown = capsys.readouterr().out
    assert "usage: tool [-h] INT INT" in shown
    assert "size size" not in shown
    assert "(size: two whole numbers)" in shown
    assert app.run(["3", "4"], prog="tool") == 12


def test_help_for_a_pair_of_two_types(capsys):
    app = App()

    @app
    def label(pair: tuple[int, str]) -> str:
        return f"{pair[0]} {pair[1]}"

    with pytest.raises(SystemExit):
        app.run(["--help"], prog="tool")
    shown = capsys.readouterr().out
    assert "usage: tool [-h] INT STR" in shown
    assert "(pair: a whole number and text)" in shown
    assert app.run(["3", "boxes"], prog="tool") == "3 boxes"
