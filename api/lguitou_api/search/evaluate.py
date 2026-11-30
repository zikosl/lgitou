"""Photo search score on labelled test photos (docs/eval/README.md, Gate 1).

    python -m lguitou_api.search.evaluate --split dev --photos <private folder>

Gate 1: on exactly 200 photos of split=test with in_index=yes, the right
product is among the first 5 product groups for at least 140. Fewer than 200
photos: no Gate 1. Searches go through the same code as the application, on the
index as it was on the snapshot date. The database is only read: nothing is
logged and no quota applies. Only photo ids and counts are printed, and the ids
of wrong answers for dev only.
"""

import argparse
import csv
import json
import re
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

import psycopg

from lguitou_api.config import REPO_ROOT, database_url
from lguitou_api.search import images, settings
from lguitou_api.search.embed import Embedder, EmbedderUnavailable, load_embedder
from lguitou_api.search.nearest import ImageHit, nearest_images
from lguitou_api.search.results import Group, Tier, photo_results, tier_of

GATE_PHOTOS = 200
GATE_HITS = 140
TOP = 5
# Algeria has one time zone, without summer time.
ALGIERS = timezone(timedelta(hours=1))

COLUMNS = (
    "photo_id", "file_name", "crop_file", "split", "case_type", "source_type",
    "platform", "permission", "product_category", "product_note", "pii_removed",
    "collected_date", "in_index", "truth_posts", "same_source_image",
    "index_snapshot", "labeled_date", "notes",
)
_ALLOWED = {
    "split": {"dev", "test", "reserve", ""},
    "case_type": {"ad_overlay", "ad_cropped", "raw_photo"},
    "source_type": {"ad_screenshot", "seller_photo"},
    "platform": {"facebook", "instagram", "tiktok", "direct"},
    "permission": {"public_ad", "seller_ok"},
    "product_category": {"cat1", "cat2", "cat3", "cat4"},
    "pii_removed": {"yes", "no"},
    "in_index": {"yes", "no", "unsure", ""},
    "same_source_image": {"yes", "no", "unknown", ""},
}
_ID = re.compile(r"eval_[0-9]{4}")
_FILE = re.compile(r"eval_[0-9]{4}(?:_crop)?\.(?:jpg|png)")
_SNAPSHOT = re.compile(r"snap_([0-9]{4}-[0-9]{2}-[0-9]{2})")
_POST = re.compile(r"([a-z][a-z0-9_]{3,31})/([1-9][0-9]*)")


class LabelError(ValueError):
    """labels.csv cannot be used as it is."""


@dataclass(frozen=True)
class Label:
    photo_id: str
    file_name: str
    crop_file: str
    split: str
    case_type: str
    platform: str
    category: str
    in_index: str
    # (channel username, message id)
    truth: frozenset[tuple[str, int]]
    same_source: str
    snapshot: str


@dataclass(frozen=True)
class Answer:
    # Best tier shown, 5 when nothing was found or the search failed.
    tier: int
    # Rank (1..5) of the first right group in tiers 1 to 3, None when missed.
    rank: int | None = None
    error: str | None = None


def read_labels(path: Path) -> list[Label]:
    with open(path, encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if tuple(reader.fieldnames or ()) != COLUMNS:
            raise LabelError("the columns are not those of labels.template.csv")
        rows = list(reader)

    labels, problems, seen = [], [], set()
    for line, row in enumerate(rows, start=2):

        def wrong(reason: str) -> None:
            problems.append(f"line {line}: {reason}")

        if None in row or any(value is None for value in row.values()):
            wrong("wrong number of cells")
            continue
        row = {key: value.strip() for key, value in row.items()}
        for column, allowed in _ALLOWED.items():
            if row[column] not in allowed:
                wrong(f"value not allowed in {column}")
        if not _ID.fullmatch(row["photo_id"]) or row["photo_id"] in seen:
            wrong("photo_id invalid or repeated")
        seen.add(row["photo_id"])
        for column in ("file_name", "crop_file"):
            if not _FILE.fullmatch(row[column]) or not row[column].startswith(
                row["photo_id"]
            ):
                wrong(f"{column} does not follow the naming rule")
        if row["source_type"] == "seller_photo" and row["permission"] != "seller_ok":
            wrong("a seller photo needs permission=seller_ok")

        truth = set()
        for part in filter(None, row["truth_posts"].split("|")):
            match = _POST.fullmatch(part.strip().lower())
            if match:
                truth.add((match[1], int(match[2])))
            else:
                wrong("truth_posts is not channel/message_id")
        if row["split"] in ("dev", "test"):
            if row["in_index"] not in ("yes", "no"):
                wrong("dev and test need in_index yes or no")
            if (row["in_index"] == "yes") != bool(row["truth_posts"]):
                wrong("truth_posts is for in_index=yes, and only for it")
            if not _SNAPSHOT.fullmatch(row["index_snapshot"]):
                wrong("index_snapshot is not snap_YYYY-MM-DD")
            if row["pii_removed"] != "yes":
                wrong("personal data not removed")

        labels.append(
            Label(
                row["photo_id"], row["file_name"], row["crop_file"], row["split"],
                row["case_type"], row["platform"], row["product_category"],
                row["in_index"], frozenset(truth), row["same_source_image"],
                row["index_snapshot"],
            )
        )

    snapshots = {l.snapshot for l in labels if l.split in ("dev", "test")}
    if len(snapshots) > 1:
        problems.append("dev and test rows must share one index_snapshot")
    if problems:
        raise LabelError("\n".join(problems))
    return labels


def snapshot_time(snapshot: str) -> datetime:
    """The end of the snapshot day in Algiers."""
    match = _SNAPSHOT.fullmatch(snapshot)
    if not match:
        raise LabelError("index_snapshot is not snap_YYYY-MM-DD")
    try:
        day = datetime.strptime(match[1], "%Y-%m-%d")
    except ValueError:
        raise LabelError("index_snapshot is not a date") from None
    return day.replace(tzinfo=ALGIERS) + timedelta(days=1)


def missing_truth_posts(conn: psycopg.Connection, labels: Sequence[Label]) -> list[str]:
    """Ids of photos whose truth names a post the index does not hold."""
    missing = []
    for label in labels:
        for channel, message in sorted(label.truth):
            found = conn.execute(
                """
                SELECT EXISTS (
                    SELECT 1 FROM raw_posts p JOIN channels c ON c.id = p.channel_id
                    LEFT JOIN offer_images i ON i.raw_post_id = p.id
                    WHERE c.username = %(channel)s AND (
                        p.tg_message_id = %(message)s
                        OR i.tg_message_id = %(message)s
                    )
                )
                """,
                {"channel": channel, "message": message},
            ).fetchone()[0]
            if not found:
                missing.append(label.photo_id)
                break
    return missing


def _ranking_posts(
    conn: psycopg.Connection,
    group: Group,
    hits: Sequence[ImageHit],
    where: dict[int, tuple],
    thresholds: settings.Thresholds,
) -> set[tuple[str, int]]:
    """The post (and album message) of the photo that gave the group its rank."""
    scored = []
    for hit in hits:
        tier = tier_of(hit.similarity, hit.phash_distance, thresholds)
        product = where[hit.image_id][0]
        member = (
            hit.offer_id == group.offers[0].id
            if group.product_id is None
            else product == group.product_id
        )
        if member and tier is not None:
            scored.append((tier, -hit.similarity, hit.image_id))
    if not scored:
        return set()
    _, channel, post, message = where[min(scored)[2]]
    return {(channel, post), (channel, message)}


def search_one(
    conn: psycopg.Connection,
    embedder: Embedder,
    data: bytes,
    truth: frozenset[tuple[str, int]],
    as_of: datetime,
    thresholds: settings.Thresholds = settings.DEFAULT_THRESHOLDS,
) -> Answer:
    image = images.load_image(data)
    hits = nearest_images(
        conn,
        embedder.embed([image])[0],
        images.phash_bits(image),
        max_distance=thresholds.phash_max_distance,
        as_of=as_of,
    )
    # No category: a tier 4 listing is a miss whatever it holds.
    found = photo_results(conn, hits, None, thresholds, as_of)
    where = {
        row[0]: row[1:]
        for row in conn.execute(
            """
            SELECT i.id, o.product_id, c.username, p.tg_message_id, i.tg_message_id
            FROM offer_images i
            JOIN offers o ON o.id = i.offer_id
            JOIN raw_posts p ON p.id = o.raw_post_id
            JOIN channels c ON c.id = o.channel_id
            WHERE i.id = ANY (%s)
            """,
            ([hit.image_id for hit in hits],),
        )
    }
    for rank, group in enumerate(found.groups[:TOP], start=1):
        if group.tier <= Tier.SIMILAR and truth & _ranking_posts(
            conn, group, hits, where, thresholds
        ):
            return Answer(found.best_tier, rank)
    return Answer(found.best_tier)


def run_searches(
    conn: psycopg.Connection,
    embedder: Embedder,
    labels: Sequence[Label],
    photos: Path,
    *,
    cropped: bool = True,
    thresholds: settings.Thresholds = settings.DEFAULT_THRESHOLDS,
) -> dict[str, Answer]:
    """One answer per photo. A photo that cannot be searched is a miss."""
    answers = {}
    for label in labels:
        name = label.crop_file if cropped else label.file_name
        try:
            answers[label.photo_id] = search_one(
                conn, embedder, (photos / name).read_bytes(), label.truth,
                snapshot_time(label.snapshot), thresholds,
            )
        except psycopg.OperationalError:
            # The database is down: that says nothing about the search.
            raise
        except Exception as error:  # an error or a timeout counts as a miss
            answers[label.photo_id] = Answer(Tier.NOT_FOUND, error=type(error).__name__)
    return answers


def _share(hits: int, total: int) -> dict:
    return {"hits": hits, "total": total, "rate": round(hits / total, 4) if total else None}


def _hits(labels: Sequence[Label], answers: dict[str, Answer]) -> dict:
    return _share(sum(answers[l.photo_id].rank is not None for l in labels), len(labels))


def report(
    split: str,
    labels: Sequence[Label],
    answers: dict[str, Answer],
    uncropped: dict[str, Answer],
    no_threshold: dict[str, Answer],
) -> dict:
    present = [l for l in labels if l.in_index == "yes"]
    absent = [l for l in labels if l.in_index == "no"]
    score = _hits(present, answers)
    result = {
        "split": split,
        "top5": score,
        "errors": sum(answers[l.photo_id].error is not None for l in labels),
        "gate1": "not a gate run",
        "info": {
            key: {
                value: _hits([l for l in present if getattr(l, key) == value], answers)
                for value in sorted({getattr(l, key) for l in present})
            }
            for key in ("case_type", "platform", "category")
        },
        "uncropped": _hits(present, uncropped),
        "without_same_source": _hits(
            [l for l in present if l.same_source != "yes"], answers
        ),
        "no_threshold": _hits(present, no_threshold),
        # "Found it" shown, and the right post is not first.
        "wrong_same_product": sum(
            answers[l.photo_id].tier == 1 and answers[l.photo_id].rank != 1
            for l in present
        ),
        "absent": {
            "total": len(absent),
            "false_same": sum(answers[l.photo_id].tier == 1 for l in absent),
            "false_close": sum(answers[l.photo_id].tier == 2 for l in absent),
            "tiers": {
                str(t.value): sum(answers[l.photo_id].tier == t for l in absent)
                for t in Tier
            },
        },
    }
    if split == "test" and len(present) == GATE_PHOTOS:
        result["gate1"] = "pass" if score["hits"] >= GATE_HITS else "fail"
    return result


def evaluate(
    conn: psycopg.Connection,
    embedder: Embedder,
    labels: Sequence[Label],
    photos: Path,
    split: str,
) -> dict:
    chosen = [l for l in labels if l.split == split]
    loose = replace(settings.DEFAULT_THRESHOLDS, similar=-1.0)
    present = [l for l in chosen if l.in_index == "yes"]
    answers = run_searches(conn, embedder, chosen, photos)
    result = report(
        split,
        chosen,
        answers,
        run_searches(conn, embedder, present, photos, cropped=False),
        run_searches(conn, embedder, present, photos, thresholds=loose),
    )
    if split == "dev":
        result["missed"] = [
            l.photo_id for l in present if answers[l.photo_id].rank is None
        ]
    return result


def _commit() -> str:
    try:
        done = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT,
            capture_output=True, text=True, timeout=10, check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return done.stdout.strip()


def _stop(reason: str) -> int:
    print(f"eval: STOP, {reason}", file=sys.stderr)
    return 2


def main(argv: list[str] | None = None, embedder: Embedder | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m lguitou_api.search.evaluate")
    parser.add_argument("--split", choices=("dev", "test"), required=True)
    parser.add_argument("--photos", type=Path, help="private folder, outside the repository")
    parser.add_argument("--labels", type=Path, default=REPO_ROOT / "docs/eval/labels.csv")
    parser.add_argument("--database-url", help="the frozen copy of the index")
    parser.add_argument(
        "--runs", type=Path, default=REPO_ROOT / "docs/eval/runs.jsonl",
        help="one line of counts is added per run",
    )
    parser.add_argument(
        "--rules-approved", action="store_true",
        help="Mounir approved the rules: required for the test split",
    )
    args = parser.parse_args(argv)

    if not args.labels.is_file():
        return _stop(f"no labels file ({args.labels}). See docs/eval/README.md")
    try:
        labels = read_labels(args.labels)
    except (LabelError, UnicodeDecodeError, csv.Error) as error:
        return _stop(f"labels cannot be used:\n{error}")
    chosen = [l for l in labels if l.split == args.split]
    present = sum(l.in_index == "yes" for l in chosen)
    if args.split == "test":
        if present != GATE_PHOTOS:
            return _stop(
                f"Gate 1 needs exactly {GATE_PHOTOS} test photos with in_index=yes, "
                f"found {present}"
            )
        if not args.rules_approved:
            return _stop("the first test run needs Mounir's approval (--rules-approved)")
    elif not present:
        return _stop("no dev photo with in_index=yes")
    if args.photos is None or not args.photos.is_dir():
        return _stop("give the photo folder with --photos")
    if args.photos.resolve().is_relative_to(REPO_ROOT):
        return _stop("test photos must stay outside the repository")
    absent = [
        l.photo_id for l in chosen
        if not ((args.photos / l.file_name).is_file() and (args.photos / l.crop_file).is_file())
    ]
    if absent:
        return _stop(f"photo files missing for {len(absent)}: {', '.join(absent[:10])}")

    try:
        embedder = embedder or load_embedder()
        url = args.database_url or database_url()
        with psycopg.connect(url, autocommit=True, connect_timeout=10) as conn:
            conn.execute("SET default_transaction_read_only = on")
            lost = missing_truth_posts(conn, chosen)
            if lost:
                return _stop(
                    f"truth posts not in this index for {len(lost)}: "
                    f"{', '.join(lost[:10])}"
                )
            result = evaluate(conn, embedder, labels, args.photos, args.split)
    except (EmbedderUnavailable, ImportError, psycopg.Error, RuntimeError, OSError) as error:
        print(f"eval: {type(error).__name__}: {error}", file=sys.stderr)
        return 1

    run = {
        "date": datetime.now(ALGIERS).isoformat(timespec="seconds"),
        "commit": _commit(),
        "model": getattr(embedder, "name", type(embedder).__name__),
        "thresholds": vars(settings.DEFAULT_THRESHOLDS),
        "snapshot": chosen[0].snapshot,
        **result,
    }
    print(json.dumps(run, ensure_ascii=False, indent=2))
    run.pop("missed", None)
    args.runs.parent.mkdir(parents=True, exist_ok=True)
    with open(args.runs, "a", encoding="utf-8", newline="\n") as file:
        file.write(json.dumps(run, ensure_ascii=False) + "\n")
    return 1 if result["gate1"] == "fail" else 0


if __name__ == "__main__":
    raise SystemExit(main())
