"""Check candidate public channels on t.me/s without keeping their content.

Reads usernames from a CSV (column ``username``) and writes one line of
metadata per channel. Post text, phone numbers and images are never printed
or saved: only counts and dates leave this script (decision 0004, point B).

    python scripts/verify_channels.py docs/channels/candidates.csv out.csv
"""

import argparse
import csv
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ingest"))

from lguitou_ingest.channels import InvalidChannel, parse_channel_ref  # noqa: E402
from lguitou_ingest.htmltree import parse_tree, text_of, walk  # noqa: E402
from lguitou_ingest.net import (  # noqa: E402
    PAGE,
    Fetcher,
    NetError,
    RateLimited,
    RedirectRefused,
)
from lguitou_ingest.parser import ParseError, parse_page  # noqa: E402

# Words that help to guess the category. Counted per post, never reported.
CATEGORY_WORDS = {
    "cat1": (
        "مطبخ", "منزل", "أواني", "اواني", "خلاط", "طنجرة", "فراش", "ديكور",
        "cuisine", "maison", "mixeur", "blender", "menager", "ménager",
    ),
    "cat2": (
        "تجميل", "بشرة", "شعر", "عطر", "عطور", "مكياج", "كريم", "سيروم",
        "cosmet", "beaute", "beauté", "parfum", "maquillage", "creme", "crème",
    ),
    "cat3": (
        "هاتف", "شاحن", "سماعات", "كابل", "اكسسوار", "إكسسوار", "بلوتوث",
        "chargeur", "ecouteur", "écouteur", "airpods", "iphone", "samsung",
        "bluetooth", "accessoire",
    ),
    "cat4": (
        "ملابس", "حذاء", "أحذية", "احذية", "سبرديلة", "تريكو", "قميص", "فستان",
        "سروال", "pointure", "taille", "basket", "chaussure", "vetement",
        "vêtement", "pull", "survet",
    ),
}

# Signs that prices or places are Algerian. Reported as a number of posts.
ALGERIA = re.compile(
    r"دج|\bDA\b|\bDZD\b|\+213|\b0[567]\d{8}\b|الجزائر|ولاية|wilaya|alg[eé]rie|"
    r"العلمة|وهران|سطيف|قسنطينة|تبسة|el ?eulma|oran|setif|sétif|constantine|alger\b",
    re.IGNORECASE,
)
WHOLESALE = re.compile(r"جملة|بالجملة|\bgros\b|grossiste|\bjomla\b|demi[- ]gros", re.IGNORECASE)
DIGITS = re.compile(r"[0-9٠-٩][0-9٠-٩ .\-]{5,}[0-9٠-٩]")

FIELDS = (
    "username", "category_guess", "status", "title", "subscribers",
    "posts_on_page", "posts_with_photo", "newest_post", "age_days",
    "algeria_posts", "wholesale_posts", "cat1_hits", "cat2_hits",
    "cat3_hits", "cat4_hits", "detail",
)


def mask_digits(text: str) -> str:
    return DIGITS.sub("[num]", " ".join(text.split()))[:80]


def header_info(html: str) -> tuple[str, str]:
    """Channel title (digits masked) and subscriber counter, when present."""
    title = subscribers = ""
    root = parse_tree(html)
    for node in walk(root):
        if not title and "tgme_channel_info_header_title" in node.classes:
            title = mask_digits(text_of(node))
        if "tgme_channel_info_counter" in node.classes:
            value = " ".join(text_of(node).split())
            if "subscriber" in value or "member" in value:
                subscribers = value[:40]
    return title, subscribers


def summarize(html: str, username: str, now: datetime) -> dict:
    page = parse_page(html, username)
    title, subscribers = header_info(html)
    bodies = [(post.body or "").lower() for post in page.posts]
    newest = max((post.posted_at for post in page.posts), default=None)
    row = {
        "status": "ok" if page.posts else "empty",
        "title": title,
        "subscribers": subscribers,
        "posts_on_page": len(page.posts),
        "posts_with_photo": sum(1 for post in page.posts if post.photos),
        "newest_post": newest.date().isoformat() if newest else "",
        "age_days": (now - newest).days if newest else "",
        "algeria_posts": sum(1 for body in bodies if ALGERIA.search(body)),
        "wholesale_posts": sum(1 for body in bodies if WHOLESALE.search(body)),
        "detail": mask_digits("; ".join(page.warnings)),
    }
    for category, words in CATEGORY_WORDS.items():
        row[f"{category}_hits"] = sum(
            1 for body in bodies if any(word in body for word in words)
        )
    return row


def check(fetcher: Fetcher, username: str, now: datetime) -> dict:
    url = f"https://t.me/s/{username}"
    try:
        response = fetcher.get(
            url,
            PAGE,
            allow_redirect=lambda target: target.rstrip("/").lower().endswith(f"/s/{username}"),
        )
        return summarize(response.body.decode("utf-8", errors="replace"), username, now)
    except RedirectRefused:
        return {"status": "no_preview", "detail": "redirected away from /s/"}
    except ParseError as error:
        return {"status": "parse_error", "detail": mask_digits(str(error))}
    except NetError as error:
        return {"status": "net_error", "detail": mask_digits(str(error))}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidates", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--limit", type=int, default=100)
    args = parser.parse_args(argv)

    with args.candidates.open(encoding="utf-8-sig", newline="") as handle:
        candidates = list(csv.DictReader(handle))

    fetcher = Fetcher(page_interval=4.0)
    now = datetime.now(timezone.utc)
    seen: set[str] = set()
    code = 0
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, FIELDS)
        writer.writeheader()
        for candidate in candidates[: args.limit]:
            raw = (candidate.get("username") or "").strip()
            try:
                username = parse_channel_ref(raw)
            except InvalidChannel:
                print(f"{raw!r}: refused (not a public username)")
                continue
            if username in seen:
                continue
            seen.add(username)
            try:
                row = check(fetcher, username, now)
            except RateLimited as error:
                print(f"FLOOD: stopping, wait {error.retry_after:.0f} s")
                code = 3
                break
            row["username"] = username
            row["category_guess"] = candidate.get("category_guess", "")
            writer.writerow(row)
            handle.flush()
            print(
                f"{username}: {row['status']} posts={row.get('posts_on_page', '')} "
                f"newest={row.get('newest_post', '')} dz={row.get('algeria_posts', '')}"
            )
    return code


if __name__ == "__main__":
    sys.exit(main())
