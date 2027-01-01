import pytest

from anyface.launcher import load


def test_a_folder_names_a_python_file_inside_it(tmp_path):
    folder = tmp_path / "some" / "folder"
    folder.mkdir(parents=True)
    (folder / "tools.py").write_text("def greet(): pass")
    with pytest.raises(SystemExit, match="is a folder") as error:
        load(str(folder))
    assert "tools.py" in str(error.value)


def test_dot_is_a_folder(tmp_path, monkeypatch):
    (tmp_path / "tools.py").write_text("def greet(): pass")
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit, match="is a folder"):
        load(".")


def test_a_text_file_is_not_a_python_file(tmp_path):
    notes = tmp_path / "notes.txt"
    notes.write_text("hello")
    with pytest.raises(SystemExit, match="isn't a Python file"):
        load(str(notes))


def test_a_module_name_still_loads():
    assert load("json").__name__ == "json"
