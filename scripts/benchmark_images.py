"""G7: image model benchmark on the photos already collected (local only).

    py -3.12 -S scripts/venv_run.py scripts.benchmark_images candidates
    py -3.12 -S scripts/venv_run.py scripts.benchmark_images build
    py -3.12 -S scripts/venv_run.py scripts.benchmark_images run clip|siglip|dinov2
    py -3.12 -S scripts/venv_run.py scripts.benchmark_images report

candidates  picks photos and writes contact sheets to data/eval/sheets. A person
            looks at them and lists in data/eval/exclude.txt the numbers to drop
            (faces, identity papers, readable phone numbers, no product).
build       writes data/eval/set.json and the query pictures. A repost pair is
            used only when its number is in data/eval/reposts.txt: seen by eye,
            because the hash also joins different products shot on one template.
run         recall@1 and recall@5 of one model, one model per process (RAM).
report      prints the table of the results.

Everything stays under data/ (not in git). The production model is not changed.

Truth. "synthetic": a query is a cropped, recompressed copy of a gallery photo
dressed like an ad screenshot. "repost": the query is the same picture found in
another post (perceptual hash), a different file. Neither is a seller's real
screenshot: the numbers compare models, they do not measure Gate 1.
"""

import argparse
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMAGES = ROOT / "data" / "images"
OUT = ROOT / "data" / "eval"
MODELS = ROOT / "data" / "models" / "hub"

SAME_PICTURE = 8  # pHash bits apart: the same picture re-posted
RE_UPLOAD = 4  # this close to a target: the same file again, not a distractor
WANTED = 200
CANDIDATES = 260
PER_SHEET = 20
SEED = 7

TIMM = {
    "siglip": "vit_base_patch16_siglip_224.webli",
    "dinov2": "vit_base_patch14_dinov2.lvd142m",
}


def group_by_hash(hashes: list[int], max_distance: int) -> list[list[int]]:
    """Indexes joined when their hashes are at most ``max_distance`` bits apart.

    Compared with the first member only: no chains that drift away.
    """
    groups: list[list[int]] = []
    for index, value in enumerate(hashes):
        for group in groups:
            if (hashes[group[0]] ^ value).bit_count() <= max_distance:
                group.append(index)
                break
        else:
            groups.append([index])
    return groups


def recall(ranked: list[list[int]], truth: list[int], k: int) -> float:
    """Share of queries whose right answer is among the first ``k``."""
    if not truth:
        return 0.0
    return sum(t in row[:k] for row, t in zip(ranked, truth)) / len(truth)


def _photos() -> list[dict]:
    import psycopg

    from lguitou_api import config

    with psycopg.connect(config.database_url()) as conn:
        rows = conn.execute(
            "SELECT i.id, i.storage_key, i.content_sha256, i.phash::text, "
            "i.raw_post_id, p.channel_id FROM offer_images i "
            "JOIN raw_posts p ON p.id = i.raw_post_id "
            "WHERE i.storage_key IS NOT NULL AND i.phash IS NOT NULL ORDER BY i.id"
        ).fetchall()
    seen: set[str] = set()
    photos = []
    for image_id, key, sha, phash, post, channel in rows:
        # The same file twice teaches nothing.
        if sha in seen or not (IMAGES / key).is_file():
            continue
        seen.add(sha)
        photos.append(
            {"id": image_id, "key": key, "hash": int(phash, 2),
             "post": post, "channel": channel}
        )
    return photos


def candidates() -> None:
    from PIL import Image, ImageDraw

    photos = _photos()
    groups = group_by_hash([p["hash"] for p in photos], SAME_PICTURE)
    rng = random.Random(SEED)
    reposted = [g for g in groups if len({photos[i]["post"] for i in g}) > 1]
    single = [g for g in groups if g not in reposted]
    rng.shuffle(reposted)
    rng.shuffle(single)
    chosen = (reposted + single)[:CANDIDATES]
    rng.shuffle(chosen)

    sheets = OUT / "sheets"
    sheets.mkdir(parents=True, exist_ok=True)
    items = []
    for number, group in enumerate(chosen):
        first = photos[group[0]]
        again = next((photos[i] for i in group[1:] if photos[i]["post"] != first["post"]), None)
        items.append({"n": number, "target": first, "repost": again})
    for start in range(0, len(items), PER_SHEET):
        sheet = Image.new("RGB", (5 * 380, 4 * 400), "white")
        draw = ImageDraw.Draw(sheet)
        for place, item in enumerate(items[start : start + PER_SHEET]):
            x, y = (place % 5) * 380, (place // 5) * 400
            with Image.open(IMAGES / item["target"]["key"]) as image:
                small = image.convert("RGB")
                small.thumbnail((372, 372))
                sheet.paste(small, (x + 4, y + 24))
            draw.text((x + 8, y + 6), f"#{item['n']}", fill="black")
        sheet.save(sheets / f"sheet-{start // PER_SHEET:02d}.jpg", quality=85)
    (OUT / "candidates.json").write_text(json.dumps(items), encoding="utf-8")
    print(f"photos={len(photos)} groups={len(groups)} reposted_groups={len(reposted)} "
          f"candidates={len(items)}")


def screenshot_like(image, rng: random.Random):
    """A crop of the photo, resaved small, between the bars of an ad."""
    from PIL import Image, ImageDraw, ImageEnhance

    width, height = image.size
    keep_w, keep_h = rng.uniform(0.65, 0.9), rng.uniform(0.65, 0.9)
    left = int(width * (1 - keep_w) * rng.random())
    top = int(height * (1 - keep_h) * rng.random())
    part = image.crop((left, top, left + int(width * keep_w), top + int(height * keep_h)))
    part = ImageEnhance.Brightness(part).enhance(rng.uniform(0.85, 1.15))
    part = ImageEnhance.Color(part).enhance(rng.uniform(0.8, 1.2))
    part.thumbnail((540, 540))
    bar = max(24, part.height // 8)
    framed = Image.new("RGB", (part.width, part.height + 2 * bar), (250, 250, 250))
    framed.paste(part, (0, bar))
    draw = ImageDraw.Draw(framed)
    draw.ellipse((8, 4, bar - 4, bar - 8), fill=(120, 120, 130))
    draw.rectangle((0, part.height + bar, part.width, framed.height), fill=(24, 119, 242))
    return framed


def numbers(text: str) -> set[int]:
    """The numbers of a hand-written list; "#" starts a comment."""
    return {
        int(word)
        for line in text.splitlines()
        for word in line.split("#")[0].replace(",", " ").split()
    }


def build() -> None:
    from PIL import Image

    items = json.loads((OUT / "candidates.json").read_text(encoding="utf-8"))
    dropped = numbers((OUT / "exclude.txt").read_text(encoding="utf-8"))
    verified = numbers((OUT / "reposts.txt").read_text(encoding="utf-8"))
    kept = [item for item in items if item["n"] not in dropped][:WANTED]

    queries_dir = OUT / "queries"
    queries_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    gallery = [item["target"]["key"] for item in kept]
    queries = []
    for position, item in enumerate(kept):
        name = f"queries/{item['n']:03d}.jpg"
        with Image.open(IMAGES / item["target"]["key"]) as image:
            screenshot_like(image.convert("RGB"), rng).save(OUT / name, quality=55)
        queries.append({"path": str(OUT / name), "truth": position, "kind": "synthetic"})
        if item["repost"] and item["n"] in verified:
            queries.append(
                {"path": str(IMAGES / item["repost"]["key"]), "truth": position,
                 "kind": "repost"}
            )
    # Distractors: every other photo, except a target uploaded again and the
    # second photo of any pair (it is a query, or unchecked).
    avoid = [item["target"]["hash"] for item in items]
    pairs = {item["repost"]["key"] for item in kept
             if item["repost"] and item["n"] in verified}
    for photo in _photos():
        if photo["key"] not in pairs and all(
            (photo["hash"] ^ h).bit_count() > RE_UPLOAD for h in avoid
        ):
            gallery.append(photo["key"])
    (OUT / "set.json").write_text(
        json.dumps({"targets": len(kept), "gallery": gallery, "queries": queries}),
        encoding="utf-8",
    )
    kinds = [q["kind"] for q in queries]
    print(f"targets={len(kept)} dropped={len(dropped)} gallery={len(gallery)} "
          f"synthetic={kinds.count('synthetic')} repost={kinds.count('repost')}")


def _encoder(name: str):
    """(label, size of a vector, function: list of PIL images -> unit tensor)."""
    import torch

    if name == "clip":
        from lguitou_api.search.embed import load_clip

        clip = load_clip()
        return clip.name, 512, lambda images: torch.tensor(clip.embed(images))

    import timm

    model_name = TIMM[name]
    extra = {"img_size": 224} if name == "dinov2" else {}
    model = timm.create_model(
        model_name, pretrained=True, num_classes=0, cache_dir=str(MODELS), **extra
    ).eval()
    config = timm.data.resolve_model_data_config(model)
    if "img_size" in extra:
        # The data config keeps the size of the published weights (518).
        config["input_size"] = (3, extra["img_size"], extra["img_size"])
    transform = timm.data.create_transform(**config, is_training=False)

    def encode(images):
        batch = torch.stack([transform(image) for image in images])
        with torch.inference_mode():
            return torch.nn.functional.normalize(model(batch), dim=1)

    return f"timm {model_name}", model.num_features, encode


def run(name: str) -> None:
    import os
    import time

    # Read when huggingface_hub is imported: set before any model library.
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

    import torch
    from PIL import Image

    import lguitou_api.config  # noqa: F401  (loads .env)

    data = json.loads((OUT / "set.json").read_text(encoding="utf-8"))
    label, size, encode = _encoder(name)

    def vectors(paths):
        out = []
        for start in range(0, len(paths), 8):
            images = []
            for path in paths[start : start + 8]:
                with Image.open(path) as image:
                    images.append(image.convert("RGB"))
            out.append(encode(images))
        return torch.cat(out)

    began = time.monotonic()
    gallery = vectors([IMAGES / key for key in data["gallery"]])
    per_image = (time.monotonic() - began) / len(data["gallery"])
    queries = vectors([Path(q["path"]) for q in data["queries"]])
    ranked = (queries @ gallery.T).topk(5, dim=1).indices.tolist()

    result = {"model": label, "dim": size, "ms_per_image": round(per_image * 1000),
              "gallery": len(data["gallery"]), "targets": data["targets"]}
    for kind in ("synthetic", "repost"):
        rows = [i for i, q in enumerate(data["queries"]) if q["kind"] == kind]
        truth = [data["queries"][i]["truth"] for i in rows]
        picked = [ranked[i] for i in rows]
        result[kind] = {"n": len(rows), "r1": round(recall(picked, truth, 1), 3),
                        "r5": round(recall(picked, truth, 5), 3)}
    (OUT / f"result-{name}.json").write_text(json.dumps(result), encoding="utf-8")
    print(result)


def report() -> None:
    for path in sorted(OUT.glob("result-*.json")):
        print(path.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("step", choices=["candidates", "build", "run", "report"])
    parser.add_argument("model", nargs="?", choices=["clip", *TIMM])
    args = parser.parse_args()
    if args.step == "run":
        if not args.model:
            parser.error("run needs a model")
        run(args.model)
    else:
        {"candidates": candidates, "build": build, "report": report}[args.step]()


if __name__ == "__main__":
    main()
