"""Telegram bot of the alerts: links a chat (/start TOKEN), stops it (/stop), sends.

The token comes from TELEGRAM_BOT_TOKEN and is never logged or put in an error.
Tests use a fake `post`; the real run needs the BotFather token (task 22 STOP).

    python -m lguitou_api.telegram_bot [--once]
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable

import psycopg

from lguitou_api.accounts import alerts
from lguitou_api.config import database_url

API = "https://api.telegram.org/bot{token}/{method}"
POLL_SECONDS = 30
SCAN_EVERY = 300

# User-facing (Darija). Short, no promise.
WELCOME = "تربطات. من اليوم نبعثولك تنبيه كي يوصل عرض يشبه لي طلبتو. باش توقف: /stop"
STOPPED = "وقفنا التنبيهات وحذفنا الربط. تقدر تعاود من الموقع."
BAD_LINK = "الرابط ما خدمش ولا فات وقتو. ارجع للموقع وعاود."

Post = Callable[[str, dict], dict]


def real_post(token: str) -> Post:
    def post(method: str, payload: dict) -> dict:
        request = urllib.request.Request(
            API.format(token=token, method=method),
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=40) as answer:
                return json.load(answer)
        except urllib.error.HTTPError as error:
            # Never error.url: it holds the token.
            raise HttpFailure(error.code) from None
        except (urllib.error.URLError, TimeoutError):
            raise HttpFailure(0) from None

    return post


class HttpFailure(Exception):
    def __init__(self, status: int):
        super().__init__(f"telegram http {status}")
        self.status = status


def sender(post: Post) -> Callable[[int, str], None]:
    def send(chat_id: int, text: str) -> None:
        try:
            post("sendMessage", {"chat_id": chat_id, "text": text})
        except HttpFailure as failure:
            if failure.status == 403:
                raise alerts.Blocked from None
            if failure.status == 429:
                raise alerts.RateLimited from None
            raise

    return send


def handle_update(conn: psycopg.Connection, update: dict, post: Post) -> None:
    """One update from getUpdates. Anything else than /start and /stop is ignored."""
    message = update.get("message") or {}
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    words = (message.get("text") or "").split()
    if not isinstance(chat_id, int) or not words:
        return
    command = words[0].split("@")[0]
    if command == "/stop":
        alerts.unlink(conn, chat_id=chat_id)
        reply = STOPPED
    elif command == "/start" and len(words) == 2:
        done = alerts.confirm_start(
            conn, words[1], chat_id=chat_id, private=chat.get("type") == "private"
        )
        reply = WELCOME if done else BAD_LINK
    else:
        return
    try:
        post("sendMessage", {"chat_id": chat_id, "text": reply})
    except HttpFailure:
        pass


def main(argv: list[str]) -> int:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    base_url = os.environ.get("APP_URL", "").strip()
    if not token or not base_url:
        print("TELEGRAM_BOT_TOKEN et APP_URL requis", file=sys.stderr)
        return 2
    post = real_post(token)
    offset = 0
    last_scan = 0.0
    with psycopg.connect(database_url(), autocommit=True) as conn:
        while True:
            try:
                answer = post(
                    "getUpdates",
                    {"offset": offset, "timeout": POLL_SECONDS,
                     "allowed_updates": ["message"]},
                )
                for update in answer.get("result", []):
                    offset = update["update_id"] + 1
                    handle_update(conn, update, post)
                if time.monotonic() - last_scan > SCAN_EVERY:
                    alerts.scan(conn)
                    alerts.deliver(conn, sender(post), base_url=base_url)
                    last_scan = time.monotonic()
            except HttpFailure as failure:
                print(f"telegram erreur {failure.status}", file=sys.stderr)
                time.sleep(10)
            if "--once" in argv:
                return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
