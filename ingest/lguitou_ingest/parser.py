"""Read the public preview page https://t.me/s/<channel>.

The markup was first written from memory, then checked on five real channel
pages on 2026-11-30. Telegram can change it at any time: check a new channel
with ``python -m lguitou_ingest --dry-run`` before trusting the result.

The parser raises ParseError when the page does not look as expected, so that a
markup change is noticed instead of silently producing nothing.
"""

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from urllib.parse import urlsplit

from lguitou_ingest.htmltree import (
    Node,
    TreeTooDeep,
    outermost,
    parse_tree,
    text_of,
    walk,
)
from lguitou_ingest.net import is_media_host

HISTORY = "tgme_channel_history"
MESSAGE = "tgme_widget_message"
SERVICE = "service_message"
TEXT = "tgme_widget_message_text"
PHOTO = "tgme_widget_message_photo_wrap"
ALBUM = "tgme_widget_message_grouped_wrap"
ALBUM_ITEM = "grouped_media_wrap"
DATE = "tgme_widget_message_date"
META = "tgme_widget_message_meta"
LINK_PREVIEW = "tgme_widget_message_link_preview"

# Content that is not part of the post itself: quoted message, preview of a
# linked site, channel avatar.
EXCLUDED = frozenset(
    {
        "tgme_widget_message_reply",
        "js-message_reply_text",
        LINK_PREVIEW,
        "tgme_widget_message_user",
    }
)

# Media we recognise but do not collect.
OTHER_MEDIA = {
    "tgme_widget_message_video_player": "video",
    "tgme_widget_message_video_wrap": "video",
    "tgme_widget_message_roundvideo_player": "round video",
    "tgme_widget_message_voice_player": "voice",
    "tgme_widget_message_document_wrap": "document",
    "tgme_widget_message_poll": "poll",
    "tgme_widget_message_sticker_wrap": "sticker",
    "tgme_widget_message_location_wrap": "location",
    "tgme_widget_message_contact_wrap": "contact",
    "tgme_widget_message_invoice": "invoice",
    "message_media_not_supported": "not shown by the preview",
    LINK_PREVIEW: "link preview",
}

EMPTY_ALBUM = "album not shown by the preview"

# Elements allowed to carry a CDN image without being a post photo.
OTHER_IMAGES = frozenset(
    {
        "tgme_widget_message_video_thumb",
        "tgme_widget_message_roundvideo_thumb",
        "tgme_widget_message_sticker",
        "tgme_widget_message_document_thumb",
    }
)

MAX_ALBUM = 10
MAX_BODY = 20_000
MAX_MESSAGE_ID = 2**62

_DATA_POST = re.compile(r"([A-Za-z0-9_]+)/([0-9]{1,18})")
_POST_LINK = re.compile(
    r"https://t\.me/(?:s/)?([A-Za-z0-9_]+)/([0-9]{1,18})(?:\?.*)?"
)
_BACKGROUND = re.compile(
    r"background-image\s*:\s*url\(\s*(['\"]?)([^'\")]*)\1\s*\)"
)
_EDITED = re.compile(r"\bedited\b", re.IGNORECASE)


class ParseError(Exception):
    """The page does not match the expected markup."""


@dataclass(frozen=True)
class Photo:
    message_id: int
    url: str


@dataclass(frozen=True)
class Post:
    # Lowest message id of the post (of the whole group for an album).
    message_id: int
    # Empty for a single message.
    album_message_ids: tuple[int, ...]
    body: str | None
    posted_at: datetime
    is_edited: bool
    photos: tuple[Photo, ...]

    @property
    def all_message_ids(self) -> tuple[int, ...]:
        return self.album_message_ids or (self.message_id,)

    @property
    def content_hash(self) -> str:
        return content_hash(self.body, self.all_message_ids, len(self.photos))


@dataclass
class Page:
    posts: list[Post] = field(default_factory=list)
    # Every message id on the page, skipped and service messages included.
    message_ids: set[int] = field(default_factory=set)
    # Date of the non-service message with the lowest id.
    oldest_posted_at: datetime | None = None
    skipped: list[tuple[int, str]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def content_hash(body: str | None, message_ids, photo_count: int) -> str:
    """SHA-256 of the stable content: text, message ids, photo count.

    URLs and view counts change between two reads and must stay out. Any other
    source (Telethon) must call this same function.
    """
    canonical = json.dumps(
        {"ids": sorted(message_ids), "photos": photo_count, "text": body or ""},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _background_url(node: Node) -> str | None:
    match = _BACKGROUND.search(node.attrs.get("style", ""))
    if not match or not match[2]:
        return None
    url = match[2].strip()
    return "https:" + url if url.startswith("//") else url


def _host(url: str) -> str:
    try:
        return urlsplit(url).hostname or ""
    except ValueError:
        return ""


def _message_id(text: str) -> int:
    value = int(text)
    if not 0 < value < MAX_MESSAGE_ID:
        raise ParseError(f"message id out of range: {text}")
    return value


def _post_id(block: Node, username: str) -> int:
    value = block.attrs.get("data-post", "")
    match = _DATA_POST.fullmatch(value)
    if not match:
        raise ParseError(f"message without a usable data-post attribute: {value!r}")
    if match[1].lower() != username:
        raise ParseError(f"message of another channel on the page: {value!r}")
    return _message_id(match[2])


def _linked_id(node: Node, username: str) -> int:
    href = node.attrs.get("href", "")
    match = _POST_LINK.fullmatch(href)
    if not match or match[1].lower() != username:
        raise ParseError(f"album item without a usable message link: {href!r}")
    return _message_id(match[2])


def _posted_at(nodes: list[Node], post_id: int) -> datetime:
    for node in nodes:
        if DATE not in node.classes:
            continue
        for child in walk(node):
            if child.tag == "time" and child.attrs.get("datetime"):
                try:
                    value = datetime.fromisoformat(child.attrs["datetime"])
                except ValueError as error:
                    raise ParseError(f"bad date on message {post_id}") from error
                if value.tzinfo is None:
                    raise ParseError(f"date without time zone on message {post_id}")
                return value
    raise ParseError(f"no date found on message {post_id}")


@dataclass
class _Block:
    ids: tuple[int, ...]
    posted_at: datetime
    post: Post | None
    media: set[str]
    unknown_images: int


def _read_block(block: Node, username: str) -> _Block:
    post_id = _post_id(block, username)
    nodes = list(walk(block, skip=EXCLUDED))

    posted_at = _posted_at(nodes, post_id)

    items = [node for node in nodes if ALBUM_ITEM in node.classes]
    wrappers = [node for node in nodes if ALBUM in node.classes]
    # Seen on real pages: an album whose media the preview does not show is an
    # empty frame. A frame that holds links or images without the item class is
    # different: the markup changed, and that must be noticed.
    empty_album = bool(wrappers) and not items
    if empty_album and any(
        child.tag in ("a", "img", "video") or _background_url(child)
        for wrapper in wrappers
        for child in walk(wrapper)
    ):
        raise ParseError(f"album without items on message {post_id}")
    ids = {post_id} | {_linked_id(node, username) for node in items}
    if len(ids) > MAX_ALBUM:
        raise ParseError(f"album of more than {MAX_ALBUM} messages at {post_id}")

    photos = []
    unknown_images = 0
    for node in nodes:
        url = _background_url(node)
        if PHOTO in node.classes:
            if url is None:
                raise ParseError(f"photo without an image address on message {post_id}")
            owner = _linked_id(node, username) if ALBUM_ITEM in node.classes else post_id
            ids.add(owner)
            photos.append(Photo(owner, url))
        elif url and is_media_host(_host(url)) and not node.classes & OTHER_IMAGES:
            unknown_images += 1
    if len(photos) > MAX_ALBUM:
        raise ParseError(f"more than {MAX_ALBUM} photos on message {post_id}")
    photos.sort(key=lambda photo: photo.message_id)

    texts = [text_of(node) for node in outermost(block, TEXT, skip=EXCLUDED)]
    body = "\n".join(texts).replace("\x00", "").replace("\r\n", "\n").strip() or None
    if body and len(body) > MAX_BODY:
        raise ParseError(f"text longer than {MAX_BODY} characters on message {post_id}")

    is_edited = any(
        _EDITED.search(
            text_of(node, skip=frozenset({"tgme_widget_message_from_author", DATE}))
        )
        for node in nodes
        if META in node.classes
    )

    # walk() without pruning, to also see the link preview.
    media = {
        OTHER_MEDIA[cls]
        for node in walk(block)
        for cls in node.classes
        if cls in OTHER_MEDIA
    }
    if empty_album:
        media.add(EMPTY_ALBUM)

    ordered = tuple(sorted(ids))
    post = None
    if body or photos:
        post = Post(
            message_id=ordered[0],
            album_message_ids=ordered if len(ordered) > 1 else (),
            body=body,
            posted_at=posted_at,
            is_edited=is_edited,
            photos=tuple(photos),
        )
    return _Block(ordered, posted_at, post, media, unknown_images)


def parse_page(html: str, username: str) -> Page:
    """Parse one preview page of ``username`` (lower case)."""
    try:
        root = parse_tree(html)
    except TreeTooDeep as error:
        raise ParseError(str(error)) from error

    history = next((node for node in walk(root) if HISTORY in node.classes), None)
    if history is None:
        raise ParseError(
            f"no element with class {HISTORY}: not a channel preview, or markup changed"
        )

    blocks = [node for node in walk(history) if MESSAGE in node.classes]
    if not blocks:
        if any(
            "data-post" in node.attrs
            or any(cls.startswith(MESSAGE) for cls in node.classes)
            for node in walk(history)
        ):
            raise ParseError(f"messages present but none has class {MESSAGE}")
        return Page()

    page = Page()
    oldest: tuple[int, datetime] | None = None
    content = unrecognized = photo_count = unknown_images = empty_albums = 0
    for node in blocks:
        if SERVICE in node.classes:
            # "Channel created", pinned notices: nothing to keep.
            if "data-post" in node.attrs:
                page.message_ids.add(_post_id(node, username))
            continue
        block = _read_block(node, username)
        content += 1
        page.message_ids.update(block.ids)
        unknown_images += block.unknown_images
        empty_albums += EMPTY_ALBUM in block.media
        if oldest is None or block.ids[0] < oldest[0]:
            oldest = (block.ids[0], block.posted_at)
        if block.post:
            page.posts.append(block.post)
            photo_count += len(block.post.photos)
        elif block.media:
            page.skipped.append((block.ids[0], ", ".join(sorted(block.media))))
        else:
            unrecognized += 1
            page.skipped.append((block.ids[0], "unrecognized content"))
    page.oldest_posted_at = oldest[1] if oldest else None

    if unrecognized and (not page.posts or unrecognized * 2 > content):
        raise ParseError(
            f"{unrecognized} of {content} messages have no recognized content"
        )
    if unknown_images and not photo_count:
        raise ParseError(
            f"{unknown_images} images found but none with class {PHOTO}: markup changed?"
        )
    if unrecognized:
        page.warnings.append(f"{unrecognized} message(s) with unrecognized content")
    if unknown_images:
        page.warnings.append(f"{unknown_images} image(s) in unknown elements")
    if empty_albums:
        page.warnings.append(f"{empty_albums} album(s) not shown by the preview")
    if content >= 3 and not any(post.body for post in page.posts):
        page.warnings.append(f"no text in any of {content} messages: check {TEXT}")
    return page
