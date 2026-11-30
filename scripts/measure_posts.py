"""Measure how the collected posts write prices and albums (queue task G6).

    py -3.12 -S scripts/venv_run.py scripts.measure_posts [--sheets DIR]

Reads the local database. Prints counts only, never contents.

--sheets DIR also draws numbered contact sheets for a person to look at, since
two questions need eyes: is a price written inside the picture only, and does an
album show several products? DIR must be inside data/ (not in git).
"""

import argparse
import io
import re
from pathlib import Path

import psycopg

from lguitou_api.config import REPO_ROOT, database_url
from lguitou_ingest import answer, rules
from lguitou_ingest.masking import mask_for_llm, plain_form

# Posts drawn on the sheets.
UNPRICED_SAMPLE = 36
ALBUM_SAMPLE = 24
TILE = 260

_DINAR = r"(?:دج|د\.ج|دينار|(?:da|dzd|dinars?)(?![a-z]))"
_NOTATIONS = (
    ("thousands (alf: centimes)", rf"[0-9][ ]?(?:الف|الاف|alf|mille)(?![a-zء-ي])(?![ ]?{_DINAR})"),
    ("thousands of dinars", rf"[0-9][ ]?(?:الف|الاف|alf|mille)[ ]?{_DINAR}"),
    ("dinars", rf"[0-9][ ]?{_DINAR}"),
    ("million or centimes", r"[0-9][ ]?(?:مليون|ملاين|ملايين|سنتيم|millions?|centimes?)"),
    ("price word, bare number", rf"{rules._MARKER}[0-9]+(?![0-9 ]*(?:{_DINAR}|الف|الاف))"),
)


def notations(body: str) -> set[str]:
    plain = plain_form(mask_for_llm(body).text)
    return {name for name, pattern in _NOTATIONS if re.search(pattern, plain, re.IGNORECASE)}


def read_posts(conn: psycopg.Connection) -> list[tuple]:
    """(post id, channel, body, photo keys, price read by the rules)."""
    return conn.execute(
        "SELECT p.id, c.username, coalesce(p.body, ''), "
        "ARRAY(SELECT i.storage_key FROM offer_images i WHERE i.raw_post_id = p.id "
        "AND i.storage_key IS NOT NULL ORDER BY i.image_no), "
        "EXISTS (SELECT 1 FROM offers o WHERE o.raw_post_id = p.id "
        "AND o.price_dzd IS NOT NULL) "
        "FROM raw_posts p JOIN channels c ON c.id = p.channel_id "
        "ORDER BY md5(p.id::text)"
    ).fetchall()


def share(part: int, whole: int) -> str:
    return f"{part}/{whole} ({100 * part / whole:.0f}%)" if whole else "0/0"


def report(posts: list[tuple]) -> None:
    channels = sorted({post[1] for post in posts})
    for name in [None, *channels]:
        chosen = [p for p in posts if name is None or p[1] == name]
        photos = [p for p in chosen if p[3]]
        albums = [p for p in chosen if len(p[3]) > 1]
        priced = [p for p in chosen if p[4]]
        written = [notations(p[2]) for p in chosen]
        with_price = sum(bool(found) for found in written)
        print(f"== {name or 'all channels'}: {len(chosen)} posts")
        print(f"  with photo {share(len(photos), len(chosen))}")
        print(f"  albums (2+ photos) {share(len(albums), len(photos))} of photo posts")
        print(f"  price read from the text {share(len(priced), len(chosen))}")
        print(f"  a price notation in the text {share(with_price, len(chosen))}")
        for label, _ in _NOTATIONS:
            count = sum(label in found for found in written)
            print(f"    {label}: {share(count, with_price)} of posts with a notation")


def sheet(rows: list[tuple[int, list[str]]], per_row: int, target: Path) -> None:
    """One line of tiles per entry, or a grid when each entry has one picture."""
    from PIL import Image, ImageDraw

    root = REPO_ROOT / "data" / "images"
    cells = []
    for number, keys in rows:
        cells.append([(number, key) for key in keys[:per_row]])
    if all(len(line) == 1 for line in cells):
        flat = [line[0] for line in cells]
        cells = [flat[i : i + per_row] for i in range(0, len(flat), per_row)]
    canvas = Image.new("RGB", (TILE * per_row, TILE * len(cells)), "white")
    draw = ImageDraw.Draw(canvas)
    for y, line in enumerate(cells):
        for x, (number, key) in enumerate(line):
            picture = Image.open(io.BytesIO((root / key).read_bytes())).convert("RGB")
            picture.thumbnail((TILE - 4, TILE - 4))
            canvas.paste(picture, (x * TILE + 2, y * TILE + 2))
            draw.rectangle((x * TILE, y * TILE, x * TILE + 34, y * TILE + 16), "black")
            draw.text((x * TILE + 3, y * TILE + 2), str(number), "white")
        draw.line((0, y * TILE, TILE * per_row, y * TILE), "red", 3)
    canvas.save(target, "JPEG", quality=85)
    print(f"sheet: {target.name}")


def sheets(posts: list[tuple], directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    unpriced = [p for p in posts if p[3] and not notations(p[2])]
    print(f"photo posts without a price notation: {len(unpriced)}")
    unpriced = unpriced[:UNPRICED_SAMPLE]
    # Channel of each tile number, to read the sheets channel by channel.
    for name in sorted({p[1] for p in unpriced}):
        print(f"  {name}: {[n for n, p in enumerate(unpriced, 1) if p[1] == name]}")
    rows = [(number, p[3][:1]) for number, p in enumerate(unpriced, 1)]
    for start in range(0, len(rows), 12):
        sheet(rows[start : start + 12], 4, directory / f"unpriced-{start // 12 + 1}.jpg")
    albums = [p for p in posts if len(p[3]) > 1][:ALBUM_SAMPLE]
    rows = [(number, p[3]) for number, p in enumerate(albums, 1)]
    for start in range(0, len(rows), 8):
        sheet(rows[start : start + 8], 6, directory / f"albums-{start // 8 + 1}.jpg")
    print(f"sampled: {len(unpriced)} unpriced photo posts, {len(albums)} albums")
    print("albums with their photo counts:", [len(p[3]) for p in albums])


def main() -> int:
    parser = argparse.ArgumentParser(prog="scripts.measure_posts")
    parser.add_argument("--sheets", type=Path)
    args = parser.parse_args()
    if args.sheets and not args.sheets.resolve().is_relative_to(REPO_ROOT / "data"):
        parser.error("--sheets must be inside data/")
    with psycopg.connect(database_url(), autocommit=True) as conn:
        conn.execute("SET default_transaction_read_only = on")
        posts = read_posts(conn)
    report(posts)
    if args.sheets:
        sheets(posts, args.sheets)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
