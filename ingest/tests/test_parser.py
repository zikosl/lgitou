"""Parser tests on SYNTHETIC pages. They do not prove that real pages parse."""

from datetime import datetime, timezone

import pytest

from lguitou_ingest.parser import ParseError, content_hash, parse_page

CHANNEL = "synthetic_shop"
PHOTO_URL = "https://cdn4.telesco.pe/file/synthetic-a.jpg"


def test_synthetic_page(synthetic_page):
    page = parse_page(synthetic_page, CHANNEL)

    assert [post.message_id for post in page.posts] == [10, 11]
    assert page.message_ids == {1, 10, 11, 12, 13, 14}
    assert page.skipped == [(14, "video")]
    assert page.warnings == []
    assert page.oldest_posted_at == datetime(2026, 11, 27, 9, 30, tzinfo=timezone.utc)


def test_single_post(synthetic_page):
    post = parse_page(synthetic_page, CHANNEL).posts[0]

    assert post.album_message_ids == ()
    assert post.is_edited is False
    assert post.body == "طقم كيسان تجريبي ✅\nالسعر: 850 دج & أقل كمية 12\n0000 00 00 00"
    # Neither the avatar, the quoted message nor the link preview.
    assert [(p.message_id, p.url) for p in post.photos] == [
        (10, "https://cdn4.telesco.pe/file/synthetic-10.jpg")
    ]


def test_album_is_keyed_by_its_lowest_id(synthetic_page):
    post = parse_page(synthetic_page, CHANNEL).posts[1]

    assert post.message_id == 11
    assert post.album_message_ids == (11, 12, 13)
    assert post.is_edited is True
    # Nested text blocks are read once.
    assert post.body == "Ensemble synthétique, prix en privé"
    assert [p.message_id for p in post.photos] == [11, 12]
    assert post.photos[1].url == "https://cdn5.cdn-telegram.org/file/synthetic-12.jpg"


def test_hash_ignores_urls_and_views(synthetic_page):
    changed = synthetic_page.replace("synthetic-10.jpg", "another-token.jpg").replace(
        "1.2K", "5.6K"
    )
    first = parse_page(synthetic_page, CHANNEL).posts[0]
    second = parse_page(changed, CHANNEL).posts[0]

    assert first.photos != second.photos
    assert first.content_hash == second.content_hash
    assert len(first.content_hash) == 64


def test_hash_follows_text_ids_and_photo_count():
    base = content_hash("a", [1], 1)

    assert content_hash("b", [1], 1) != base
    assert content_hash("a", [1, 2], 1) != base
    assert content_hash("a", [1], 2) != base
    assert content_hash("a", [2, 1], 1) == content_hash("a", [1, 2], 1)


def test_empty_history_returns_an_empty_page(build_page):
    page = parse_page(build_page(), CHANNEL)

    assert page.posts == [] and page.message_ids == set()


@pytest.mark.parametrize(
    "old, new",
    [
        # History container renamed.
        ("tgme_channel_history", "renamed_history"),
        # Date moved elsewhere.
        ("tgme_widget_message_date", "renamed_date"),
        # Another channel's messages.
        ('data-post="Synthetic_Shop/10"', 'data-post="other_channel/10"'),
        ('data-post="Synthetic_Shop/10"', 'data-id="10"'),
        # Photo address moved out of the style attribute.
        ("background-image:url('https://cdn4.telesco.pe/file/synthetic-10.jpg')", ""),
        # Album item links changed.
        ("synthetic_shop/12?single", "synthetic_shop/album/12"),
        ('datetime="2026-11-27T09:30:00+00:00"', 'datetime="yesterday"'),
        ('datetime="2026-11-27T09:30:00+00:00"', 'datetime="2026-11-27T09:30:00"'),
    ],
)
def test_changed_markup_fails_loudly(synthetic_page, old, new):
    assert old in synthetic_page

    with pytest.raises(ParseError):
        parse_page(synthetic_page.replace(old, new), CHANNEL)


def test_renamed_message_class_fails(build_page, message):
    html = build_page(message(5)).replace(
        'class="tgme_widget_message"', 'class="tgme_widget_post"'
    )

    with pytest.raises(ParseError):
        parse_page(html, CHANNEL)


def test_renamed_text_and_photo_classes_fail(build_page, message):
    html = build_page(message(5, photos=[PHOTO_URL]))
    html = html.replace("tgme_widget_message_text", "x_text").replace(
        "tgme_widget_message_photo_wrap", "x_photo"
    )

    with pytest.raises(ParseError):
        parse_page(html, CHANNEL)


def test_renamed_photo_class_fails_even_with_text(build_page, message):
    html = build_page(message(5, photos=[PHOTO_URL])).replace(
        "tgme_widget_message_photo_wrap", "x_photo"
    )

    with pytest.raises(ParseError):
        parse_page(html, CHANNEL)


def test_page_without_any_text_is_reported(build_page, message):
    messages = [message(i, text=None, photos=[PHOTO_URL]) for i in (5, 6, 7)]

    page = parse_page(build_page(*messages), CHANNEL)

    assert len(page.posts) == 3
    assert any("no text" in warning for warning in page.warnings)


def test_error_page_is_not_a_channel():
    with pytest.raises(ParseError):
        parse_page("<html><body><h1>Too many requests</h1></body></html>", CHANNEL)


def test_deeply_nested_page_is_refused():
    with pytest.raises(ParseError):
        parse_page("<div>" * 1000, CHANNEL)


def test_nul_characters_are_removed(build_page, message):
    page = parse_page(build_page(message(5, text="a\x00b")), CHANNEL)

    assert "\x00" not in page.posts[0].body


def _album_frame(inside, text='''texte synthetique'''):
    block = (
        '<div class="tgme_widget_message text_not_supported_wrap" '
        f'data-post="{CHANNEL}/20">'
        '<div class="tgme_widget_message_grouped_wrap js-message_grouped_wrap">'
        '<div class="tgme_widget_message_grouped js-message_grouped">'
        f'<div class="tgme_widget_message_grouped_layer">{inside}</div></div></div>'
        + (f'<div class="tgme_widget_message_text">{text}</div>' if text else '')
        + f'<a class="tgme_widget_message_date" href="https://t.me/{CHANNEL}/20">'
        '<time datetime="2026-11-20T10:00:00+00:00">x</time></a></div>'
    )
    return f'<section class="tgme_channel_history">{block}</section>'


def test_an_album_the_preview_does_not_show_keeps_its_text():
    page = parse_page(_album_frame(''), CHANNEL)

    assert [(post.message_id, post.body, post.photos) for post in page.posts] == [
        (20, 'texte synthetique', ())
    ]
    assert page.warnings == ['1 album(s) not shown by the preview']


def test_an_empty_album_without_text_is_skipped_not_failed():
    page = parse_page(_album_frame('', text=''), CHANNEL)

    assert page.posts == []
    assert page.skipped == [(20, 'album not shown by the preview')]
    assert 20 in page.message_ids


def test_an_album_with_unknown_item_markup_is_still_an_error():
    inside = f'<a class="renamed_item" href="https://t.me/{CHANNEL}/20"></a>'

    with pytest.raises(ParseError, match='album without items'):
        parse_page(_album_frame(inside), CHANNEL)
