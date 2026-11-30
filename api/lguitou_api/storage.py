"""Where photos are kept: local files, or a Cloudflare R2 bucket.

One interface for the collector, the retention job, the indexer and the API.
IMAGE_STORAGE chooses: "local" (default) or "r2". Every failure of a backend is
an OSError; a missing file is a FileNotFoundError; a bad key is a ValueError.

Keys are built only from our own values (channel row id, SHA-256 of the file,
detected type). Nothing read from a page ever becomes part of a path.

The R2 backend is tested with a fake client only: never run against a bucket yet.
"""

import os
import re
import tempfile
from pathlib import Path
from typing import Protocol

KEY = re.compile(r"[0-9]+/[0-9a-f]{2}/[0-9a-f]{64}\.(?:jpg|png|webp)")
MEDIA_TYPES = {".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
R2_VARIABLES = (
    "R2_ENDPOINT_URL", "R2_BUCKET", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY",
)
_MISSING = ("404", "NoSuchKey", "NotFound")


def image_key(channel_id: int, sha256: str, extension: str) -> str:
    """One folder per channel, so a removed channel can be erased in one go."""
    key = f"{channel_id}/{sha256[:2]}/{sha256}.{extension}"
    return checked(key)


def checked(key: str) -> str:
    if not KEY.fullmatch(key):
        raise ValueError(f"invalid storage key: {key!r}")
    return key


class Storage(Protocol):
    def put(self, key: str, data: bytes) -> None: ...

    def get(self, key: str) -> bytes: ...

    def exists(self, key: str) -> bool: ...

    def delete(self, key: str) -> None:
        """Deleting a file that is not there succeeds."""


class LocalStorage:
    def __init__(self, root: Path):
        self.root = Path(root)

    def _path(self, key: str) -> Path:
        return self.root.joinpath(*checked(key).split("/"))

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

    def get(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)


def _is_missing(error: Exception) -> bool:
    # The shape of botocore's ClientError, read without importing it.
    response = getattr(error, "response", None)
    if not isinstance(response, dict):
        return False
    return str(response.get("Error", {}).get("Code")) in _MISSING


class R2Storage:
    """An S3 compatible bucket. ``client`` is a boto3 "s3" client."""

    def __init__(self, client, bucket: str):
        self._client = client
        self._bucket = bucket

    def _call(self, operation: str, key: str, **values):
        name = checked(key)
        try:
            return getattr(self._client, operation)(
                Bucket=self._bucket, Key=name, **values
            )
        except Exception as error:  # the client has its own error classes
            if _is_missing(error):
                raise FileNotFoundError(name) from error
            # The message of the client may hold the address of the account.
            raise OSError(f"{operation} failed: {type(error).__name__}") from error

    def put(self, key: str, data: bytes) -> None:
        kind = MEDIA_TYPES[Path(checked(key)).suffix]
        self._call("put_object", key, Body=data, ContentType=kind)

    def get(self, key: str) -> bytes:
        body = self._call("get_object", key)["Body"]
        try:
            return body.read()
        except Exception as error:
            raise OSError(f"get_object failed: {type(error).__name__}") from error

    def exists(self, key: str) -> bool:
        try:
            self._call("head_object", key)
        except FileNotFoundError:
            return False
        return True

    def delete(self, key: str) -> None:
        try:
            self._call("delete_object", key)
        except FileNotFoundError:
            pass


def storage_from_env(local_root: Path, environ=os.environ) -> Storage:
    """The storage chosen by IMAGE_STORAGE. ``local_root``: folder when local."""
    kind = environ.get("IMAGE_STORAGE", "").strip().lower() or "local"
    if kind == "local":
        return LocalStorage(local_root)
    if kind != "r2":
        raise ValueError(f"IMAGE_STORAGE must be local or r2, not {kind!r}")
    values = {name: environ.get(name, "").strip() for name in R2_VARIABLES}
    missing = [name for name, value in values.items() if not value]
    if missing:
        raise ValueError(f"IMAGE_STORAGE=r2 needs {', '.join(missing)}")
    try:
        import boto3
        from botocore.config import Config
    except ImportError as error:
        raise ValueError('IMAGE_STORAGE=r2 needs boto3: install the "r2" extra') from error
    client = boto3.client(
        "s3",
        endpoint_url=values["R2_ENDPOINT_URL"],
        aws_access_key_id=values["R2_ACCESS_KEY_ID"],
        aws_secret_access_key=values["R2_SECRET_ACCESS_KEY"],
        region_name="auto",
        # R2 does not accept the checksums newer clients add by default.
        config=Config(
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
        ),
    )
    return R2Storage(client, values["R2_BUCKET"])
