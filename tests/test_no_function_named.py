import pytest

from anyface import App


def test_no_function_named_shows_the_help(capsys):
    app = App()

    @app
    def greet(name: str):
        """Greet someone."""
        return name

    @app
    def wave(name: str):
        """Wave at someone."""
        return name

    with pytest.raises(SystemExit) as error:
        app.run([], prog="tool")

    assert error.value.code == 2
    captured = capsys.readouterr()
    assert "greet" in captured.err
    assert "Greet someone." in captured.err
    assert "wave" in captured.err
    assert "Wave at someone." in captured.err
    assert captured.out == ""
