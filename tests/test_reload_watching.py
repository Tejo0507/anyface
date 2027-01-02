import time

from anyface import reload
from anyface.reload import changed_files, snapshot, watched_files


def write(path, text="x = 1\n"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def test_subfolder_py_file_is_watched(tmp_path):
    script = write(tmp_path / "app.py")
    helper = write(tmp_path / "helpers" / "images.py")
    assert helper.resolve() in watched_files(script)


def test_regular_subfolder_is_watched(tmp_path):
    script = write(tmp_path / "app.py")
    nested = write(tmp_path / "helpers" / "deep" / "utils.py")
    assert nested.resolve() in watched_files(script)


def test_subfolder_save_is_detected(tmp_path):
    script = write(tmp_path / "app.py")
    helper = write(tmp_path / "helpers" / "images.py")
    before = snapshot(watched_files(script))
    time.sleep(0.01)
    write(helper, "x = 2\n")
    assert changed_files(before, snapshot(watched_files(script))) == [helper.resolve()]


def test_excluded_folders_are_skipped(tmp_path):
    script = write(tmp_path / "app.py")
    for name in (".venv", "node_modules", ".git", "__pycache__"):
        write(tmp_path / name / "lib" / "module.py")
    files = watched_files(script)
    assert files == [script.resolve()]


def test_large_folder_is_capped_with_one_time_notice(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(reload, "MAX_WATCHED", 5)
    reload._notice_shown = False
    script = write(tmp_path / "app.py")
    for i in range(20):
        write(tmp_path / f"mod{i}.py")
    files = watched_files(script)
    assert len(files) == 5
    assert "watching only the first 5" in capsys.readouterr().err
    watched_files(script)
    assert capsys.readouterr().err == ""
    reload._notice_shown = False