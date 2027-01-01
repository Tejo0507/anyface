import os
import shutil
import subprocess

import pytest

from anyface.launcher import load


def test_the_anyface_command_finds_a_module_in_the_current_folder(tmp_path):
    command = shutil.which("anyface")
    if command is None:
        pytest.skip("the anyface command is not installed")
    pack = tmp_path / "pack"
    pack.mkdir()
    (pack / "images.py").write_text("def resize(width: int): return width * 2")
    env = {key: value for key, value in os.environ.items() if key != "PYTHONPATH"}
    result = subprocess.run(
        [command, "pack.images:resize", "--width", "5"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert "10" in result.stdout


def test_a_missing_module_keeps_its_message():
    with pytest.raises(SystemExit, match="can't import"):
        load("no_such_module_xyz")
