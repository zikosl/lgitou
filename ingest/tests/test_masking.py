"""Contacts and names are hidden before a text reaches an LLM.

Every number, name and handle below is invented.
"""

import re

import pytest

from lguitou_ingest.masking import (
    EMAIL,
    HANDLE,
    LINK,
    NAME,
    PHONE,
    Contacts,
    mask_for_llm,
    normalize_phone,
)

MOBILE = "+213550000001"
FIXED = "+21331000002"


def digits_left(text: str) -> str:
    """Every decimal digit left in the text, as ASCII."""
    return "".join(str(int(char)) for char in text if char.isdecimal())


@pytest.mark.parametrize(
    "written",
    [
        "0550000001",
        "0550 00 00 01",
        "0550.00.00.01",
        "0550-00-00-01",
        "05 50 00 00 01",
        "055/000/00/01",
        "(0550) 000001",
        "+213550000001",
        "+213 550 00 00 01",
        "+213 (0) 550 00 00 01",
        "00213550000001",
        "213550000001",
        "٠٥٥٠٠٠٠٠٠١",
        "۰۵۵۰۰۰۰۰۰۱",
        "０５５００００００１",
        "0550‏000​001",
        "0️⃣5️⃣5️⃣0️⃣0️⃣0️⃣0️⃣0️⃣0️⃣1️⃣",
        "0550ـ000ـ001",
        "0550 — 000 — 001",
        "0550 000 001",
    ],
)
def test_a_mobile_number_is_hidden_however_it_is_written(written):
    # Words around the number are known ones: an unknown word on such a short
    # line would be hidden as a name.
    masked = mask_for_llm(f"للطلب {written} واتساب")

    assert masked.contacts.phones == (MOBILE,)
    assert PHONE in masked.text
    assert digits_left(masked.text) == ""
    assert masked.text.startswith("للطلب ") and masked.text.endswith(" واتساب")


def test_a_fixed_line_is_hidden():
    masked = mask_for_llm("Tel: 031 00 00 02")

    assert masked.contacts.phones == (FIXED,)
    assert digits_left(masked.text) == ""


def test_numbers_on_two_lines_stay_two_numbers():
    masked = mask_for_llm("0550000001\n0660000003")

    assert masked.contacts.phones == (MOBILE, "+213660000003")
    assert masked.text == f"{PHONE}\n{PHONE}"


def test_the_same_number_is_listed_once():
    masked = mask_for_llm("0550000001 / +213550000001")

    assert masked.contacts.phones == (MOBILE,)
    assert digits_left(masked.text) == ""


@pytest.mark.parametrize(
    "written, expected",
    [
        ("+33 6 00 00 00 04", "+33600000004"),
        ("0033600000004", "+33600000004"),
        ("550000001", MOBILE),
        ("00007999990000000005", "+007999990000000005"),
    ],
)
def test_other_shapes_never_reach_the_model(written, expected):
    masked = mask_for_llm(f"contact {written}")

    assert digits_left(masked.text) == ""
    assert masked.contacts.phones
    if not written.startswith("0000"):
        assert masked.contacts.phones == (expected,)


@pytest.mark.parametrize(
    "text",
    [
        "السعر 1200 دج للقطعة",
        "prix 850 DA, minimum 12 pièces",
        "الجملة: 1 050 1 200 1 400",
        "المقاسات 36 38 40 42 44",
        "اعمار 06 08 10 12 14",
        "كرتون 48 حبة ب 15000 دج",
        "السعر: 12000000",
        "12000000 دج",
        "وصل يوم 05/11/2026",
        "موديل A52 128GB",
        "من 3 حتى 5 ايام",
    ],
)
def test_prices_quantities_sizes_and_dates_stay_readable(text):
    masked = mask_for_llm(text)

    assert masked.text == text
    assert masked.contacts == Contacts()
    assert masked.names == 0


@pytest.mark.parametrize(
    "text",
    [
        "المنتج 6130000000015 متوفر",  # Algerian EAN-13, valid check digit
        "ref 6901234567892",  # Chinese EAN-13
        "code barre: 012345678905",  # UPC announced as a barcode
        "باركود 12345670",  # EAN-8 announced as a barcode
    ],
)
def test_a_barcode_is_not_a_phone_number(text):
    masked = mask_for_llm(text)

    assert masked.text == text
    assert masked.contacts == Contacts()


@pytest.mark.parametrize(
    "text",
    [
        "6130000000012",  # wrong check digit: not believed to be a barcode
        "8613800000007",  # 13 digits, a foreign mobile without "+"
        "code barre 0550000001",  # a mobile stays a mobile whatever is announced
        "EAN 213550000001",
        "00213550000001",
    ],
)
def test_a_phone_like_number_is_still_hidden_near_barcode_rules(text):
    masked = mask_for_llm(text)

    assert masked.contacts.phones
    assert PHONE in masked.text


def test_a_barcode_and_a_phone_on_the_same_post():
    masked = mask_for_llm("EAN 6130000000015\n0550000001")

    assert masked.text == f"EAN 6130000000015\n{PHONE}"
    assert masked.contacts.phones == (MOBILE,)


def test_a_price_next_to_a_phone_number_survives():
    masked = mask_for_llm("السعر 1200 دج\n0550000001\nالكمية 12")

    assert masked.text == f"السعر 1200 دج\n{PHONE}\nالكمية 12"


def test_emails_links_and_handles_are_hidden_and_kept_apart():
    masked = mask_for_llm(
        "mail test.user@example.com\n"
        "https://wa.me/213550000001\n"
        "t.me/chaine_test\n"
        "@vendeur_test"
    )

    assert masked.text == f"mail {EMAIL}\n{LINK}\n{LINK}\n{HANDLE}"
    assert masked.contacts.emails == ("test.user@example.com",)
    assert masked.contacts.links == ("https://wa.me/213550000001", "t.me/chaine_test")
    assert masked.contacts.handles == ("@vendeur_test",)
    assert masked.contacts.phones == (MOBILE,)


@pytest.mark.parametrize(
    "text, account",
    [
        ("insta: boutique_test", "boutique_test"),
        ("Instagram : boutique.test", "boutique.test"),
        ("انستغرام: boutique_test", "boutique_test"),
        ("tiktok=boutique_test", "boutique_test"),
    ],
)
def test_a_social_account_without_at_sign_is_hidden(text, account):
    masked = mask_for_llm(text)

    assert account not in masked.text
    assert masked.contacts.handles == (account,)


@pytest.mark.parametrize(
    "text, name",
    [
        ("تواصلوا مع السيد فلان", "فلان"),
        ("السيدة فلانة ترحب بكم", "فلانة"),
        ("أبو فلان للجملة", "فلان"),
        ("اخوكم فلان", "فلان"),
        ("Mr Foulan vous accueille", "Foulan"),
        ("chez Foulan Testi", "Testi"),
        ("Gérant: Foulan", "Foulan"),
        ("abou foulan gros", "foulan"),
        ("فلان 0550000001", "فلان"),
        ("Foulan : 0550 00 00 01", "Foulan"),
        ("سلعة جديدة\n~ Foulan Testi", "Testi"),
    ],
)
def test_a_marked_name_is_hidden(text, name):
    masked = mask_for_llm(text)

    assert name not in masked.text
    assert NAME in masked.text
    assert masked.names >= 1


@pytest.mark.parametrize(
    "text",
    [
        "للطلب واتساب 0550000001",
        "contact whatsapp 0550000001",
        "تواصلوا معنا على الرقم 0550000001",
        "العلمة سطيف 0550000001",
        "توصيل 58 ولاية",
        "chez nous le meilleur prix",
    ],
)
def test_usual_words_are_not_taken_for_names(text):
    masked = mask_for_llm(text)

    assert NAME not in masked.text
    assert masked.names == 0


def test_a_name_alone_in_a_sentence_is_a_known_gap():
    # Documented limit: no marker, no phone on the line. Do not claim otherwise.
    masked = mask_for_llm("فلان يقول لكم السلعة وصلت اليوم من الميناء")

    assert "فلان" in masked.text


@pytest.mark.parametrize("text", [None, ""])
def test_no_text(text):
    masked = mask_for_llm(text)

    assert masked.text == ""
    assert masked.contacts == Contacts()


def test_masking_twice_changes_nothing():
    first = mask_for_llm(
        "السيد فلان 0550000001\n@vendeur_test https://t.me/chaine_test"
    )
    second = mask_for_llm(first.text)

    assert second.text == first.text
    assert second.contacts == Contacts()


def test_no_phone_like_run_of_digits_is_left():
    text = "A 0550000001 B +213 660 00 00 03 C 031000002 D 00213770000006"

    masked = mask_for_llm(text)

    assert not re.search(r"[0-9]{4,}", masked.text)
    assert len(masked.contacts.phones) == 4


@pytest.mark.parametrize(
    "value, expected",
    [
        ("0550000001", MOBILE),
        ("+213 550 000 001", MOBILE),
        ("00213 0550000001", MOBILE),
        ("031000002", FIXED),
    ],
)
def test_normalize_phone(value, expected):
    assert normalize_phone(value) == expected
