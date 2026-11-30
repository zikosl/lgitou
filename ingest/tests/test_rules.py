"""Local rules that read a post without any model.

The posts below are invented, written the way the collected channels write.
"""

from decimal import Decimal

import pytest

from lguitou_ingest.masking import mask_for_llm
from lguitou_ingest.rules import read_post


def read(text, *, has_photos=True):
    return read_post(mask_for_llm(text).text, has_photos=has_photos).items


def only(text, **options):
    items = read(text, **options)
    assert len(items) == 1
    return items[0]


@pytest.mark.parametrize(
    ("written", "price"),
    [
        ("Prix: 1500 da", 1500),
        ("السعر 1 200 دج", 1200),
        ("ثمنها 850 DZD", 850),
        ("1.250 دينار", 1250),
        ("سعر 42 الف", 420),
        ("😱 سعر 210 الف ", 2100),
        ("105الاف 🔥", 1050),
        ("120 alf", 1200),
        ("٤٥ آلاف", 450),
        ("15 الف دج", 15000),
        ("السعر: 1500", 1500),
    ],
)
def test_the_price_is_read_as_it_is_written(written, price):
    assert only(f"منتوج تجريبي\n{written}").price_dzd == Decimal(price)


@pytest.mark.parametrize(
    "written",
    [
        "السعر 120",  # dinars or thousands of centimes?
        "سعر مليون",
        "السعر 4500 سنتيم",
        "Brosse 3D 2000W",
        "التوصيل 400 دج",  # a delivery fee
        "السعر في الخاص",
        "للطلب 0550000001",
        "الأقل 100 حبة",
    ],
)
def test_an_unclear_price_stays_empty(written):
    assert only(f"منتوج تجريبي\n{written}").price_dzd is None


def test_two_prices_for_one_product_are_not_guessed():
    item = only("خلاط\nبالتجزئة 2000 دج\n1700 دج")

    assert item.price_dzd is None and item.title == "خلاط"


def test_a_complete_post():
    item = only(
        "صووووولد 😎\n"
        "ايا شد روحك 🤪\n"
        "شاحن Type C 🧲\n"
        "‎ أقل كمية 100 حبة \n"
        "البيع بالجملة\n"
        "‎مع امكانية التوصيل 🚛\n"
        "‎سعر 42 الف \n"
        "العنوان: العلمة\n"
        "☏0550000001☏"
    )

    assert item.title == "شاحن Type C"
    assert (item.price_dzd, item.min_qty, item.wilaya_code) == (420, 100, 19)
    # Nobody wrote what one price buys.
    assert item.price_unit is None


@pytest.mark.parametrize(
    ("text", "title"),
    [
        ("Montre T500 ✅️\nPrix: 1500 da", "Montre T500"),
        ("B350 🥇🥇\nAvec kit\nالسعر 280 ألف", "B350"),
        ("Huile Test 200 ml\n31 الف جملة فقط ✅", "Huile Test 200 ml"),
        ("خلاط كهربائي بسعر 1500 دج", "خلاط كهربائي"),
        ("Airpods test 600 da la pièce", "Airpods test"),
        ("الجديد فالحطة\n🔥🔥", None),
        ("105الاف 🔥", None),
        ("للطلب عبر الواتساب\n0550000001", None),
    ],
)
def test_the_title_is_the_product_words_only(text, title):
    assert only(text).title == title


@pytest.mark.parametrize(
    ("text", "unit"),
    [
        ("سلعة\n1500 دج للحبة", "piece"),
        ("سلعة\nالدزينة 1500 دج", "dozen"),
        ("سلعة\n1500 DA le carton", "carton"),
        ("سلعة\n1500 دج", None),
    ],
)
def test_the_unit_is_the_one_written_beside_the_price(text, unit):
    assert only(text).price_unit == unit


@pytest.mark.parametrize(
    "written",
    ["الأقل 6 حبات", "اقل طلبية: 6", "minimum 6 pièces", "ابتداء من 6", "min 6"],
)
def test_the_minimum_quantity(written):
    assert only(f"سلعة\n900 دج\n{written}").min_qty == 6


@pytest.mark.parametrize(
    ("written", "unit"),
    [
        ("الأقل 6 حبات", "piece"),
        ("أقل كمية 100 حبة", "piece"),
        ("الأقل 2 كرطونة", "carton"),
        ("minimum 3 cartons", "carton"),
        ("الأقل 2 دزينة", "dozen"),
        ("min 10 pcs", "piece"),
        ("الأقل 6", None),
        ("الأقل 6\nكرطونة جديدة", None),
    ],
)
def test_the_unit_of_the_minimum_is_the_one_right_after_it(written, unit):
    assert only(f"سلعة\n900 دج\n{written}").min_qty_unit == unit


@pytest.mark.parametrize(
    ("text", "wilaya"),
    [
        ("سلعة\nمحلنا في وهران", 31),
        ("Article\nadresse: El Eulma", 19),
        ("سلعة\nالتوصيل من وهران حتى عنابة", None),
        ("سلعة\nوهران و سطيف", None),
        ("سلعة\nالتوصيل متوفر 69ولاية", None),
    ],
)
def test_the_wilaya_only_when_one_is_named(text, wilaya):
    assert only(text).wilaya_code == wilaya


def test_a_price_list_gives_one_item_per_line():
    items = read(
        "وصل اليوم\nشاحن سامسونغ 350 دج\nكابل ايفون 200 دج\nسماعات بلوتوث 90 الف\n"
        "الأقل 10"
    )

    assert [(i.title, i.price_dzd, i.min_qty) for i in items] == [
        ("شاحن سامسونغ", 350, 10),
        ("كابل ايفون", 200, 10),
        ("سماعات بلوتوث", 900, 10),
    ]


@pytest.mark.parametrize(
    "text", ["تصبحون على خير ❤️", "واتساب الخاص بنا.\n\nhttps://wa.me/message/ABC", ""]
)
def test_a_message_without_photo_or_price_offers_nothing(text):
    assert read(text, has_photos=False) == ()


def test_a_priced_message_without_photo_is_an_offer():
    assert only("شاحن\n350 دج", has_photos=False).price_dzd == 350


def test_a_phone_number_is_never_a_price_or_a_title():
    item = only("Prix 0550000001\n0661 00 00 02 دج")

    assert item.price_dzd is None and item.title is None
