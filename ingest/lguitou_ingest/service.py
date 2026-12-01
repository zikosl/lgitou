"""Run the whole collection cycle again and again (queue 0008, C1).

    python -m lguitou_ingest.service                 every 3 hours, until Ctrl+C
    python -m lguitou_ingest.service --once          one cycle, then exit

One cycle: delete what is older than 60 days, read the channels, read the new
posts, fill the searchable titles, then compute photo vectors and group products.

Each step is its own process: a failing step does not stop the others, and the
memory of the photo model is given back when its step ends.
"""

import argparse
import os
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_HOURS = 3.0
# Never closer to Telegram than this, whatever is asked.
MIN_HOURS = 0.5
# Most channels one collector run accepts.
CHANNELS_PER_CYCLE = 20
# Photos are not collected below this free disk space. An estimate.
DEFAULT_MIN_FREE_GB = 1.0
# A step that hangs is ended. Generous: a first read of 60 days is long.
STEP_TIMEOUT = 2 * 3600
# Shortest pause between two cycles, when one lasted longer than the interval.
MIN_PAUSE = 60.0
MAX_LOG_BYTES = 5 * 1024 * 1024
# Longest line kept from a step.
MAX_LINE = 300

# Exit code of the collector when Telegram asks for a pause.
EXIT_RATE_LIMITED = 3
# Codes of this module for a step that did not end by itself.
EXIT_TIMEOUT = 124
EXIT_NOT_STARTED = 127


@dataclass(frozen=True)
class Step:
    name: str
    module: str
    args: tuple[str, ...] = ()


def cycle_steps(
    *, backfill_pages: int, collect: bool = True, photos: bool = True
) -> list[Step]:
    """Retention comes first and alone: it runs even when Telegram is not read."""
    steps = [Step("retention", "lguitou_ingest.retention")]
    if collect:
        steps.append(
            Step(
                "collect",
                "lguitou_ingest",
                (
                    "--limit", str(CHANNELS_PER_CYCLE),
                    "--backfill-pages", str(backfill_pages),
                ),
            )
        )
    steps.append(Step("extract", "lguitou_ingest.extract"))
    steps.append(Step("textindex", "lguitou_api.search.textindex"))
    if photos:
        steps.append(Step("photos", "lguitou_api.search.index"))
        steps.append(Step("cluster", "lguitou_api.search.cluster"))
    return steps


def command(step: Step, *, no_site: bool | None = None) -> list[str]:
    """The same Python as this process, with the same packages."""
    if no_site is None:
        no_site = bool(sys.flags.no_site)
    prefix = [sys.executable]
    if no_site:
        # Started through scripts/venv_run.py: the child needs it too.
        prefix += ["-S", str(REPO_ROOT / "scripts" / "venv_run.py")]
    else:
        prefix += ["-m"]
    return [*prefix, step.module, *step.args]


class Journal:
    """Print every line and keep it in a small log file."""

    def __init__(self, path: Path | None, now: Callable[[], datetime] = datetime.now):
        self.path = path
        self._now = now

    def write(self, text: str) -> None:
        line = f"{self._now():%Y-%m-%d %H:%M:%S} {text}"
        print(line, flush=True)
        if self.path is None:
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            if self.path.exists() and self.path.stat().st_size > MAX_LOG_BYTES:
                self.path.replace(self.path.with_name(self.path.name + ".1"))
            with self.path.open("a", encoding="utf-8") as file:
                file.write(line + "\n")
        except OSError as error:
            # The log must never stop the collection.
            print(f"service: log not written: {error}", file=sys.stderr, flush=True)


def run_step(step: Step, journal: Journal) -> int:
    """Run one step, copying its output to the journal as it comes."""
    try:
        process = subprocess.Popen(
            command(step),
            cwd=REPO_ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="replace",
            env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"},
        )
    except OSError as error:
        journal.write(f"{step.name}: not started: {error}")
        return EXIT_NOT_STARTED

    timed_out = threading.Event()

    def stop() -> None:
        timed_out.set()
        process.kill()

    timer = threading.Timer(STEP_TIMEOUT, stop)
    timer.start()
    try:
        for line in process.stdout:
            if line.strip():
                # Photo addresses run to hundreds of characters.
                journal.write(f"{step.name}| {line.rstrip()[:MAX_LINE]}")
        code = process.wait()
    finally:
        timer.cancel()
        # Interrupted while reading: leave no step running behind.
        if process.poll() is None:
            process.kill()
            process.wait()
        process.stdout.close()
    if timed_out.is_set():
        journal.write(f"{step.name}: stopped after {STEP_TIMEOUT:g} s")
        return EXIT_TIMEOUT
    return code


def run_cycle(
    steps: list[Step],
    runner: Callable[[Step], int],
    journal: Journal,
    *,
    free_gb: Callable[[], float],
    min_free_gb: float,
) -> dict[str, int | None]:
    """Run every step. Return each exit code, None for a step left out."""
    codes: dict[str, int | None] = {}
    for step in steps:
        # Checked after retention, which may just have made room.
        if step.name == "collect" and free_gb() < min_free_gb:
            journal.write(
                f"collect: left out, less than {min_free_gb:g} GB free on the disk"
            )
            codes[step.name] = None
            continue
        code = runner(step)
        codes[step.name] = code
        if step.name == "collect" and code == EXIT_RATE_LIMITED:
            journal.write("collect: Telegram asks for a pause, next cycle tries again")
        elif code:
            journal.write(f"{step.name}: ended with code {code}")
    return codes


def cycle_ok(codes: dict[str, int | None]) -> bool:
    return all(code == 0 for code in codes.values())


def serve(
    one_cycle: Callable[[], dict[str, int | None]],
    journal: Journal,
    *,
    interval: float,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
    cycles: int | None = None,
) -> bool:
    """Cycles ``interval`` seconds apart, start to start. Return the last result.

    ``cycles`` limits how many are run; None goes on until interrupted.
    """
    done = 0
    while True:
        start = clock()
        journal.write("service: cycle starts")
        codes = one_cycle()
        ok = cycle_ok(codes)
        done += 1
        journal.write(
            "service: cycle ends, "
            + " ".join(
                f"{name}={'skipped' if code is None else code}"
                for name, code in codes.items()
            )
        )
        if cycles is not None and done >= cycles:
            return ok
        pause = max(interval - (clock() - start), MIN_PAUSE)
        journal.write(f"service: next cycle in {pause / 60:.0f} min")
        sleep(pause)


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m lguitou_ingest.service",
        description="Collect, read and index offers every few hours.",
    )
    parser.add_argument("--every-hours", type=float, default=DEFAULT_HOURS,
                        help=f"from one start to the next (default {DEFAULT_HOURS:g})")
    parser.add_argument("--once", action="store_true", help="one cycle, then exit")
    parser.add_argument("--backfill-pages", type=int, default=100,
                        help="pages per channel and per cycle for the first read "
                        "of 60 days (default 100)")
    parser.add_argument("--no-collect", action="store_true",
                        help="do not contact Telegram")
    parser.add_argument("--no-photos", action="store_true",
                        help="no photo vectors and no product groups")
    parser.add_argument("--min-free-gb", type=float, default=DEFAULT_MIN_FREE_GB)
    parser.add_argument("--data-dir", type=Path, default=REPO_ROOT / "data")
    args = parser.parse_args(argv)
    if not args.every_hours >= MIN_HOURS:
        parser.error(f"--every-hours must be at least {MIN_HOURS:g}")
    if not 1 <= args.backfill_pages <= 200:
        parser.error("--backfill-pages must be between 1 and 200")
    return args


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(encoding="utf-8", errors="replace")
    args = _parse_args(argv)

    # Loads .env, which says whether a photo model is installed.
    from lguitou_api import config  # noqa: F401

    journal = Journal(args.data_dir / "logs" / "service.log")
    photos = not args.no_photos
    if photos and not (
        os.environ.get("CLIP_WEIGHTS", "").strip()
        or os.environ.get("EMBED_URL", "").strip()
    ):
        journal.write("service: no CLIP_WEIGHTS and no EMBED_URL, photos left out")
        photos = False
    steps = cycle_steps(
        backfill_pages=args.backfill_pages,
        collect=not args.no_collect,
        photos=photos,
    )

    def one_cycle() -> dict[str, int | None]:
        return run_cycle(
            steps,
            lambda step: run_step(step, journal),
            journal,
            free_gb=lambda: shutil.disk_usage(REPO_ROOT).free / 1024**3,
            min_free_gb=args.min_free_gb,
        )

    try:
        ok = serve(
            one_cycle,
            journal,
            interval=args.every_hours * 3600,
            cycles=1 if args.once else None,
        )
    except KeyboardInterrupt:
        journal.write("service: stopped")
        return 0
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
