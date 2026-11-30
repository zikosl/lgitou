"""Command line, dry run only: no database, no network."""

import os
import time

import pytest

from lguitou_ingest.__main__ import main
from lguitou_ingest.net import Response

CHANNEL = "synthetic_shop"
URL = f"https://t.me/s/{CHANNEL}"


@pytest.fixture
def run(tmp_path, fetcher):
    def call(*args):
        return main([*args, "--data-dir", str(tmp_path / "data")], fetcher=fetcher)

    return call


def test_dry_run_on_a_saved_page(run, tmp_path, synthetic_page, transport, capsys):
    saved = tmp_path / "page.html"
    saved.write_text(synthetic_page, encoding="utf-8")

    code = run("--dry-run", "--channel", CHANNEL, "--html", str(saved))

    output = capsys.readouterr().out
    assert code == 0
    assert "2 post(s) to store, 1 skipped" in output
    assert "[11,12,13]" in output
    assert "cdn4.telesco.pe: allowed" in output
    assert transport.requests == []


def test_dry_run_saves_the_page_and_tests_a_photo(
    run, tmp_path, transport, build_page, message, make_png, capsys
):
    photo = "https://cdn4.telesco.pe/file/synthetic.jpg"
    transport.page(build_page(message(5, photos=[photo])))
    transport.photo(photo, make_png())

    pages = tmp_path / "data" / "pages"
    code = run(
        "--dry-run", "--channel", CHANNEL,
        "--save-html", str(pages), "--test-photo",
    )

    assert code == 0
    assert (pages / f"{CHANNEL}.html").is_file()
    assert "test photo ok, png 8x6" in capsys.readouterr().out
    assert not (tmp_path / "data" / "images").exists()


def test_page_is_saved_even_when_parsing_fails(run, tmp_path, transport, capsys):
    transport.page("<html>something else</html>")
    pages = tmp_path / "data" / "pages"

    code = run("--dry-run", "--channel", CHANNEL, "--save-html", str(pages))

    assert code == 1
    assert (pages / f"{CHANNEL}.html").is_file()
    assert "ParseError" in capsys.readouterr().err


@pytest.mark.parametrize("folder", ["elsewhere", "data/../elsewhere"])
def test_pages_are_never_saved_outside_the_data_folder(run, tmp_path, folder, transport):
    with pytest.raises(SystemExit) as caught:
        run("--dry-run", "--channel", CHANNEL, "--save-html", str(tmp_path / folder))

    assert caught.value.code == 2
    assert transport.requests == []


def test_every_run_deletes_saved_pages_older_than_seven_days(
    run, tmp_path, synthetic_page, capsys
):
    pages = tmp_path / "data" / "pages"
    pages.mkdir(parents=True)
    old, recent = pages / "old.html", pages / "recent.html"
    for path, days in ((old, 8), (recent, 6)):
        path.write_text(synthetic_page, encoding="utf-8")
        stamp = time.time() - days * 86_400
        os.utime(path, (stamp, stamp))

    run("--dry-run", "--channel", CHANNEL, "--html", str(recent))

    assert not old.exists()
    assert recent.exists()
    assert "deleted 1 saved page(s)" in capsys.readouterr().out


def test_unexpected_photo_host_fails(run, transport, build_page, message, capsys):
    transport.page(build_page(message(5, photos=["https://files.example.test/a.jpg"])))

    assert run("--dry-run", "--channel", CHANNEL) == 1
    assert "REFUSED" in capsys.readouterr().out


@pytest.mark.parametrize(
    "args",
    [
        ["--dry-run", "--channel", "https://t.me/+invite"],
        ["--dry-run"],
        ["--add"],
        ["--channel", CHANNEL, "--test-photo"],
        ["--dry-run", "--channel", CHANNEL, "--add"],
        ["--limit", "1", "--channel", "channel_one", "--channel", "channel_two"],
    ],
)
def test_bad_arguments(run, args, transport):
    with pytest.raises(SystemExit) as caught:
        run(*args)

    assert caught.value.code == 2
    assert transport.requests == []


def test_flood_pause_blocks_the_next_run(run, transport):
    transport.routes[URL] = Response(429, {"retry-after": "3600"})

    assert run("--dry-run", "--channel", CHANNEL) == 3
    assert run("--dry-run", "--channel", CHANNEL) == 3
    assert len(transport.requests) == 1
