"""Read a post with local rules, when no model key is set (docs/decisions/0007).

Same output as the model (:class:`answer.Item`) and the same promise: only what
is written is kept, and an unclear price stays empty. No network, no cost.

Money, as written in Algeria:

* "1500 دج", "1500 da", "1500 DZD": dinars.
* "120 الف" (also "الاف", "alf", "mille"): thousands of centimes, so 1200 DA.
  "15 الف دج" names the dinar: 15000 DA.
* "مليون", "سنتيم": left empty.
* "السعر 1500" without a unit: read from 1000 up, smaller numbers could be
  either dinars or thousands of centimes.

Give it the text with contacts already masked, so a phone number is never read
as a price.
"""

import re
import unicodedata
from decimal import Decimal

from lguitou_ingest import answer as answers
from lguitou_ingest.masking import plain_form

# Stored in offers.extractor.
NAME = "rules-1"
MIN_PRICE = Decimal(10)
# A price written without a unit is believed from here.
MIN_BARE_PRICE = Decimal(1000)

# All patterns run on masking.plain_form(): ASCII digits, every alef as "ا".
_NUMBER = (
    r"(?<![0-9.,])(?P<n>[0-9]{1,3}(?:[ .,'][0-9]{3})+(?![0-9])|[0-9]+(?:[.,][0-9]{1,2})?)"
    r"(?![0-9])"
)
_DINAR = r"(?:دج|د\.ج|دينار|(?:da|dzd|dinars?)(?![a-z]))"
_THOUSAND = r"(?:(?:الف|الاف|alf|mille)(?![a-zء-ي]))"
_MARKER = r"(?:(?:ال|ب|بال)?(?:سعر|ثمن)(?:ها|ه)?|prix|price)[ ]*[:=\-]?[ ]*"
_PRICES = (
    # (pattern, factor, smallest number believed)
    (re.compile(rf"{_NUMBER}[ ]?{_THOUSAND}[ ]?{_DINAR}", re.IGNORECASE), 1000, 1),
    (
        re.compile(rf"{_NUMBER}[ ]?{_THOUSAND}(?![ ]?{_DINAR})", re.IGNORECASE),
        10,
        1,
    ),
    (re.compile(rf"{_NUMBER}[ ]?{_DINAR}", re.IGNORECASE), 1, 1),
    (
        re.compile(
            rf"{_MARKER}{_NUMBER}"
            rf"(?![ ]?(?:{_DINAR}|{_THOUSAND}|مليون|ملاي|سنتيم|centimes?|millions?))",
            re.IGNORECASE,
        ),
        1,
        MIN_BARE_PRICE,
    ),
)
_DELIVERY = re.compile(r"توصيل|ليفريزون|الشحن|livraison", re.IGNORECASE)
_HAS_MARKER = re.compile(_MARKER, re.IGNORECASE)

_MIN_QTY = (
    re.compile(
        r"(?:(?:ال)?اقل(?: كمية| طلبية| طلب)?(?: هي)?|الحد الادنى(?: للطلب)?|"
        r"ابتدا(?:ء|ءا|ا)? من|minimum(?: de commande)?|(?<![a-z])min(?![a-z])\.?|"
        rf"[aà] partir de)[ ]*[:=\-]?[ ]*{_NUMBER}(?![ ]?(?:{_DINAR}|{_THOUSAND}))",
        re.IGNORECASE,
    ),
    re.compile(rf"{_NUMBER}[ ]?(?:حبة|حبات|قطعة|قطع|pcs|pi[eè]ces?)[ ]على الاقل", re.IGNORECASE),
)

# Market and wilaya names a seller writes to say where they are.
_WILAYAS = (
    (5, r"باتنة|batna"), (6, r"بجاية|b[eé]ja[iï]a"), (7, r"بسكرة|biskra"),
    (9, r"البليدة|blida"), (10, r"البويرة|bouira"), (12, r"تبسة|t[eé]bessa"),
    (13, r"تلمسان|tlemcen"), (14, r"تيارت|tiaret"), (15, r"تيزي وزو|tizi ouzou"),
    (16, r"الجزائر العاصمة|العاصمة|الحميز|حميز|باب الزوار|alger centre|hamiz"),
    (18, r"جيجل|jijel"), (19, r"سطيف|العلمة|s[eé]tif|eulma"),
    (21, r"سكيكدة|skikda"), (23, r"عنابة|annaba"), (24, r"قالمة|guelma"),
    (25, r"قسنطينة|constantine"), (26, r"المدية|m[eé]d[eé]a"),
    (27, r"مستغانم|mostaganem"), (28, r"المسيلة|مسيلة|m'?sila"),
    (30, r"ورقلة|ouargla"), (31, r"وهران|(?<![a-z])oran(?![a-z])"),
    (34, r"برج بوعريريج|bordj bou ?arr?eridj"), (35, r"بومرداس|boumerd[eè]s"),
    (39, r"وادي سوف|ولاية الوادي|el oued"), (40, r"خنشلة|khenchela"),
    (42, r"تيبازة|tipaza"), (43, r"ولاية ميلة|(?<![a-z])mila(?![a-z])"),
    (4, r"عين مليلة|عين البيضاء|ام البواقي"), (47, r"غرداية|gharda[iï]a"),
)

# A line that starts like this talks about the sale, not about the product.
_FLUFF_START = re.compile(
    r"(?:و)?(?:التوصيل|توصيل|مع امكانية|امكانية|البيع|بيع|نبيع|السعر|سعر|بسعر|بالسعر|"
    r"الثمن|واتساب|الواتساب|واتس|الواتس|للطلب|الطلب|طلبياتكم|للتواصل|تواصل|اتصل|للاتصال|"
    r"للاستفسار|اقل كمية|الاقل|احسن|متوفر|متوفرة|الاكثر طلبا|الجديد|جديد|صباح|مساء|"
    r"تصبحون|السلام|رمضان|عيد|صحا|صولد|ايا |كاليتي|نوعية|العنوان|محل|المحل|ديبو|"
    r"تابعونا|اشترك|قناة|رابط|لا تنسو|"
    r"prix|price|livraison|whatsapp|watsap|contact|tel|disponible|dispo|nouveau|"
    r"nouvel|arrivage|vente|bonjour|bonsoir|promo|solde|commande|adresse|http)",
    re.IGNORECASE,
)
_PLACEHOLDER = re.compile(r"\[(?:PHONE|EMAIL|LINK|HANDLE|NAME)\]")
_MODEL_CODE = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]{1,2}-?[0-9]{2,}(?![A-Za-z0-9])")


def _shown(line: str) -> str:
    """The line without pictures, placeholders and decoration."""
    line = _PLACEHOLDER.sub(" ", line)
    kept = []
    for char in line:
        category = unicodedata.category(char)
        if category in ("So", "Sk", "Cs", "Co", "Cn", "Cf", "Me"):
            kept.append(" ")
        elif char not in "️⃣\x00":
            kept.append(char)
    return " ".join("".join(kept).split()).strip(" .,:;!?*•-_=|/\\()[]{}<>\"'~#+")


def _prices(plain: str) -> list[tuple[int, int, Decimal]]:
    """(start, end, dinars) of each price written on one line."""
    found: list[tuple[int, int, Decimal]] = []
    delivery = _DELIVERY.search(plain)
    for pattern, factor, smallest in _PRICES:
        for match in pattern.finditer(plain):
            start, end = match.span()
            if any(start < e and s < end for s, e, _ in found):
                continue
            # A delivery fee is not the price of the product.
            if delivery and delivery.start() < start and not _HAS_MARKER.search(plain):
                continue
            number = answers._value(match["n"])
            value = number * factor
            if number >= smallest and MIN_PRICE <= value < answers.MAX_PRICE:
                found.append((start, end, value))
    return sorted(found)


def _min_quantity(plain: str) -> tuple[int | None, str | None]:
    """The minimum quantity, and the unit written right after its number."""
    for pattern in _MIN_QTY:
        if match := pattern.search(plain):
            value = answers._value(match["n"])
            if value == int(value) and 0 < value <= answers.MAX_QUANTITY:
                after = plain[match.end("n") :]
                unit = next(
                    (
                        name
                        for name, words in answers.UNIT_WORDS
                        if re.match(rf"[ ]?(?:ال)?(?:{words})", after, re.IGNORECASE)
                    ),
                    None,
                )
                return int(value), unit
    return None, None


def _unit(plain: str) -> str | None:
    """The unit named on the line of the price, the minimum quantity apart."""
    for pattern in _MIN_QTY:
        plain = pattern.sub(" ", plain)
    # "100 حبة" counts pieces, it does not say what the price buys.
    plain = re.sub(r"[0-9]+[ ]?(?:حبة|حبات|قطعة|قطع|pcs|pi[eè]ces?)", " ", plain)
    for unit, pattern in answers.UNIT_WORDS:
        if re.search(pattern, plain, re.IGNORECASE):
            return unit
    return None


def _wilaya(lines: list[str]) -> int | None:
    codes = {
        code
        for line in lines
        if not _DELIVERY.search(line)
        for code, pattern in _WILAYAS
        if re.search(pattern, line, re.IGNORECASE)
    }
    return codes.pop() if len(codes) == 1 else None


def _is_fluff(plain: str) -> bool:
    # "صووووولد" is read as "صولد".
    squeezed = re.sub(r"(.)\1{2,}", r"\1", plain.lower())
    return bool(_FLUFF_START.match(squeezed))


def _title_of(line: str) -> str | None:
    """The product words of a line, None when it holds none."""
    shown = _shown(line)
    plain = plain_form(shown)
    if _is_fluff(plain):
        return None
    # Cut the price and what follows it: what names the product comes first.
    prices = _prices(plain)
    if prices:
        # plain_form keeps the length of ordinary text; cut at the same word.
        words_before = len(plain[: prices[0][0]].split())
        shown = " ".join(shown.split()[:words_before])
        shown = re.sub(
            r"(?:(?:ال|ب|بال)?(?:سعر|ثمن)(?:ها|ه)?|prix|price)[ ]*[:=\-]?$",
            "",
            shown.strip(),
            flags=re.IGNORECASE,
        )
    shown = shown.strip(" .,:;!?*•-_=|/\\()[]{}<>\"'~#+")
    # Three letters, or a model code such as "B350".
    if sum(char.isalpha() for char in shown) < 3 and not _MODEL_CODE.search(shown):
        return None
    return shown[: answers.MAX_TITLE].strip()


def read_post(text: str, *, has_photos: bool) -> answers.Extraction:
    """Offers of one post. ``text``: contacts masked.

    A post with no photo and no price offers nothing that can be shown.
    """
    lines = [line for line in text.split("\n") if line.strip()]
    plains = [plain_form(_shown(line)) for line in lines]
    prices = [_prices(plain) for plain in plains]
    minimum = _min_quantity("\n".join(plains))
    wilaya = _wilaya(plains)

    # A price list: several lines, each naming a product and its price.
    listed = [
        (lines[n], plains[n], prices[n][0][2])
        for n in range(len(lines))
        if len(prices[n]) == 1 and _title_of(lines[n])
    ]
    if len(listed) > 1:
        items = []
        for line, plain, price in listed[: answers.MAX_ITEMS]:
            own = _min_quantity(plain)
            quantity, counted = own if own[0] is not None else minimum
            items.append(
                answers.Item(
                    title=_title_of(line),
                    price_dzd=price,
                    price_unit=_unit(plain),
                    min_qty=quantity,
                    min_qty_unit=counted,
                    wilaya_code=wilaya,
                )
            )
        return answers.Extraction(tuple(items))

    amounts = {value for line in prices for _, _, value in line}
    # Two different prices and no list: which one applies is not known.
    price = amounts.pop() if len(amounts) == 1 else None
    if price is None and not has_photos:
        return answers.Extraction(())
    title = next(filter(None, map(_title_of, lines)), None)
    unit = None
    if price is not None:
        unit = next((_unit(plains[n]) for n, found in enumerate(prices) if found), None)
    return answers.Extraction(
        (
            answers.Item(
                title=title,
                price_dzd=price,
                price_unit=unit,
                min_qty=minimum[0],
                min_qty_unit=minimum[1],
                wilaya_code=wilaya,
            ),
        )
    )
