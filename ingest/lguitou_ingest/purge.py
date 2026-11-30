"""Delete saved channel pages after seven days (docs/decisions/0004, S1).

A saved page holds post texts and phone numbers as published. It is only kept to
fix the parser, so it must not outlive that need.
"""

import os
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

PAGE_MAX_AGE = timedelta(days=7)
PAGE_SUFFIXES = (".html", ".htm")


@dataclass(frozen=True)
class Purged:
    removed: tuple[Path, ...]
    # Old pages that could not be deleted, with the reason.
    failed: tuple[tuple[Path, str], ...] = ()


def _files(root: Path) -> Iterator[Path]:
    """Files under ``root``, without ever following a link out of it."""
    for folder, subfolders, names in os.walk(root, followlinks=False):
        subfolders[:] = [
            name for name in subfolders
            if not os.path.islink(os.path.join(folder, name))
            and not os.path.isjunction(os.path.join(folder, name))
        ]
        for name in names:
            path = Path(folder, name)
            if not path.is_symlink():
                yield path


def purge_saved_pages(
    root: Path, *, now: datetime | None = None, max_age: timedelta = PAGE_MAX_AGE
) -> Purged:
    """Delete every HTML file under ``root`` that is ``max_age`` old or older.

    The age counts from the last write of the file. ``now`` is for tests.
    """
    limit = ((now or datetime.now(timezone.utc)) - max_age).timestamp()
    removed: list[Path] = []
    failed: list[tuple[Path, str]] = []
    for path in _files(Path(root)):
        if path.suffix.lower() not in PAGE_SUFFIXES:
            continue
        try:
            if path.stat().st_mtime > limit:
                continue
            path.unlink()
        except FileNotFoundError:
            continue
        except OSError as error:
            failed.append((path, f"{type(error).__name__}: {error}"))
        else:
            removed.append(path)
    return Purged(tuple(sorted(removed)), tuple(failed))
