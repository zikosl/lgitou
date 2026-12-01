"""A client of the API with accounts on, on the test database. SYNTHETIC."""

import re

from fastapi.testclient import TestClient

from lguitou_api import limits
from lguitou_api.accounts import api as accounts
from lguitou_api.main import app

KEY = "test-key-not-a-secret-0123456789abcdef"
# The web app of the developer machine.
ORIGIN = "http://127.0.0.1:3000"


class FakeLimiter:
    """Counts in memory. ``down`` behaves like a Redis that does not answer."""

    def __init__(self):
        self.counts = {}
        self.down = False

    def hit(self, key: str, window_seconds: int) -> int:
        if self.down:
            raise limits.LimiterUnavailable("down")
        name = (key, window_seconds)
        self.counts[name] = self.counts.get(name, 0) + 1
        return self.counts[name]


class Mailbox:
    """Keeps the codes instead of sending them."""

    def __init__(self):
        self.sent: list[tuple[str, str]] = []

    def __call__(self, email: str, code: str) -> None:
        self.sent.append((email, code))

    def code(self, email: str) -> str:
        found = [code for address, code in self.sent if address == email]
        assert found and re.fullmatch(r"\d{6}", found[-1])
        return found[-1]


def new_client(origin: str | None = ORIGIN) -> TestClient:
    """A browser: its own cookies."""
    return TestClient(app, headers={"Origin": origin} if origin else {})


def login(client: TestClient, mailbox: Mailbox, email: str = "seller@example.test"):
    asked = client.post("/auth/otp/request", json={"email": email})
    assert asked.status_code == 202, asked.text
    answer = client.post(
        "/auth/otp/verify", json={"email": email, "code": mailbox.code(email)}
    )
    return answer


def overrides(connect, mailbox: Mailbox, limiter: FakeLimiter) -> dict:
    def connection():
        yield connect()

    from lguitou_api.http import connection as real

    return {
        real: connection,
        accounts.code_sender: lambda: mailbox,
        accounts.limiter: lambda: limiter,
    }
