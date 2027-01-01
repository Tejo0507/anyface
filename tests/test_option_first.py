import pytest

from anyface.launcher import run_target


def test_an_option_before_the_file_shows_the_right_command():
    with pytest.raises(SystemExit, match=r"anyface tools\.py --web"):
        run_target(["--web", "tools.py"])


def test_a_misspelled_option_suggests_the_right_one():
    with pytest.raises(SystemExit, match="--version"):
        run_target(["--verison"])


def test_help_still_works(capsys):
    assert run_target(["-h"]) is None
    assert "usage: anyface" in capsys.readouterr().out
