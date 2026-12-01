"""Hidden limits against abuse, counted in Redis (decisions 0003 and 0009, P4).

These are not plan limits: a refused request is never counted as a search. When
Redis does not answer, searches go on (the plan limits stay in PostgreSQL) and
the failure is logged. That is acceptable on this machine only.
"""

import logging

import psycopg

from lguitou_api import limits

log = logging.getLogger("lguitou.burst")

# After this many refusals of one subject in a day, a warning is logged.
ALERT_AFTER = 3
DAY = 86_400


class TooFast(Exception):
    def __init__(self, retry_after: int):
        super().__init__("too fast")
        # Seconds. The window may end earlier.
        self.retry_after = retry_after


def _rules(conn: psycopg.Connection, subject: str, kind: str) -> list[tuple[int, int]]:
    return conn.execute(
        "SELECT window_seconds, max_hits FROM burst_limits "
        "WHERE subject = %s AND kind IN (%s, 'any') ORDER BY window_seconds",
        (subject, kind),
    ).fetchall()


def check(
    conn: psycopg.Connection,
    counters: limits.RedisLimiter,
    *,
    ip: str,
    user_id: int | None = None,
    device_id: int | None = None,
    kind: str = "any",
) -> None:
    """Count this request for each subject. Raise TooFast when one is over."""
    subjects = [("ip", f"ip:{ip}", "any")]
    if kind != "any":
        # The account limits apply to the account, and to the device as well.
        if user_id is not None:
            subjects.append(("account", f"user:{user_id}", kind))
        if device_id is not None:
            subjects.append(("account", f"device:{device_id}", kind))
    try:
        refused = None
        for subject, name, counted in subjects:
            for window, most in _rules(conn, subject, counted):
                if counters.hit(f"burst:{name}:{counted}", window) > most:
                    refused = name, window
        if refused is None:
            return
        name, window = refused
        if counters.hit(f"burst:refused:{name}", DAY) == ALERT_AFTER:
            log.warning("ALERT: %s refused %s times in a day", name, ALERT_AFTER)
    except limits.LimiterUnavailable as error:
        log.warning("Redis does not answer (%s): burst limits are off", error)
        return
    raise TooFast(window)
