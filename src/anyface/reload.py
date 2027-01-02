from __future__ import annotations

import os
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path

CHILD_ENV = "ANYFACE_RELOAD_CHILD"
POLL_SECONDS = 1.0
EXCLUDED_DIRS = {".venv", "node_modules", ".git", "__pycache__"}
MAX_WATCHED = 1000

Snapshot = dict[Path, tuple[int, int]]

_notice_shown = False


def is_reload_child() -> bool:
    return os.environ.get(CHILD_ENV) == "1"


def watched_files(script: Path) -> list[Path]:
    global _notice_shown
    folder = script.resolve().parent
    files = {script.resolve()}
    for path in sorted(folder.rglob("*.py")):
        if set(path.relative_to(folder).parts[:-1]) & EXCLUDED_DIRS:
            continue
        files.add(path)
        if len(files) >= MAX_WATCHED:
            if not _notice_shown:
                print(
                    f"anyface: watching only the first {MAX_WATCHED} files in {folder}",
                    file=sys.stderr,
                )
                _notice_shown = True
            break
    return sorted(files)


def snapshot(files: Sequence[Path]) -> Snapshot:
    stamps: Snapshot = {}
    for file in files:
        try:
            info = file.stat()
        except OSError:
            continue
        stamps[file] = (info.st_mtime_ns, info.st_size)
    return stamps


def changed_files(before: Snapshot, after: Snapshot) -> list[Path]:
    return sorted(file for file in before.keys() | after.keys() if before.get(file) != after.get(file))


def run_reloader(
    child_command: Sequence[str],
    script: Path,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    env = {**os.environ, CHILD_ENV: "1"}
    child: subprocess.Popen[bytes] | None = subprocess.Popen(list(child_command), env=env)  # noqa: S603
    stamps = snapshot(watched_files(script))
    print(f"anyface: watching {script.resolve().parent} for changes", file=sys.stderr)
    try:
        while True:
            sleep(POLL_SECONDS)
            latest = snapshot(watched_files(script))
            changed = changed_files(stamps, latest)
            if not changed:
                if child is not None and child.poll() is not None:
                    print("anyface: the server stopped; waiting for the next save", file=sys.stderr)
                    child = None
                continue
            stamps = latest
            stop(child)
            print(f"anyface: {changed[0].name} changed, restarting", file=sys.stderr)
            child = subprocess.Popen(list(child_command), env=env)  # noqa: S603
    except KeyboardInterrupt:
        pass
    finally:
        stop(child)


def stop(child: subprocess.Popen[bytes] | None) -> None:
    if child is None or child.poll() is not None:
        return
    child.terminate()
    try:
        child.wait(timeout=5)
    except subprocess.TimeoutExpired:
        child.kill()
        child.wait()


def child_arguments(argv: Sequence[str]) -> list[str]:
    return [arg for arg in argv if arg not in ("--reload", "--open")]
