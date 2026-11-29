"""Turn what an operator types into a public channel username."""

import re

# Same format as the CHECK on channels.username.
USERNAME = re.compile(r"[a-z][a-z0-9_]{3,31}")

# t.me paths that look like usernames but are Telegram features.
RESERVED = frozenset(
    {
        "addemoji",
        "addlist",
        "addstickers",
        "addtheme",
        "boost",
        "confirmphone",
        "contact",
        "giftcode",
        "invoice",
        "joinchat",
        "login",
        "proxy",
        "setlanguage",
        "share",
        "socks",
    }
)

_LINK = re.compile(r"(?:https://)?t\.me/(?:s/)?([a-z0-9_]+)(?:/[0-9]+)?/?")


class InvalidChannel(ValueError):
    """The value does not name a public channel."""


def parse_channel_ref(value: str) -> str:
    """Return the lower case username of ``name``, ``@name`` or a t.me link.

    Invite links (t.me/+..., t.me/joinchat/...) and internal links (t.me/c/...)
    lead to private chats and are rejected.
    """
    text = value.strip()
    # Checked before lower(): some non-ASCII letters lower to ASCII ones.
    if not text.isascii():
        raise InvalidChannel(f"not a public channel username: {value!r}")
    text = text.lower()

    if "t.me/" in text:
        match = _LINK.fullmatch(text)
        name = match[1] if match else ""
    else:
        name = text.removeprefix("@")

    if not USERNAME.fullmatch(name) or name in RESERVED:
        raise InvalidChannel(
            f"not a public channel username: {value!r} "
            "(private and invite links are refused)"
        )
    return name
