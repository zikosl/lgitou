"""Login codes, sessions, flags and account deletion (decision 0009). SYNTHETIC."""

import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

pytest.importorskip("PIL")
pytest.importorskip("imagehash")

from account_helpers import (  # noqa: E402
    KEY,
    ORIGIN,
    FakeLimiter,
    Mailbox,
    login,
    new_client,
    overrides,
)
from fastapi.testclient import TestClient  # noqa: E402

from lguitou_api import limits  # noqa: E402
from lguitou_api.accounts import api as accounts  # noqa: E402
from lguitou_api.accounts import mail, otp, sessions, settings  # noqa: E402
from lguitou_api.main import app  # noqa: E402

EMAIL = "seller@example.test"


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setenv("ACCOUNTS", "on")
    monkeypatch.setenv("AUTH_HMAC_KEY", KEY)


@pytest.fixture
def mailbox():
    return Mailbox()


@pytest.fixture
def counters():
    return FakeLimiter()


@pytest.fixture
def wired(on, db, connect, mailbox, counters):
    app.dependency_overrides.update(overrides(connect, mailbox, counters))
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def client(wired):
    return new_client()


def rows(db, table: str) -> int:
    return db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


# --- Flags ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "environ",
    [
        # Outside this machine, nothing that opens the server is accepted.
        {"ACCOUNTS": "off"},
        {"APP_ENV": "production", "ACCOUNTS": "off", "AUTH_HMAC_KEY": KEY},
        {"APP_ENV": "locale", "ACCOUNTS": "off"},
        {"AUTH_HMAC_KEY": KEY, "OTP_DEV_PRINT": "1",
         "ALLOWED_ORIGINS": "https://example.test"},
        # Accounts need their key, and production its web address.
        {"APP_ENV": "local"},
        {"APP_ENV": "local", "AUTH_HMAC_KEY": "short"},
        {"AUTH_HMAC_KEY": KEY},
    ],
)
def test_unsafe_settings_are_refused(environ):
    with pytest.raises(settings.SettingsError):
        settings.load(environ)


def test_what_is_missing_or_misspelt_stays_closed():
    conf = settings.load(
        {"ACCOUNTS": "offf", "AUTH_HMAC_KEY": KEY, "APP_ENV": "local",
         "OTP_DEV_PRINT": "yes"}
    )
    assert conf.accounts and conf.local and not conf.otp_dev_print
    production = settings.load(
        {"AUTH_HMAC_KEY": KEY, "ALLOWED_ORIGINS": " https://example.test/ , "}
    )
    assert not production.local and production.accounts
    assert production.origins == {"https://example.test"}


def test_the_server_does_not_start_with_unsafe_settings(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    with pytest.raises(settings.SettingsError):
        with TestClient(app):
            pass


def test_the_server_starts_with_local_settings():
    with TestClient(app) as started:
        assert started.get("/health").status_code == 200


def test_accounts_off_asks_for_nothing(db, connect):
    app.dependency_overrides.update(overrides(connect, Mailbox(), FakeLimiter()))
    try:
        visitor = new_client(origin=None)
        assert visitor.get("/auth/me").json() == {
            "accounts": False, "user": None, "plan": None,
        }
        assert visitor.get("/search/text?q=sac").status_code == 200
        answer = visitor.post("/auth/otp/request", json={"email": EMAIL})
        assert answer.json()["detail"]["code"] == "accounts_off"
    finally:
        app.dependency_overrides.clear()


# --- What needs a session ------------------------------------------------------


def test_searching_needs_a_session(client, db):
    for answer in (
        client.get("/search/text?q=sac"),
        client.post("/search/photo", content=b"not even read"),
    ):
        assert answer.status_code == 401
        assert answer.json()["detail"]["code"] == "auth_required"
    assert rows(db, "searches") == 0


def test_a_made_up_cookie_is_not_a_session(client):
    client.cookies.set(accounts.COOKIE, "made-up-token")
    assert client.get("/search/text?q=sac").status_code == 401
    assert client.get("/auth/me").json() == {
        "accounts": True, "user": None, "plan": None,
    }


def test_what_arrived_today_stays_open(client):
    assert client.get("/today").status_code == 200
    assert client.get("/offers/1").status_code == 404
    assert client.get("/health").status_code == 200


# --- Login ---------------------------------------------------------------------


def test_a_code_opens_an_account_then_the_same_one_again(client, mailbox, db):
    first = login(client, mailbox, "  Seller@Example.TEST ".strip().lower())
    assert first.status_code == 200 and first.json()["new_account"] is True
    cookie = first.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert "max-age=2592000" in cookie and "secure" not in cookie
    assert first.headers["cache-control"] == "no-store"
    assert client.get("/auth/me").json()["user"]["email"] == EMAIL
    assert client.get("/search/text?q=sac").status_code == 200

    again = login(new_client(), mailbox)
    assert again.json()["new_account"] is False
    assert rows(db, "users") == 1


def test_the_cookie_is_secure_outside_this_machine(wired, mailbox, monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("ALLOWED_ORIGINS", ORIGIN)
    answer = login(new_client(), mailbox)
    assert "secure" in answer.headers["set-cookie"].lower()


def test_neither_code_nor_token_is_stored(client, mailbox, db):
    login(client, mailbox)
    token = client.cookies[accounts.COOKIE]
    code = mailbox.code(EMAIL)
    stored = db.execute("SELECT token_hash FROM sessions").fetchone()[0]
    assert stored == sessions.token_hash(token) != token
    mac = db.execute("SELECT code_mac FROM otp_codes").fetchone()[0]
    assert code not in mac and len(mac) == 64
    # Without the key, the table does not tell which code it was.
    assert mac != otp._mac(b"another key", EMAIL, code)


def test_a_new_login_replaces_the_token(client, mailbox, db):
    login(client, mailbox)
    old = client.cookies[accounts.COOKIE]
    login(client, mailbox)
    assert client.cookies[accounts.COOKIE] != old
    assert sessions.find(db, old) is None


def test_logout_ends_the_session_on_the_server(client, mailbox, db):
    login(client, mailbox)
    token = client.cookies[accounts.COOKIE]
    assert client.post("/auth/logout").status_code == 204
    assert accounts.COOKIE not in client.cookies
    # A copy of the cookie is worth nothing any more.
    thief = new_client()
    thief.cookies.set(accounts.COOKIE, token)
    assert thief.get("/search/text?q=sac").status_code == 401
    assert client.post("/auth/logout").status_code == 204


def test_an_expired_session_is_refused(client, mailbox, db):
    login(client, mailbox)
    db.execute("UPDATE sessions SET expires_at = now() - interval '1 second'")
    assert client.get("/search/text?q=sac").status_code == 401


# --- Refused codes -------------------------------------------------------------


def verify(client, code, email=EMAIL):
    return client.post("/auth/otp/verify", json={"email": email, "code": code})


def wrong(code: str) -> str:
    return f"{(int(code) + 1) % 1_000_000:06d}"


@pytest.mark.parametrize("code", ["", "12345", "1234567", "abcdef", "١٢٣٤٥٦"])
def test_a_badly_formed_code_is_refused(client, code):
    assert verify(client, code).json()["detail"]["code"] == "bad_code"


def test_a_used_code_is_refused(client, mailbox):
    login(client, mailbox)
    assert verify(new_client(), mailbox.code(EMAIL)).status_code == 400


def test_an_expired_code_is_refused(client, mailbox, db):
    client.post("/auth/otp/request", json={"email": EMAIL})
    db.execute("UPDATE otp_codes SET expires_at = now() - interval '1 second'")
    assert verify(client, mailbox.code(EMAIL)).status_code == 400
    assert rows(db, "users") == 0


def test_a_new_code_closes_the_older_one(client, mailbox, monkeypatch):
    numbers = iter([111111, 222222])
    monkeypatch.setattr(otp.secrets, "randbelow", lambda limit: next(numbers))
    client.post("/auth/otp/request", json={"email": EMAIL})
    client.post("/auth/otp/request", json={"email": EMAIL})
    assert verify(client, "111111").status_code == 400
    assert verify(client, "222222").status_code == 200


def test_a_code_belongs_to_its_address(client, mailbox):
    client.post("/auth/otp/request", json={"email": EMAIL})
    answer = verify(client, mailbox.code(EMAIL), email="other@example.test")
    assert answer.status_code == 400


def test_the_sixth_try_is_refused_even_with_the_right_code(client, mailbox, db):
    client.post("/auth/otp/request", json={"email": EMAIL})
    code = mailbox.code(EMAIL)
    for _ in range(otp.MAX_ATTEMPTS):
        assert verify(client, wrong(code)).status_code == 400
    assert verify(client, code).status_code == 400
    assert rows(db, "users") == 0


def together(connect, count: int, call) -> list:
    """Run ``call(connection)`` in ``count`` threads that start together."""
    connections = [connect() for _ in range(count)]
    start = threading.Barrier(count)

    def run(conn):
        start.wait(timeout=30)
        return call(conn)

    with ThreadPoolExecutor(count) as pool:
        return list(pool.map(run, connections))


def test_fifty_tries_together_use_five(db, connect):
    key = KEY.encode()
    code = otp.create_code(db, key, EMAIL)
    answers = together(
        connect, 50, lambda conn: otp.verify_code(conn, key, EMAIL, wrong(code))
    )
    assert not any(answers)
    assert db.execute("SELECT attempts FROM otp_codes").fetchone()[0] == 5
    assert not otp.verify_code(db, key, EMAIL, code)


def test_the_right_code_sent_twice_together_gets_in_once(db, connect):
    key = KEY.encode()
    code = otp.create_code(db, key, EMAIL)
    answers = together(
        connect, 5, lambda conn: otp.verify_code(conn, key, EMAIL, code)
    )
    assert sorted(answers) == [False] * 4 + [True]


# --- Limits on asking for codes ------------------------------------------------


def ask(client, email=EMAIL):
    return client.post("/auth/otp/request", json={"email": email})


def test_three_codes_per_hour_and_address(client, mailbox, db):
    assert [ask(client).status_code for _ in range(4)] == [202, 202, 202, 429]
    assert len(mailbox.sent) == 3
    assert ask(client, "other@example.test").status_code == 202
    db.execute("UPDATE otp_codes SET created_at = now() - interval '61 minutes'")
    assert ask(client).status_code == 202


def test_codes_asked_together_stop_at_three(db, connect):
    def create(conn):
        try:
            otp.create_code(conn, KEY.encode(), EMAIL)
        except otp.TooManyCodes:
            return False
        return True

    assert sum(together(connect, 10, create)) == 3


def test_all_addresses_together_have_a_limit(client, monkeypatch):
    monkeypatch.setattr(otp, "PER_HOUR", 2)
    codes = [ask(client, f"u{n}@example.test").status_code for n in range(3)]
    assert codes == [202, 202, 429]


def test_one_network_address_asks_ten_codes_an_hour(client, monkeypatch):
    codes = [
        client.post(
            "/auth/otp/request",
            json={"email": f"u{n}@example.test"},
            # A header of the client proves nothing about where it calls from.
            headers={"X-Forwarded-For": f"10.0.0.{n}"},
        ).status_code
        for n in range(11)
    ]
    assert codes == [202] * 10 + [429]


def test_without_redis_no_code_is_sent(client, mailbox, counters, db):
    counters.down = True
    answer = ask(client)
    assert answer.status_code == 503
    assert mailbox.sent == [] and rows(db, "otp_codes") == 0


def test_without_a_way_to_send_no_code_is_made(client, db):
    del app.dependency_overrides[accounts.code_sender]
    answer = ask(client)
    assert answer.json()["detail"]["code"] == "email_unavailable"
    assert rows(db, "otp_codes") == 0


def test_a_configured_mail_server_gets_the_code(client, db, monkeypatch):
    del app.dependency_overrides[accounts.code_sender]
    monkeypatch.setenv("SMTP_HOST", "smtp.example.test")
    monkeypatch.setenv("SMTP_FROM", "codes@example.test")
    sent = []
    monkeypatch.setattr(mail, "send", lambda server, email, code: sent.append((email, code)))
    assert ask(client).status_code == 202
    [(email, code)] = sent
    assert email == EMAIL and verify(client, code).status_code == 200


def test_a_mail_that_does_not_leave_is_said(client, monkeypatch, capsys):
    del app.dependency_overrides[accounts.code_sender]
    monkeypatch.setenv("SMTP_HOST", "smtp.example.test")
    monkeypatch.setenv("SMTP_FROM", "codes@example.test")

    def refused(server, email, code):
        raise mail.MailError("SMTPAuthenticationError")

    monkeypatch.setattr(mail, "send", refused)
    answer = ask(client)
    assert answer.status_code == 503
    assert answer.json()["detail"]["code"] == "email_unavailable"
    assert EMAIL not in capsys.readouterr().err


def test_the_local_terminal_prints_the_code(client, db, monkeypatch, capsys):
    del app.dependency_overrides[accounts.code_sender]
    monkeypatch.setenv("OTP_DEV_PRINT", "1")
    assert ask(client).status_code == 202
    printed = capsys.readouterr().err
    code = printed.strip().rsplit(" ", 1)[-1]
    assert EMAIL in printed and verify(client, code).status_code == 200


def test_the_answer_is_the_same_with_or_without_an_account(client, mailbox):
    new = ask(client)
    login(new_client(), mailbox)
    known = ask(client)
    assert (new.status_code, new.json()) == (known.status_code, known.json())


@pytest.mark.parametrize(
    "email",
    ["", "a", "a@b", "a b@example.test", "a@example..test", "ا@example.test",
     "a@example.test\nb@example.test", "x" * 250 + "@example.test"],
)
def test_a_bad_address_is_refused(client, mailbox, email):
    assert ask(client, email).status_code == 400
    assert mailbox.sent == []


# --- Origin --------------------------------------------------------------------


@pytest.mark.parametrize(
    "origin", [None, "null", "https://evil.test", "http://127.0.0.1:4000"]
)
def test_changing_requests_need_our_origin(wired, mailbox, db, origin):
    stranger = new_client(origin)
    for path, body in (
        ("/auth/otp/request", {"email": EMAIL}),
        ("/auth/otp/verify", {"email": EMAIL, "code": "123456"}),
        ("/auth/logout", None),
        ("/auth/account/delete", {"confirm": "delete"}),
        ("/offers/1/report", {"reason": "other"}),
        ("/search/photo", None),
    ):
        answer = stranger.post(path, json=body)
        assert answer.status_code == 403, path
        assert answer.json()["detail"]["code"] == "bad_origin"
    assert mailbox.sent == []
    # Reading changes nothing.
    assert stranger.get("/today").status_code == 200


# --- Deletion ------------------------------------------------------------------


def test_deleting_the_account_leaves_nothing_of_the_person(client, mailbox, db):
    login(client, mailbox)
    other = new_client()
    login(other, mailbox, "other@example.test")
    client.get("/search/text?q=sac")
    user = db.execute("SELECT id FROM users WHERE email = %s", (EMAIL,)).fetchone()[0]
    device = db.execute(
        "INSERT INTO devices (user_id, device_hash) VALUES (%s, %s) RETURNING id",
        (user, "d" * 64),
    ).fetchone()[0]
    db.execute(
        "INSERT INTO searches (user_id, device_id, kind, query_text, best_tier) "
        "VALUES (%s, %s, 'name', 'sac', 5)",
        (user, device),
    )
    db.execute(
        "INSERT INTO usage_counters (user_id, kind, week_start, period_start) "
        "VALUES (%s, 'name', '2026-11-29', now())",
        (user,),
    )

    assert client.post("/auth/account/delete", json={}).status_code == 422
    answer = client.post("/auth/account/delete", json={"confirm": "delete"})

    assert answer.status_code == 204 and accounts.COOKIE not in client.cookies
    for table in ("users", "sessions", "devices", "usage_counters"):
        column = "id" if table == "users" else "user_id"
        left = db.execute(
            f"SELECT count(*) FROM {table} WHERE {column} = %s", (user,)
        ).fetchone()[0]
        assert left == 0, table
    for table in ("searches", "usage_counters"):
        assert db.execute(
            f"SELECT count(*) FROM {table} WHERE user_id = %s", (user,)
        ).fetchone()[0] == 0
    assert db.execute(
        "SELECT count(*) FROM otp_codes WHERE email = %s", (EMAIL,)
    ).fetchone()[0] == 0
    # Someone else's account is untouched.
    assert other.get("/auth/me").json()["user"]["email"] == "other@example.test"


def test_deletion_needs_a_session(client):
    answer = client.post("/auth/account/delete", json={"confirm": "delete"})
    assert answer.status_code == 401


# --- Redis ---------------------------------------------------------------------


def test_redis_counts_inside_a_window():
    limiter = limits.default_limiter()
    counter = limits.RedisLimiter(limiter.client, prefix="lgtest:")
    try:
        counter.client.delete("lgtest:k:60")
        assert [counter.hit("k", 60) for _ in range(3)] == [1, 2, 3]
        assert 0 < counter.client.ttl("lgtest:k:60") <= 60
    except limits.LimiterUnavailable:
        pytest.fail("Redis of docker-compose is not answering")
    finally:
        counter.client.delete("lgtest:k:60")


def test_an_absent_redis_is_reported():
    import redis

    gone = limits.RedisLimiter(
        redis.Redis(host="127.0.0.1", port=1, socket_connect_timeout=0.2)
    )
    with pytest.raises(limits.LimiterUnavailable):
        gone.hit("k", 60)
