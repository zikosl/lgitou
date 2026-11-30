"""Take real posts from saved pages for the extraction tests (0004, S2).

    python -S scripts/venv_run.py lguitou_ingest.sample --count 30

The posts hold phone numbers as published. They stay in the data folder (never in
git, never uploaded) and are deleted after 60 days with :func:`purge_sample`.
Only counts are printed, never the text.
"""

import argparse
import json
import re
from collections.abc import Iterable
from datetime import datetime, timedelta, timezone
from pathlib import Path

from lguitou_ingest import collector
from lguitou_ingest.masking import mask_for_llm
from lguitou_ingest.parser import ParseError, parse_page

REPO_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_NAME = "posts.jsonl"
SAMPLE_MAX_AGE = timedelta(days=60)
# A mobile number that survived masking, whatever separates its digits.
_LEFT_BEHIND = re.compile(r"(?:\+?213|0)[ .\-_/]*[567](?:[ .\-_/]*[0-9]){8}")


def pick(per_channel: dict[str, list[dict]], count: int) -> list[dict]:
    """Take ``count`` posts, one channel after the other, newest first."""
    queues = {
        name: sorted(posts, key=lambda post: post["posted_at"])
        for name, posts in sorted(per_channel.items())
    }
    chosen: list[dict] = []
    while len(chosen) < count and any(queues.values()):
        for queue in queues.values():
            if queue and len(chosen) < count:
                chosen.append(queue.pop())
    return chosen


def read_pages(pages: Path) -> dict[str, list[dict]]:
    """Posts with a text, for each saved page ``<channel>.html``."""
    found: dict[str, list[dict]] = {}
    for path in sorted(pages.glob("*.html")):
        page = parse_page(collector.decode_page(path.read_bytes()), path.stem)
        found[path.stem] = [
            {
                "channel": path.stem,
                "message_id": post.message_id,
                "posted_at": post.posted_at.isoformat(),
                "photos": len(post.photos),
                "body": post.body,
            }
            for post in page.posts
            if post.body
        ]
    return found


def left_behind(texts: Iterable[str]) -> int:
    """Number of texts where a mobile number is still readable after masking."""
    return sum(bool(_LEFT_BEHIND.search(mask_for_llm(text).text)) for text in texts)


def purge_sample(path: Path, *, now: datetime | None = None) -> bool:
    """Delete the sample once its oldest copy date is 60 days old."""
    try:
        written = path.stat().st_mtime
    except FileNotFoundError:
        return False
    if written > ((now or datetime.now(timezone.utc)) - SAMPLE_MAX_AGE).timestamp():
        return False
    path.unlink()
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m lguitou_ingest.sample")
    parser.add_argument("--data-dir", type=Path, default=REPO_ROOT / "data")
    parser.add_argument("--count", type=int, default=30)
    args = parser.parse_args(argv)

    target = args.data_dir / "sample" / SAMPLE_NAME
    if purge_sample(target):
        print("sample: deleted a sample older than 60 days")
    try:
        per_channel = read_pages(args.data_dir / "pages")
    except ParseError as error:
        print(f"sample: FAILED, {error}")
        return 1
    chosen = pick(per_channel, args.count)
    if len(chosen) < args.count:
        print(f"sample: FAILED, only {len(chosen)} post(s) with text")
        return 1

    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, "w", encoding="utf-8", newline="\n") as file:
        for post in chosen:
            file.write(json.dumps(post, ensure_ascii=False) + "\n")

    for name, posts in per_channel.items():
        taken = sum(post["channel"] == name for post in chosen)
        print(f"{name}: {len(posts)} with text, {taken} taken")
    masked = [mask_for_llm(post["body"]) for post in chosen]
    print(f"sample: {len(chosen)} posts written to {target}")
    print(
        "masking: "
        f"{sum(bool(m.contacts.phones) for m in masked)} posts with a phone, "
        f"{sum(m.names for m in masked)} name span(s), "
        f"{left_behind(post['body'] for post in chosen)} post(s) with a mobile left"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
