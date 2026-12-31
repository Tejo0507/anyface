from __future__ import annotations

import os
import subprocess
import sys

import pytest

CODE = """
import json
from datetime import date, datetime, time, timedelta, timezone
from anyface.cli import item_text
from anyface.output import to_jsonable
from anyface.params import build_param

values = [
    date(2026, 12, 8),
    datetime(2026, 12, 8, 14, 30, tzinfo=timezone(timedelta(hours=5, minutes=30))),
    datetime(2026, 12, 8, 9, tzinfo=timezone.utc),
    time(14, 30),
    timedelta(hours=3),
]
parsed = [build_param("x", type(value)).parse(item_text(value)) for value in values]
print(json.dumps({
    "written": [to_jsonable(value) for value in values],
    "parsed": [to_jsonable(value) for value in parsed],
}))
"""

ZONES = ["UTC", "Asia/Kolkata", "America/New_York", "Pacific/Auckland"]


def _run_with_tz(zone: str) -> str:
    env = dict(os.environ)
    env["TZ"] = zone
    done = subprocess.run([sys.executable, "-c", CODE], env=env, capture_output=True, text=True, check=True)
    return done.stdout.strip()


@pytest.mark.parametrize("zone", ZONES)
def test_date_and_time_values_are_independent_of_the_local_time_zone(zone: str) -> None:
    assert _run_with_tz(zone) == _run_with_tz("UTC")
