"""Photo storage of the collector: the shared one of lguitou_api.storage."""

from lguitou_api.storage import (
    LocalStorage,
    R2Storage,
    Storage,
    image_key,
    storage_from_env,
)

__all__ = ["LocalStorage", "R2Storage", "Storage", "image_key", "storage_from_env"]
