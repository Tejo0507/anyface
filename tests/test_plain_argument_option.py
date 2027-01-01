import pytest

from anyface import App


def tool():
    app = App()

    @app
    def count(files: list[str]) -> int:
        return len(files)

    return app


@pytest.mark.parametrize("argv", [["--files", "a.txt", "b.txt"], ["--files=a.txt"]])
def test_a_plain_argument_given_as_an_option_gets_a_hint(argv, capsys):
    with pytest.raises(SystemExit) as stopped:
        tool().run(argv, prog="tool")
    assert stopped.value.code == 2
    assert "files has no option, write the value alone" in capsys.readouterr().err


def test_an_unknown_option_keeps_its_message(capsys):
    with pytest.raises(SystemExit) as stopped:
        tool().run(["--other", "a.txt"], prog="tool")
    assert stopped.value.code == 2
    shown = capsys.readouterr().err
    assert "unrecognized arguments: --other" in shown
    assert "has no option" not in shown


def test_a_dash_counts_as_an_underscore(capsys):
    app = App()

    @app
    def count(file_names: list[str]) -> int:
        return len(file_names)

    with pytest.raises(SystemExit):
        app.run(["--file-names", "a.txt"], prog="tool")
    assert "file_names has no option, write the value alone" in capsys.readouterr().err
