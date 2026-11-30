"""Saved pages disappear after seven days. The clock is injected."""

import os
from datetime import datetime, timedelta, timezone

from lguitou_ingest.purge import PAGE_MAX_AGE, purge_saved_pages

NOW = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)


def _file(path, age):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("<html></html>", encoding="utf-8")
    stamp = (NOW - age).timestamp()
    os.utime(path, (stamp, stamp))
    return path


def test_the_limit_is_seven_days():
    assert PAGE_MAX_AGE == timedelta(days=7)


def test_old_pages_go_and_recent_ones_stay(tmp_path):
    old = _file(tmp_path / "pages" / "a.html", timedelta(days=7, seconds=1))
    exact = _file(tmp_path / "pages" / "deep" / "b.HTM", timedelta(days=7))
    recent = _file(tmp_path / "pages" / "c.html", timedelta(days=6, hours=23))

    result = purge_saved_pages(tmp_path, now=NOW)

    assert set(result.removed) == {old, exact}
    assert result.failed == ()
    assert recent.exists()


def test_other_files_are_never_touched(tmp_path):
    keep = [
        _file(tmp_path / name, timedelta(days=400))
        for name in ("images/a.webp", "verify/channels.csv", "collector_cooldown")
    ]

    assert purge_saved_pages(tmp_path, now=NOW).removed == ()
    assert all(path.exists() for path in keep)


def test_a_missing_folder_is_not_an_error(tmp_path):
    assert purge_saved_pages(tmp_path / "nothing", now=NOW).removed == ()
