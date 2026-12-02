"""Product events for the dashboard (task 18).

A name from a fixed list and a few properties whose keys and values are fixed
too: nothing typed by a person, no number, no email, no photo or hash.
"""

import json

import psycopg

NAMES = (
    "quota_wall_seen",
    "upgrade_whatsapp_click",
    "upgrade_panel_open",
    "save_offer",
    "search_zero_result_seen",
    "plan_view",
)
PLANS = ("free", "debutant", "pro", "business")
# Every key with the values it may take. Anything else is refused.
PROPS: dict[str, tuple] = {
    "plan": PLANS,
    "target": PLANS,
    "kind": ("photo", "name"),
    "window": ("week", "month"),
    "days": (30, 90),
    "where": ("wall", "panel", "search", "offer", "saved", "today", "plans"),
}
MAX_PROPS_BYTES = 1024
# Per user or device, per minute.
PER_MINUTE = 60


class BadProps(Exception):
    pass


def clean_props(props: dict) -> dict:
    """The properties as given, or BadProps. No value is ever free text."""
    for key, value in props.items():
        allowed = PROPS.get(key)
        # bool is an int in Python: True must not pass for 30.
        if allowed is None or isinstance(value, bool) or value not in allowed:
            raise BadProps(key)
    if len(json.dumps(props)) > MAX_PROPS_BYTES:
        raise BadProps("size")
    return props


def record(
    conn: psycopg.Connection,
    name: str,
    props: dict,
    *,
    user_id: int | None,
    device_id: int | None,
) -> None:
    conn.execute(
        "INSERT INTO events (user_id, device_id, name, props) "
        "VALUES (%s, %s, %s, %s::jsonb)",
        (user_id, device_id, name, json.dumps(clean_props(props))),
    )
