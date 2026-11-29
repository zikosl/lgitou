"""Where photos are kept. Local files today, object storage later.

Keys are built only from our own values (channel row id, SHA-256 of the file,
detected type). Nothing read from a page ever becomes part of a path.
"""

import os
import re
import tempfile
from pathlib import Path
from typing import Protocol

_KEY = re.compile(r"[0-9]+/[0-9a-f]{2}/[0-9a-f]{64}\.(?:jpg|png|webp)")


def image_key(channel_id: int, sha256: str, extension: str) -> str:
    """One folder per channel, so a removed channel can be erased in one go."""
    key = f"{channel_id}/{sha256[:2]}/{sha256}.{extension}"
    if not _KEY.fullmatch(key):
        raise ValueError(f"invalid storage key: {key!r}")
    return key


class Storage(Protocol):
    def put(self, key: str, data: bytes) -> None: ...

    def exists(self, key: str) -> bool: ...

    def delete(self, key: str) -> None: ...


class LocalStorage:
    def __init__(self, root: Path):
        self.root = Path(root)

    def _path(self, key: str) -> Path:
        if not _KEY.fullmatch(key):
            raise ValueError(f"invalid storage key: {key!r}")
        return self.root.joinpath(*key.split("/"))

    def put(self, key: str, data: bytes) -> None:
        path = self._path(key)
        # The name is the hash of the content: same name and size, same file.
        if path.is_file() and path.stat().st_size == len(data):
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        handle, temporary = tempfile.mkstemp(dir=path.parent, suffix=".part")
        try:
            with os.fdopen(handle, "wb") as file:
                file.write(data)
            os.replace(temporary, path)
        finally:
            Path(temporary).unlink(missing_ok=True)

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)
