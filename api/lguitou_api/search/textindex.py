"""Fill the searchable forms of offer titles.

    python -m lguitou_api.search.textindex

No model is used. A title that changes loses its forms (extraction empties them)
and is picked up again by the next run.
"""

import psycopg

from lguitou_api.config import database_url
from lguitou_api.search.normalize import normalize, phonetic_key

BATCH = 500


def index_titles(conn: psycopg.Connection) -> int:
    """Fill ``title_norm`` and ``phonetic_key``. Return how many offers."""
    done = after = 0
    while True:
        rows = conn.execute(
            "SELECT id, title FROM offers WHERE id > %s AND title IS NOT NULL "
            "AND (title_norm IS NULL OR phonetic_key IS NULL) ORDER BY id LIMIT %s",
            (after, BATCH),
        ).fetchall()
        if not rows:
            return done
        after = rows[-1][0]
        for offer, title in rows:
            done += conn.execute(
                # Not written when the title changed meanwhile.
                "UPDATE offers SET title_norm = %s, phonetic_key = %s "
                "WHERE id = %s AND title = %s",
                (normalize(title), phonetic_key(title), offer, title),
            ).rowcount


def main() -> int:
    with psycopg.connect(database_url(), autocommit=True) as conn:
        done = index_titles(conn)
    print(f"textindex: {done} offer(s) indexed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
