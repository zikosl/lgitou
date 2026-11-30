"""Sample of real posts, tested with synthetic pages."""

import json
import os
from datetime import datetime, timedelta, timezone

from lguitou_ingest.sample import SAMPLE_MAX_AGE, main, pick, purge_sample

NOW = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)


def _posts(channel, count):
    return [
        {"channel": channel, "posted_at": f"2026-11-{day:02d}T10:00:00+00:00"}
        for day in range(1, count + 1)
    ]


def test_pick_alternates_between_channels_newest_first():
    chosen = pick({"b": _posts("b", 3), "a": _posts("a", 1)}, 3)

    assert [(post["channel"], post["posted_at"][8:10]) for post in chosen] == [
        ("a", "01"), ("b", "03"), ("b", "02"),
    ]


def test_the_sample_stays_in_the_data_folder_and_prints_no_text(
    tmp_path, build_page, message, capsys
):
    pages = tmp_path / "pages"
    pages.mkdir()
    for channel in ("canal_un", "canal_deux"):
        html = build_page(
            message(5, text="texte secret 0550000001", channel=channel)
        )
        (pages / f"{channel}.html").write_text(html, encoding="utf-8")

    code = main(["--data-dir", str(tmp_path), "--count", "2"])

    lines = (tmp_path / "sample" / "posts.jsonl").read_text("utf-8").splitlines()
    assert code == 0
    assert {json.loads(line)["channel"] for line in lines} == {
        "canal_un", "canal_deux",
    }
    out = capsys.readouterr().out
    assert "secret" not in out and "0550000001" not in out
    assert "0 post(s) with a mobile left" in out


def test_too_few_posts_is_a_failure_and_writes_nothing(tmp_path):
    assert main(["--data-dir", str(tmp_path), "--count", "1"]) == 1
    assert not (tmp_path / "sample").exists()


def test_the_sample_is_deleted_after_60_days(tmp_path):
    assert SAMPLE_MAX_AGE == timedelta(days=60)
    path = tmp_path / "posts.jsonl"
    path.write_text("{}", encoding="utf-8")
    for days, gone in ((59, False), (60, True)):
        stamp = (NOW - timedelta(days=days)).timestamp()
        os.utime(path, (stamp, stamp))

        assert purge_sample(path, now=NOW) is gone

    assert purge_sample(path, now=NOW) is False
