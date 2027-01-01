import subprocess
import sys
import textwrap

import pytest

from anyface import App
from anyface.cli import is_broken_pipe, write_line

TOOL = textwrap.dedent(
    """
    from anyface import App

    app = App(title="Tools")


    @app
    def numbers() -> str:
        return "\\n".join(str(number) for number in range(100000))


    @app
    def stream():
        for number in range(100000):
            yield number


    app.run()
    """
)


@pytest.mark.parametrize("command", ["numbers", "stream"])
def test_closing_the_pipe_early_stops_quietly(tmp_path, command):
    tool = tmp_path / "tool.py"
    tool.write_text(TOOL, encoding="utf-8")
    with subprocess.Popen(
        [sys.executable, str(tool), command],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    ) as process:
        assert process.stdout is not None and process.stderr is not None
        assert process.stdout.readline() == "0\n"
        process.stdout.close()
        assert process.wait(timeout=30) == 1
        assert process.stderr.read() == ""


def test_windows_einval_counts_as_a_broken_pipe(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    assert is_broken_pipe(OSError(22, "Invalid argument"))
    monkeypatch.setattr(sys, "platform", "linux")
    assert not is_broken_pipe(OSError(22, "Invalid argument"))
    assert is_broken_pipe(BrokenPipeError(32, "Broken pipe"))


def test_other_write_errors_are_still_shown(monkeypatch):
    class Failing:
        def write(self, text):
            raise OSError(28, "No space left on device")

        def flush(self):
            pass

    monkeypatch.setattr(sys, "stdout", Failing())
    with pytest.raises(OSError, match="No space left"):
        write_line("hello")


@pytest.mark.parametrize("error", [OSError(22, "Invalid argument"), BrokenPipeError(32, "Broken pipe")])
def test_an_error_of_the_function_itself_is_still_shown(capsys, error):
    app = App()

    @app
    def rows():
        yield 1
        raise error

    with pytest.raises(SystemExit):
        app.run([], prog="tool")
    shown = capsys.readouterr()
    assert shown.out == "1\n" and str(error) in shown.err


def test_exit_on_broken_pipe_closes_the_devnull_descriptor(monkeypatch):
    import os

    from anyface.cli import exit_on_broken_pipe

    fd = 42
    opened: list[int] = []
    closed: list[int] = []
    duplicated: list[tuple[int, int]] = []
    monkeypatch.setattr(os, "open", lambda path, flags: opened.append(fd) or fd)
    monkeypatch.setattr(os, "dup2", lambda source, target: duplicated.append((source, target)))
    monkeypatch.setattr(os, "close", lambda handle: closed.append(handle))

    with pytest.raises(SystemExit) as exit_:
        exit_on_broken_pipe()
    assert exit_.value.code == 1
    assert opened == [fd]
    assert duplicated == [(fd, sys.stdout.fileno())]
    assert closed == [fd]


def test_broken_pipe_on_windows_einval_still_closes_devnull(monkeypatch):
    import errno
    import os

    from anyface.cli import write_line

    class BrokenWindowsStdout:
        def fileno(self) -> int:
            return 1

        def write(self, text: str) -> int:
            raise OSError(errno.EINVAL, "Invalid argument")

        def flush(self) -> None:
            pass

    monkeypatch.setattr(sys, "platform", "win32")
    closed: list[int] = []
    monkeypatch.setattr(os, "dup2", lambda source, target: None)
    monkeypatch.setattr(os, "close", lambda handle: closed.append(handle))
    monkeypatch.setattr(sys, "stdout", BrokenWindowsStdout())
    with pytest.raises(SystemExit) as exit_:
        write_line("hello")
    assert exit_.value.code == 1
    assert closed
