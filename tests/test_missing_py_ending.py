import pytest

from anyface.launcher import load


def test_a_missing_py_ending_is_suggested(tmp_path, monkeypatch):
    (tmp_path / "tools.py").write_text("def greet():\n    return 'hi'\n")
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit, match=r"tools\.py"):
        load("tools")


def test_a_folder_says_so(tmp_path, monkeypatch):
    (tmp_path / "folder").mkdir()
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit, match="is a folder"):
        load("folder")


def test_a_name_that_does_not_exist(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit, match="can't import"):
        load("no_such_module_xyz")


def test_a_real_module_still_loads():
    assert load("json").__name__ == "json"
