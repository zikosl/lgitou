"""The Gate 1 script, with synthetic photos and a fake embedder."""

import csv
import json
from datetime import datetime, timedelta, timezone

import pytest

pytest.importorskip("PIL")
pytest.importorskip("imagehash")

from search_helpers import Catalog, FakeEmbedder, encoded, picture  # noqa: E402

from lguitou_api.config import REPO_ROOT  # noqa: E402
from lguitou_api.search import evaluate  # noqa: E402
from lguitou_api.search.cluster import cluster_offers  # noqa: E402
from lguitou_api.search.index import index_images  # noqa: E402

TODAY = datetime.now(evaluate.ALGIERS).date()
SNAPSHOT = f"snap_{TODAY.isoformat()}"


def row(number, *, split="dev", in_index="yes", truth="", **values):
    photo = f"eval_{number:04d}"
    return {
        "photo_id": photo,
        "file_name": f"{photo}.png",
        "crop_file": f"{photo}_crop.png",
        "split": split,
        "case_type": "raw_photo",
        "source_type": "seller_photo",
        "platform": "direct",
        "permission": "seller_ok",
        "product_category": "cat1",
        "product_note": "synthetic",
        "pii_removed": "yes",
        "collected_date": "2026-11-30",
        "in_index": in_index,
        "truth_posts": truth,
        "same_source_image": "no" if in_index == "yes" else "",
        "index_snapshot": SNAPSHOT,
        "labeled_date": "2026-11-30",
        "notes": "",
        **values,
    }


def write_csv(path, rows, columns=evaluate.COLUMNS):
    with open(path, "w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return path


def test_the_template_has_the_expected_columns():
    header = (REPO_ROOT / "docs/eval/labels.template.csv").read_text("utf-8-sig")

    assert tuple(header.splitlines()[0].split(",")) == evaluate.COLUMNS


def test_labels_are_read(tmp_path):
    path = write_csv(
        tmp_path / "labels.csv",
        [row(1, truth="Canal_Test_1/3|canal_test_2/7"), row(2, in_index="no")],
    )

    first, second = evaluate.read_labels(path)

    assert first.truth == {("canal_test_1", 3), ("canal_test_2", 7)}
    assert second.truth == frozenset()


@pytest.mark.parametrize(
    ("rows", "reason"),
    [
        ([row(1)], "truth_posts"),
        ([row(1, in_index="no", truth="canal_test_1/3")], "truth_posts"),
        ([row(1, in_index="unsure")], "yes or no"),
        ([row(1, truth="https://t.me/canal/3")], "channel/message_id"),
        ([row(1, truth="canal_test_1/3", split="train")], "split"),
        ([row(1, truth="canal_test_1/3", permission="public_ad")], "seller_ok"),
        ([row(1, truth="canal_test_1/3", pii_removed="no")], "personal data"),
        ([row(1, truth="canal_test_1/3", crop_file="../x.png")], "crop_file"),
        ([row(1, truth="canal_test_1/3")] * 2, "repeated"),
        (
            [row(1, truth="canal_test_1/3"),
             row(2, truth="canal_test_1/3", index_snapshot="snap_2026-01-01")],
            "one index_snapshot",
        ),
    ],
)
def test_wrong_labels_are_refused(tmp_path, rows, reason):
    path = write_csv(tmp_path / "labels.csv", rows)

    with pytest.raises(evaluate.LabelError, match=reason):
        evaluate.read_labels(path)


def test_other_columns_are_refused(tmp_path):
    path = write_csv(tmp_path / "labels.csv", [], columns=("photo_id",))

    with pytest.raises(evaluate.LabelError, match="columns"):
        evaluate.read_labels(path)


def test_the_snapshot_ends_at_midnight_in_algiers():
    assert evaluate.snapshot_time("snap_2026-11-30") == datetime(
        2026, 11, 30, 23, 0, tzinfo=timezone.utc
    )
    with pytest.raises(evaluate.LabelError):
        evaluate.snapshot_time("snap_2026-02-30")


@pytest.fixture
def shop(db, tmp_path):
    """Three indexed products, and the folder of test photos."""
    catalog = Catalog(db)
    for seed in (1, 2, 3):
        post = catalog.post(catalog.channel())
        offer = catalog.offer(post)
        catalog.photo(post, encoded(picture(seed)), offer=offer)
    index_images(db, catalog.read, FakeEmbedder())
    cluster_offers(db)
    folder = tmp_path / "photos"
    folder.mkdir()
    return catalog, folder


def truth(seed):
    """Post of the product made from picture(seed): channel n, message n."""
    return f"canal_test_{seed}/{seed}"


def photos(folder, *seeds):
    for number, seed in enumerate(seeds, start=1):
        data = b"broken" if seed is None else encoded(picture(seed))
        for name in (f"eval_{number:04d}.png", f"eval_{number:04d}_crop.png"):
            (folder / name).write_bytes(data)


def run(db, tmp_path, folder, rows, split="dev"):
    labels = evaluate.read_labels(write_csv(tmp_path / "labels.csv", rows))
    return evaluate.evaluate(db, FakeEmbedder(), labels, folder, split)


def test_hits_misses_and_absent_products(db, shop, tmp_path):
    _, folder = shop
    # found / wrong truth / unreadable / absent but identical / absent
    photos(folder, 1, 2, None, 3, 77)
    rows = [
        row(1, truth=truth(1)),
        row(2, truth=truth(3), case_type="ad_overlay"),
        row(3, truth=truth(3), same_source_image="yes"),
        row(4, in_index="no"),
        row(5, in_index="no"),
    ]

    result = run(db, tmp_path, folder, rows)

    assert result["top5"] == {"hits": 1, "total": 3, "rate": 0.3333}
    assert result["missed"] == ["eval_0002", "eval_0003"]
    assert result["errors"] == 1 and result["gate1"] == "not a gate run"
    assert result["info"]["case_type"]["ad_overlay"]["hits"] == 0
    assert result["info"]["case_type"]["raw_photo"] == {
        "hits": 1, "total": 2, "rate": 0.5
    }
    assert result["without_same_source"]["total"] == 2
    assert result["wrong_same_product"] == 1
    assert result["absent"]["total"] == 2 and result["absent"]["false_same"] == 1
    # Without the similarity floor, all three products of this small shop rank in
    # the first five: only the unreadable photo stays missed.
    assert result["no_threshold"]["hits"] == 2


def test_a_hit_below_the_similarity_floor_is_a_miss(db, shop, tmp_path):
    _, folder = shop
    photos(folder, 77)

    result = run(db, tmp_path, folder, [row(1, truth=truth(1))])

    assert result["top5"]["hits"] == 0 and result["no_threshold"]["hits"] == 1


def test_the_uncropped_photo_is_scored_apart(db, shop, tmp_path):
    _, folder = shop
    photos(folder, 1)
    (folder / "eval_0001.png").write_bytes(encoded(picture(77)))

    result = run(db, tmp_path, folder, [row(1, truth=truth(1))])

    assert result["top5"]["hits"] == 1 and result["uncropped"]["hits"] == 0


def test_the_index_is_seen_as_it_was_on_the_snapshot_day(db, shop, tmp_path):
    _, folder = shop
    photos(folder, 1)
    # 70 days old today, 10 days old on the day of the snapshot.
    db.execute("UPDATE offers SET posted_at = now() - interval '70 days'")
    snapshot = f"snap_{(TODAY - timedelta(days=60)).isoformat()}"
    rows = [row(1, truth=truth(1), index_snapshot=snapshot)]

    assert run(db, tmp_path, folder, rows)["top5"]["hits"] == 1


def test_an_album_photo_message_counts(db, shop, tmp_path):
    catalog, folder = shop
    photos(folder, 1)
    db.execute("UPDATE offer_images SET tg_message_id = 9 WHERE raw_post_id = 1")

    result = run(db, tmp_path, folder, [row(1, truth="canal_test_1/9")])

    assert result["top5"]["hits"] == 1


def test_rank_six_is_a_miss(db, tmp_path):
    catalog = Catalog(db)
    # Six ungrouped offers show the same picture. At equal similarity the newest
    # comes first, so the oldest is sixth.
    for days in (1, 2, 3, 4, 5, 6):
        post = catalog.post(catalog.channel(), days_old=days)
        offer = catalog.offer(post)
        catalog.photo(post, encoded(picture(1)), offer=offer)
    index_images(db, catalog.read, FakeEmbedder())
    folder = tmp_path / "photos"
    folder.mkdir()
    photos(folder, 1, 1)
    rows = [row(1, truth="canal_test_5/5"), row(2, truth="canal_test_6/6")]

    result = run(db, tmp_path, folder, rows)

    assert result["missed"] == ["eval_0002"]


def _gate(hits):
    labels = [
        evaluate.Label(
            f"eval_{n:04d}", "a", "b", "test", "raw_photo", "direct", "cat1", "yes",
            frozenset(), "no", SNAPSHOT,
        )
        for n in range(200)
    ]
    answers = {
        l.photo_id: evaluate.Answer(1, 1 if n < hits else None)
        for n, l in enumerate(labels)
    }
    return evaluate.report("test", labels, answers, answers, answers), labels, answers


@pytest.mark.parametrize(("hits", "verdict"), [(140, "pass"), (139, "fail")])
def test_gate_one_needs_140_of_200(hits, verdict):
    assert _gate(hits)[0]["gate1"] == verdict


def test_less_than_200_photos_is_never_a_gate_run():
    _, labels, answers = _gate(199)

    result = evaluate.report("test", labels[:199], answers, answers, answers)

    assert result["gate1"] == "not a gate run"


@pytest.fixture
def command(tmp_path, shop, test_database):
    _, folder = shop
    photos(folder, 1)
    runs = tmp_path / "runs.jsonl"

    def call(rows, *extra, split="dev"):
        labels = write_csv(tmp_path / "labels.csv", rows)
        return evaluate.main(
            [
                "--split", split, "--labels", str(labels), "--photos", str(folder),
                "--database-url", test_database, "--runs", str(runs), *extra,
            ],
            embedder=FakeEmbedder(),
        )

    call.runs = runs
    return call


def test_the_command_records_the_run_and_writes_nothing_else(db, command, capsys):
    assert command([row(1, truth=truth(1))]) == 0

    output = json.loads(capsys.readouterr().out)
    assert output["top5"]["hits"] == 1 and output["snapshot"] == SNAPSHOT
    recorded = json.loads(command.runs.read_text("utf-8"))
    assert recorded["commit"] and recorded["thresholds"]["same_product"] == 0.9
    assert "missed" not in recorded
    assert db.execute("SELECT count(*) FROM searches").fetchone()[0] == 0


@pytest.mark.parametrize("extra", [(), ("--rules-approved",)])
def test_the_command_stops_below_200_test_photos(command, capsys, extra):
    assert command([row(1, truth=truth(1), split="test")], *extra, split="test") == 2

    assert "exactly 200" in capsys.readouterr().err
    assert not command.runs.exists()


def test_the_command_stops_when_the_truth_is_not_in_the_index(command, capsys):
    assert command([row(1, truth="canal_test_1/999")]) == 2
    assert "eval_0001" in capsys.readouterr().err


def test_the_command_stops_when_a_photo_is_missing(command, capsys):
    assert command([row(1, truth=truth(1)), row(2, truth=truth(2))]) == 2
    assert "eval_0002" in capsys.readouterr().err


def test_the_command_stops_without_labels(tmp_path, capsys):
    code = evaluate.main(["--split", "test", "--labels", str(tmp_path / "none.csv")])

    assert code == 2 and "STOP" in capsys.readouterr().err


def test_photos_inside_the_repository_are_refused(tmp_path, capsys):
    labels = write_csv(tmp_path / "labels.csv", [row(1, truth=truth(1))])

    code = evaluate.main(
        ["--split", "dev", "--labels", str(labels), "--photos", str(REPO_ROOT / "docs")]
    )

    assert code == 2 and "outside the repository" in capsys.readouterr().err
