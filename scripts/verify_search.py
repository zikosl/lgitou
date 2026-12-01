"""Start the API on the local database and search it for real.

    py -3.12 -S scripts/venv_run.py scripts.verify_search [--embed-process]

By name: words taken from the collected titles. By photo: collected photos made
to look like a screenshot (cut to 80 percent, shrunk, saved again), which must
bring back the offer they come from. This checks that the stack works on real
data. It is NOT the Gate 1 measure: the pictures come from the index itself.

Only counts and times are printed, never contents.
"""

import io
import json
import math
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import psycopg
from PIL import Image

from lguitou_api.config import REPO_ROOT, database_url

PORT = 8765
EMBED_PORT = 8766
PHOTOS = 60
WORDS = 15


def call(path: str, data: bytes | None = None) -> tuple[int, dict, float]:
    request = urllib.request.Request(
        f"http://127.0.0.1:{PORT}{path}",
        data=data,
        headers={"Content-Type": "image/jpeg"} if data else {},
    )
    start = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            body, status = response.read(), response.status
    except urllib.error.HTTPError as error:
        body, status = error.read(), error.code
    took = time.monotonic() - start
    return status, json.loads(body) if body.startswith(b"{") else {}, took


def screenshot_of(data: bytes) -> bytes:
    picture = Image.open(io.BytesIO(data)).convert("RGB")
    width, height = picture.size
    picture = picture.crop(
        (width // 10, height // 10, width - width // 10, height - height // 10)
    )
    picture.thumbnail((480, 480))
    saved = io.BytesIO()
    picture.save(saved, "JPEG", quality=70)
    return saved.getvalue()


def by_name(conn: psycopg.Connection) -> int:
    """A word of a title must find offers. Returns the number of failures."""
    titles = conn.execute(
        "SELECT id, title_norm FROM offers WHERE title_norm IS NOT NULL "
        "AND status = 'active' ORDER BY md5(id::text)"
    ).fetchall()
    words: dict[str, None] = {}
    for _, title in titles:
        word = max(title.split(), key=len, default="")
        if len(word) >= 4:
            words.setdefault(word)
        if len(words) == WORDS:
            break
    found = offers = 0
    for word in words:
        status, body, _ = call(f"/search/text?q={urllib.parse.quote(word)}")
        if status == 200 and body["offers_count"]:
            found += 1
            offers += body["offers_count"]
    print(f"search by name: {found}/{len(words)} words found offers, {offers} in all")
    return len(words) - found if words else 1


def by_photo(conn: psycopg.Connection) -> int:
    rows = conn.execute(
        "SELECT i.storage_key, i.offer_id, o.product_id FROM offer_images i "
        "JOIN offers o ON o.id = i.offer_id "
        "WHERE i.clip_emb IS NOT NULL AND o.status = 'active' "
        "AND o.posted_at > now() - interval '30 days' "
        "ORDER BY md5(i.id::text) LIMIT %s",
        (PHOTOS,),
    ).fetchall()
    first = anywhere = 0
    tiers: dict[int, int] = {}
    times = []
    for key, offer, product in rows:
        data = (REPO_ROOT / "data" / "images" / key).read_bytes()
        status, body, took = call("/search/photo", screenshot_of(data))
        times.append(took)
        if status != 200:
            print(f"search by photo: HTTP {status} {body.get('detail')}")
            return len(rows)
        tiers[body["best_tier"]] = tiers.get(body["best_tier"], 0) + 1
        hits = [
            group
            for group in body["groups"][:5]
            if (product is not None and group["product_id"] == product)
            or any(o["id"] == offer for o in group["offers"])
        ]
        anywhere += bool(hits)
        first += bool(hits) and hits[0] is body["groups"][0]
    if not rows:
        print("search by photo: no indexed photo")
        return 1
    later = sorted(times[1:]) or times
    print(
        f"search by photo: {len(rows)} altered photos, source first {first}, "
        f"in the top 5 groups {anywhere}, best tiers {dict(sorted(tiers.items()))}"
    )
    # Nearest rank: the time 95 percent of the calls stay under.
    p95 = later[math.ceil(0.95 * len(later)) - 1]
    print(
        f"time: first call (model loading) {times[0]:.1f} s, then median "
        f"{later[len(later) // 2]:.2f} s, p95 {p95:.2f} s (n={len(later)}, local, "
        "no mobile network)"
    )
    return len(rows) - anywhere


def start(*module: str, env: dict | None = None) -> subprocess.Popen:
    return subprocess.Popen(
        [sys.executable, "-S", str(REPO_ROOT / "scripts" / "venv_run.py"), *module],
        cwd=REPO_ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def answers(port: int, path: str) -> bool:
    for _ in range(240):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5):
                return True
        except OSError:
            time.sleep(0.5)
    return False


def main(argv: list[str] | None = None) -> int:
    """``--embed-process``: the model in its own process, not inside the API."""
    argv = sys.argv[1:] if argv is None else argv
    # No login: this checks the search itself, on this machine.
    environment = {**os.environ, "APP_ENV": "local", "ACCOUNTS": "off"}
    processes = []
    try:
        if "--embed-process" in argv:
            processes.append(
                start("lguitou_api.search.embed_server", "--port", str(EMBED_PORT))
            )
            if not answers(EMBED_PORT, "/info"):
                raise SystemExit("verify: the embedding process never answered")
            environment["EMBED_URL"] = f"http://127.0.0.1:{EMBED_PORT}"
            print("embedding: own process")
        else:
            environment.pop("EMBED_URL", None)
        processes.append(
            start(
                "uvicorn", "lguitou_api.main:app", "--host", "127.0.0.1",
                "--port", str(PORT), env=environment,
            )
        )
        if not answers(PORT, "/health"):
            raise SystemExit("verify: the API never answered")
        with psycopg.connect(database_url(), autocommit=True) as conn:
            counts = conn.execute(
                "SELECT count(*), count(price_dzd), count(title) FROM offers "
                "WHERE status = 'active'"
            ).fetchone()
            print("offers: {} active, {} priced, {} titled".format(*counts))
            name_misses = by_name(conn)
            photo_misses = by_photo(conn)
    finally:
        for process in reversed(processes):
            process.terminate()
            process.wait(timeout=30)
    print(f"verify: name misses {name_misses}, photo misses {photo_misses}")
    return 1 if name_misses or photo_misses else 0


if __name__ == "__main__":
    raise SystemExit(main())
