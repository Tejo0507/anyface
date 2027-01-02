from __future__ import annotations

from pathlib import Path

import pytest

from anyface.reload import changed_files, snapshot, watched_files


def write(tmp_path: Path, rel: str, text: str = "") -> Path:
    path = tmp_path / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path.resolve()


def test_watched_files_still_watches_script_and_siblings(tmp_path: Path) -> None:
    script = write(tmp_path, "app.py", "print('hi')")
    extra = write(tmp_path, "extra.py", "x = 1")
    files = watched_files(script)
    assert script.resolve() in files
    assert extra in files


def test_subfolder_py_file_is_watched(tmp_path: Path) -> None:
    script = write(tmp_path, "app.py", "print('hi')")
    helper = write(tmp_path, "helpers/images.py", "x = 1")
    nested = write(tmp_path, "helpers/deep/tools.py", "y = 2")
    files = watched_files(script)
    assert helper in files
    assert nested in files


def test_excluded_dirs_are_skipped(tmp_path: Path) -> None:
    script = write(tmp_path, "app.py", "print('hi')")
    skipped: list[Path] = []
    for folder in (".venv", "node_modules", ".git", "__pycache__"):
        skipped.append(write(tmp_path, f"{folder}/skip.py", "x = 1"))
        skipped.append(write(tmp_path, f"{folder}/nested/skip.py", "x = 1"))
    files = watched_files(script)
    for path in skipped:
        assert path not in files


def test_regular_subfolder_is_watched(tmp_path: Path) -> None:
    script = write(tmp_path, "app.py", "print('hi')")
    kept = write(tmp_path, "helpers/images.py", "x = 1")
    files = watched_files(script)
    assert kept in files


def test_subfolder_save_is_detected(tmp_path: Path) -> None:
    script = write(tmp_path, "app.py", "print('hi')")
    helper = write(tmp_path, "helpers/images.py", "x = 1")
    before = snapshot(watched_files(script))
    helper.write_text("x = 2")
    after = snapshot(watched_files(script))
    assert changed_files(before, after) == [helper]


def test_excluded_dir_save_is_not_detected(tmp_path: Path) -> None:
    script = write(tmp_path, "app.py", "print('hi')")
    hidden = write(tmp_path, ".venv/lib.py", "x = 1")
    before = snapshot(watched_files(script))
    hidden.write_text("x = 2")
    after = snapshot(watched_files(script))
    assert changed_files(before, after) == []


def test_venv_folder_stays_fast(tmp_path: Path) -> None:
    script = write(tmp_path, "app.py", "print('hi')")
    venv = tmp_path / ".venv"
    for index in range(200):
        write(tmp_path, f".venv/lib/python3.12/site-packages/pkg{index}/mod.py", "x = 1")
    files = watched_files(script)
    assert not any(str(venv) in str(file) for file in files)


def test_large_folder_is_capped_with_one_time_notice(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    script = write(tmp_path, "app.py", "print('hi')")
    total = 3000
    for index in range(total):
        write(tmp_path, f"bulk/mod{index}.py", "x = 1")
    files = watched_files(script)
    assert len(files) < total + 1
    watched_files(script)
    out = capsys.readouterr()
    notices = [line for line in out.err.splitlines() if "watch" in line.lower() or "folder" in line.lower()]
    assert len(notices) == 1