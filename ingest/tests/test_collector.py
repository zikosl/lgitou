"""Paging logic, with a fake transport and SYNTHETIC pages."""

from datetime import datetime, timedelta, timezone

import pytest

from lguitou_ingest import collector
from lguitou_ingest.net import Response
from lguitou_ingest.parser import ParseError

CHANNEL = "synthetic_shop"
URL = f"https://t.me/s/{CHANNEL}"


def fetch(fetcher, after_id=0, max_pages=5, days=14):
    return collector.fetch_channel(
        fetcher,
        CHANNEL,
        after_id=after_id,
        cutoff=datetime.now(timezone.utc) - timedelta(days=days),
        max_pages=max_pages,
    )


def test_goes_back_to_the_resume_point(transport, fetcher, build_page, message):
    transport.page(build_page(message(30), message(31)))
    transport.page(build_page(message(20), message(21)), before=30)

    result = fetch(fetcher, after_id=21)

    assert [post.message_id for post in result.posts] == [20, 21, 30, 31]
    assert result.highest_id == 31 and result.complete and result.pages == 2


def test_one_page_when_already_up_to_date(transport, fetcher, build_page, message):
    transport.page(build_page(message(30), message(31)))

    assert fetch(fetcher, after_id=31).pages == 1


def test_stops_at_old_posts(transport, fetcher, build_page, message):
    old = datetime.now(timezone.utc) - timedelta(days=30)
    transport.page(build_page(message(30, when=old), message(31)))

    result = fetch(fetcher)

    assert result.pages == 1 and result.complete


def test_page_limit_is_reported(transport, fetcher, build_page, message):
    transport.page(build_page(message(30)))

    result = fetch(fetcher, after_id=2, max_pages=1)

    assert not result.complete


def test_beginning_of_channel(transport, fetcher, build_page, message):
    transport.page(build_page(message(30)))
    transport.page(build_page(), before=30)

    result = fetch(fetcher)

    assert result.complete and result.highest_id == 30


def test_empty_latest_page_fails(transport, fetcher, build_page):
    transport.page(build_page())

    with pytest.raises(ParseError):
        fetch(fetcher)


def test_paging_that_does_not_move_fails(transport, fetcher, build_page, message):
    transport.page(build_page(message(30)))
    transport.page(build_page(message(30)), before=30)

    with pytest.raises(ParseError):
        fetch(fetcher)


@pytest.mark.parametrize(
    "location",
    [f"https://t.me/{CHANNEL}", "https://t.me/s/other_channel"],
)
def test_redirect_away_from_preview(transport, fetcher, location):
    transport.routes[URL] = Response(302, {"location": location})

    with pytest.raises(collector.ChannelUnavailable):
        fetch(fetcher)
    assert transport.requests == [URL]


def test_non_html_answer_fails(transport, fetcher):
    transport.routes[URL] = Response(200, {"content-type": "application/json"}, b"{}")

    with pytest.raises(ParseError):
        fetch(fetcher)
