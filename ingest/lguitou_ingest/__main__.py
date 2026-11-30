"""Command line: ``python -m lguitou_ingest``. See README.md.

Exit codes: 0 success, 1 something failed, 2 bad arguments,
3 rate limited by Telegram (do not run again before the pause ends).
"""

import argparse
import logging
import sys
import time
from pathlib import Path

from lguitou_ingest import collector, db
from lguitou_ingest.channels import InvalidChannel, parse_channel_ref
from lguitou_ingest.images import ImageError, inspect_image
from lguitou_ingest.net import (
    MAX_BYTES,
    MEDIA,
    PAGE,
    Fetcher,
    NetError,
    RateLimited,
    UnsafeURL,
    check_url,
)
from lguitou_ingest.parser import Page, ParseError, parse_page
from lguitou_ingest.purge import purge_saved_pages
from lguitou_ingest.retention import purge_old_posts
from lguitou_ingest.sample import SAMPLE_NAME, purge_sample
from lguitou_ingest.storage import storage_from_env

# ingest/lguitou_ingest/__main__.py -> repository root (editable install).
REPO_ROOT = Path(__file__).resolve().parents[2]

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_RATE_LIMITED = 3

DEFAULT_LIMIT = 5
MIN_COOLDOWN = 600.0
MAX_COOLDOWN = 86_400.0


def _channel(value: str) -> str:
    try:
        return parse_channel_ref(value)
    except InvalidChannel as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def _between(low: int, high: int):
    def convert(value: str) -> int:
        number = int(value)
        if not low <= number <= high:
            raise argparse.ArgumentTypeError(f"must be between {low} and {high}")
        return number

    convert.__name__ = "integer"
    return convert


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m lguitou_ingest",
        description="Collect public Telegram channels from t.me/s pages.",
    )
    parser.add_argument(
        "--channel", action="append", type=_channel, default=[],
        help="public username (repeatable); default: active channels of the database",
    )
    parser.add_argument(
        "--add", action="store_true",
        help="register the --channel values in the database as active",
    )
    parser.add_argument("--limit", type=_between(1, 20), default=DEFAULT_LIMIT,
                        help="channels per run (default 5)")
    parser.add_argument("--max-pages", type=_between(1, 50),
                        default=collector.DEFAULT_MAX_PAGES,
                        help="pages per channel for new messages (default 5)")
    parser.add_argument("--backfill-pages", type=_between(1, 200),
                        default=collector.DEFAULT_BACKFILL_PAGES,
                        help="pages per channel and per run for the first read "
                        "(default 100); the next run resumes")
    parser.add_argument("--max-age-days", type=_between(1, 60),
                        default=collector.DEFAULT_MAX_AGE_DAYS)
    parser.add_argument("--data-dir", type=Path, default=REPO_ROOT / "data")
    parser.add_argument("--dry-run", action="store_true",
                        help="parse and print only; no database, nothing collected")
    parser.add_argument("--save-html", type=Path, metavar="DIR",
                        help="with --dry-run: save the page read as DIR/<channel>.html")
    parser.add_argument("--html", type=Path, metavar="FILE",
                        help="with --dry-run: parse a saved page, without network")
    parser.add_argument("--test-photo", action="store_true",
                        help="with --dry-run: also download one photo (not kept)")
    args = parser.parse_args(argv)

    args.channel = list(dict.fromkeys(args.channel))
    if not args.dry_run and (args.save_html or args.html or args.test_photo):
        parser.error("--save-html, --html and --test-photo need --dry-run")
    if args.dry_run and (args.add or not args.channel):
        parser.error("--dry-run needs --channel and cannot be used with --add")
    if args.html and (len(args.channel) != 1 or args.save_html or args.test_photo):
        parser.error("--html takes exactly one --channel and no network option")
    if args.add and not args.channel:
        parser.error("--add needs --channel")
    # Saved pages stay in the data folder, where the 7 day purge finds them.
    if args.save_html and not args.save_html.resolve().is_relative_to(
        args.data_dir.resolve()
    ):
        parser.error(f"--save-html must be inside the data folder ({args.data_dir})")
    if len(args.channel) > args.limit:
        parser.error(f"more than {args.limit} channels: raise --limit")
    return args


def _cooldown_remaining(path: Path) -> float:
    try:
        return float(path.read_text(encoding="ascii")) - time.time()
    except (OSError, ValueError):
        return 0.0


def _start_cooldown(path: Path, retry_after: float) -> None:
    pause = min(max(retry_after, MIN_COOLDOWN), MAX_COOLDOWN)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"{time.time() + pause:.0f}", encoding="ascii")


def _printable(text: str) -> str:
    """Page text on one line, without terminal control characters."""
    return "".join(char if char.isprintable() else " " for char in text)


def _photo_status(url: str) -> str:
    try:
        check_url(url, MEDIA)
    except UnsafeURL as error:
        return f"REFUSED ({_printable(str(error))})"
    return "allowed"


def _print_page(username: str, page: Page) -> None:
    print(f"{username}: {len(page.posts)} post(s) to store, {len(page.skipped)} skipped")
    for post in page.posts:
        ids = ",".join(str(i) for i in post.all_message_ids)
        print(
            f"  [{ids}] {post.posted_at.isoformat()} "
            f"edited={'yes' if post.is_edited else 'no'} photos={len(post.photos)}"
        )
        print(f"    text: {_printable(post.body or '(none)')[:160]}")
    hosts = {}
    for post in page.posts:
        for photo in post.photos:
            hosts[photo.url.split("/")[2] if "//" in photo.url else photo.url] = (
                _photo_status(photo.url)
            )
    for host, status in sorted(hosts.items()):
        print(f"  photo host {_printable(host)}: {status}")
    for message_id, reason in page.skipped:
        print(f"  skipped {message_id}: {reason}")
    for warning in page.warnings:
        print(f"  WARNING: {warning}")


def _dry_run_channel(args, fetcher: Fetcher, username: str) -> bool:
    if args.html:
        with open(args.html, "rb") as file:
            body = file.read(MAX_BYTES[PAGE] + 1)
        if len(body) > MAX_BYTES[PAGE]:
            raise ParseError(f"file bigger than {MAX_BYTES[PAGE]} bytes")
    else:
        body = collector.fetch_page(fetcher, username)
        if args.save_html:
            # Saved before parsing: a page that fails is the one worth keeping.
            args.save_html.mkdir(parents=True, exist_ok=True)
            target = args.save_html / f"{username}.html"
            target.write_bytes(body)
            print(f"{username}: page saved to {target}")

    page = parse_page(collector.decode_page(body), username)
    _print_page(username, page)
    if not page.posts:
        print(f"{username}: FAILED, nothing to store")
        return False

    ok = all(
        _photo_status(photo.url) == "allowed"
        for post in page.posts
        for photo in post.photos
    )
    if args.test_photo:
        photo = next((p for post in page.posts for p in post.photos), None)
        if photo is None:
            print(f"{username}: no photo to test")
        else:
            data = fetcher.get(photo.url, MEDIA).body
            info = inspect_image(data)
            print(
                f"{username}: test photo ok, {info.extension} "
                f"{info.width}x{info.height}, {len(data)} bytes"
            )
    return ok


def _dry_run(args, fetcher: Fetcher) -> int:
    code = EXIT_OK
    for username in args.channel:
        try:
            if not _dry_run_channel(args, fetcher, username):
                code = EXIT_FAILED
        except (
            collector.ChannelUnavailable, NetError, ParseError, ImageError, OSError,
        ) as error:
            print(f"{username}: FAILED, {type(error).__name__}: {error}", file=sys.stderr)
            code = EXIT_FAILED
    return code


def _collect(args, fetcher: Fetcher) -> int:
    # Imported here so that --dry-run needs neither settings nor a database.
    import psycopg

    try:
        from lguitou_api import config

        url = config.database_url()
        with psycopg.connect(url, autocommit=True, connect_timeout=10) as conn:
            if not db.try_run_lock(conn):
                print("ingest: another collector run is in progress", file=sys.stderr)
                return EXIT_FAILED
            storage = storage_from_env(args.data_dir / "images")
            # Before anything else: even a run with no channel deletes old posts.
            old = purge_old_posts(conn, storage)
            if old.posts or old.failures:
                print(f"ingest: older than 60 days, deleted {old.summary()}")
            if args.add:
                for username in args.channel:
                    status = db.register_channel(conn, username)
                    print(f"ingest: {username} is {status}")
            channels = db.active_channels(conn, args.channel or None, args.limit)
            missing = set(args.channel) - {channel.username for channel in channels}
            for username in sorted(missing):
                print(
                    f"ingest: {username} is not an active channel in the database "
                    "(use --add for a new one)",
                    file=sys.stderr,
                )
            if not channels:
                print("ingest: no active channel to read", file=sys.stderr)
                return EXIT_FAILED
            ok = collector.run(
                conn,
                fetcher,
                storage,
                channels,
                max_pages=args.max_pages,
                backfill_pages=args.backfill_pages,
                max_age_days=args.max_age_days,
            )
    except (ImportError, psycopg.Error, OSError, RuntimeError, ValueError) as error:
        print(f"ingest: {type(error).__name__}: {error}", file=sys.stderr)
        return EXIT_FAILED
    return EXIT_OK if ok and not missing and not old.failures else EXIT_FAILED


def _purge_pages(data_dir: Path) -> None:
    result = purge_saved_pages(data_dir)
    if result.removed:
        print(f"ingest: deleted {len(result.removed)} saved page(s) older than 7 days")
    for path, reason in result.failed:
        print(f"ingest: could not delete {path}: {reason}", file=sys.stderr)
    if purge_sample(data_dir / "sample" / SAMPLE_NAME):
        print("ingest: deleted the post sample older than 60 days")


def main(argv: list[str] | None = None, fetcher: Fetcher | None = None) -> int:
    # Arabic text must not crash a redirected Windows console.
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(encoding="utf-8", errors="replace")
    args = _parse_args(argv)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )

    # Every run, flood pause included: saved pages hold published phone numbers.
    _purge_pages(args.data_dir)

    cooldown = args.data_dir / "collector_cooldown"
    if not args.html:
        remaining = _cooldown_remaining(cooldown)
        if remaining > 0:
            print(
                f"ingest: FLOOD pause, wait {remaining:.0f} s before the next run",
                file=sys.stderr,
            )
            return EXIT_RATE_LIMITED

    fetcher = fetcher or Fetcher()
    try:
        return _dry_run(args, fetcher) if args.dry_run else _collect(args, fetcher)
    except RateLimited as error:
        _start_cooldown(cooldown, error.retry_after)
        print(f"ingest: FLOOD, run stopped: {error}", file=sys.stderr)
        return EXIT_RATE_LIMITED


if __name__ == "__main__":
    raise SystemExit(main())
