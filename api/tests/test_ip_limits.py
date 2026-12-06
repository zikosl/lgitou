"""Hidden limits per network address. SYNTHETIC."""

from types import SimpleNamespace

import pytest
from account_helpers import KEY, FakeLimiter, Mailbox, new_client, overrides

from lguitou_api.accounts import api as accounts
from lguitou_api.main import app


def _from(host):
    return SimpleNamespace(client=SimpleNamespace(host=host) if host else None)


@pytest.mark.parametrize(
    ("host", "counted"),
    [
        ("105.101.2.3", "105.101.2.3"),
        ("2a01:cb00:1:2:aaaa:bbbb:cccc:dddd", "2a01:cb00:1:2::/64"),
        ("2a01:cb00:1:2::1", "2a01:cb00:1:2::/64"),
        ("::ffff:105.101.2.3", "105.101.2.3"),
        ("testclient", "testclient"),
        (None, "unknown"),
    ],
)
def test_one_ipv6_line_is_one_address(host, counted):
    assert accounts.address(_from(host)) == counted


@pytest.fixture
def web(monkeypatch, db, connect):
    monkeypatch.setenv("ACCOUNTS", "on")
    monkeypatch.setenv("AUTH_HMAC_KEY", KEY)
    limiter = FakeLimiter()
    app.dependency_overrides.update(overrides(connect, Mailbox(), limiter))
    yield new_client(), limiter
    app.dependency_overrides.clear()


def test_price_list_is_capped_without_touching_the_search_budget(web):
    client, limiter = web
    assert client.get("/auth/founding").status_code == 200
    limiter.counts[("cap:prices:testclient", 60)] = 119
    assert client.get("/auth/founding").status_code == 200
    refused = client.get("/auth/plans")
    assert refused.status_code == 429
    assert refused.json()["detail"]["code"] == "too_fast"
    assert [key for key, _ in limiter.counts] == ["cap:prices:testclient"]


def test_reports_are_capped_per_address(web):
    client, limiter = web

    def report():
        return client.post("/offers/999999/report", json={"reason": "price"})

    assert report().json()["detail"]["code"] == "offer_not_found"
    limiter.counts[("cap:report:testclient", 3600)] = 29
    assert report().status_code == 404
    assert report().status_code == 429


def test_caps_stay_open_when_redis_is_down(web):
    client, limiter = web
    limiter.down = True
    assert client.get("/auth/founding").status_code == 200
