"""Hide contacts and person names in a post before any text reaches an LLM.

Rule (docs/decisions/0004, S2): call :func:`mask_for_llm` and send only
``Masked.text``. Contacts are read here, locally, with regular expressions and
returned apart in ``Masked.contacts``; they never go to the model.

What is covered, and what is not:

* Phone numbers (Algerian and international), emails, links and @handles are
  matched by their shape. Numbers written in words, with letters in place of
  digits ("O" for 0), split over two lines or drawn inside a photo are missed.
* Person names have NO fixed shape. Only names next to a marker (Mr, chez,
  السيد, أبو ...), on a short line with a phone number, or on a signature line
  are hidden. A name written alone in a sentence, or a shop named after its
  owner, goes through. Name masking is best effort and is NOT guaranteed.

Prices and quantities must stay readable: they are what the model extracts.
Product barcodes stay readable too and are never listed as a contact.
"""

import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass

PHONE = "[PHONE]"
EMAIL = "[EMAIL]"
LINK = "[LINK]"
HANDLE = "[HANDLE]"
NAME = "[NAME]"


@dataclass(frozen=True)
class Contacts:
    """Read locally, kept apart from the text sent to the model."""

    # "+213XXXXXXXXX" for Algerian numbers, "+<digits>" for other countries.
    phones: tuple[str, ...] = ()
    emails: tuple[str, ...] = ()
    links: tuple[str, ...] = ()
    handles: tuple[str, ...] = ()


@dataclass(frozen=True)
class Masked:
    # The only part that may be sent to a model.
    text: str
    contacts: Contacts
    # Number of name spans hidden.
    names: int = 0


# --- A normalised copy used only for matching --------------------------------

_DASHES = frozenset("‐‑‒–—―−")
_ALEF = frozenset("آأإٱ")
_TATWEEL = "ـ"
# Combining marks and invisible characters: vowel marks, keycap emoji parts,
# zero width and direction marks. People put them inside numbers and words.
_IGNORED = frozenset({"Mn", "Me", "Cf"})


def _shadow(text: str) -> tuple[str, list[int]]:
    """Return ``text`` in one plain form, with the origin of each character.

    All decimal digits become ASCII digits, styled letters become plain ones,
    every space and dash becomes " " or "-", and alef forms are unified.
    """
    chars: list[str] = []
    origin: list[int] = []
    for position, char in enumerate(text):
        if char == _TATWEEL or unicodedata.category(char) in _IGNORED:
            continue
        for part in unicodedata.normalize("NFKC", char):
            category = unicodedata.category(part)
            if category in _IGNORED or part == _TATWEEL:
                continue
            digit = unicodedata.decimal(part, None)
            if digit is None and category == "No":
                digit = unicodedata.digit(part, None)
            if digit is not None:
                part = str(digit)
            elif part in _DASHES:
                part = "-"
            elif part != "\n" and part.isspace():
                part = " "
            elif part in _ALEF:
                part = "ا"
            chars.append(part)
            origin.append(position)
    return "".join(chars), origin


def plain_form(text: str) -> str:
    """``text`` with ASCII digits and one kind of space, dash and alef."""
    return _shadow(text)[0]


def _replace(
    text: str,
    find: Callable[[str], list[tuple[int, int]]],
    placeholder: str,
) -> tuple[str, list[str]]:
    """Replace the spans that ``find`` returns on the normalised copy.

    Return the new text and the normalised value of each replaced span.
    """
    shadow, origin = _shadow(text)
    spans: list[tuple[int, int]] = []
    for start, end in sorted(find(shadow)):
        if spans and start < spans[-1][1]:
            spans[-1] = (spans[-1][0], max(spans[-1][1], end))
        elif start < end:
            spans.append((start, end))

    pieces: list[str] = []
    values: list[str] = []
    done = 0
    for start, end in spans:
        first = origin[start]
        last = origin[end - 1] + 1
        # Take the marks that belong to the last character.
        while last < len(text) and unicodedata.category(text[last]) in _IGNORED:
            last += 1
        if first < done:
            continue
        pieces.append(text[done:first])
        pieces.append(placeholder)
        values.append(shadow[start:end])
        done = last
    pieces.append(text[done:])
    return "".join(pieces), values


def _spans(pattern: re.Pattern, group: int = 0):
    def find(shadow: str) -> list[tuple[int, int]]:
        return [match.span(group) for match in pattern.finditer(shadow)]

    return find


# --- Emails, links, handles ---------------------------------------------------

_EMAIL = re.compile(
    r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+"
)
_DOMAINS = (
    r"wa\.me|wa\.link|t\.me|telegram\.me|telegram\.dog|api\.whatsapp\.com|"
    r"chat\.whatsapp\.com|whatsapp\.com|instagram\.com|facebook\.com|fb\.com|"
    r"fb\.me|m\.me|tiktok\.com|vm\.tiktok\.com|linktr\.ee|youtube\.com|youtu\.be|"
    r"snapchat\.com|maps\.app\.goo\.gl|goo\.gl|bit\.ly"
)
_LINK = re.compile(
    rf"(?<![A-Za-z0-9.@])(?:(?:https?|tg|viber|whatsapp)://|www\.|(?:{_DOMAINS})/)"
    r"[^\s<>\"'؀-ۿ]*[^\s<>\"'؀-ۿ.,;:!?)\]]",
    re.IGNORECASE,
)
_HANDLE = re.compile(r"(?<![A-Za-z0-9_])@[A-Za-z_](?:[A-Za-z0-9_.]{1,62}[A-Za-z0-9_])")
# "insta: name": a social account written without "@".
_SOCIAL = re.compile(
    r"(?:(?<![A-Za-z])(?:insta(?:gram)?|ig|snap(?:chat)?|tik ?tok|facebook|fb|"
    r"telegram|pseudo)|انستا?(?:غرام|قرام|جرام|گرام)?|فا?يسبوك|سناب(?: شات)?|"
    r"تيك ?توك|تي?ليغرام|تلي?[غج]رام)"
    r"[ ]*[:=][ ]*(?P<value>[^\s\[\]:=][^\n\[\]]{1,39})",
    re.IGNORECASE,
)

# --- Phone numbers ------------------------------------------------------------

# Up to three separators between two digits. A new line ends the number.
_S = r"[ .\-_/()|*]{0,3}"
_START = r"(?<![0-9])"
_END = r"(?![0-9])"

# Shapes that are phone numbers whatever stands around them.
_SURE_PHONES = (
    # +213 5.. / 00213 (0) 5..
    re.compile(
        rf"{_START}(?:\+|00){_S}2{_S}1{_S}3{_S}(?:0{_S})?[1-9](?:{_S}[0-9]){{7,8}}{_END}"
    ),
    # 213 5.. without "+"
    re.compile(rf"(?<![0-9+])213{_S}[567](?:{_S}[0-9]){{8}}{_END}"),
)
# National numbers: mobile (10 digits) and fixed line (9 digits).
_NATIONAL = (
    re.compile(rf"{_START}0{_S}[567](?:{_S}[0-9]){{8}}{_END}"),
    re.compile(rf"{_START}0{_S}[2349](?:{_S}[0-9]){{7}}{_END}"),
    # Mistyped or unusual: starts with 0 and has 9 to 14 digits.
    re.compile(rf"{_START}0(?:{_S}[0-9]){{8,13}}{_END}"),
)
# Other countries, and long unbroken numbers (account numbers, odd phones).
_OTHER_PHONES = (
    re.compile(rf"\+{_S}[1-9](?:[ .\-()]{{0,2}}[0-9]){{7,14}}{_END}"),
    re.compile(rf"{_START}[0-9]{{8,}}{_END}"),
)

_MONEY_AFTER = re.compile(
    r"[ ]{0,2}(?:دج|د\.ج|دينار|الف|مليون|سنتيم|DA(?![A-Za-z])|DZD|dinars?|centimes?)",
    re.IGNORECASE,
)
_MONEY_BEFORE = re.compile(
    r"(?:السعر|سعر|الثمن|ثمن|بسعر|prix|price)[ ]*[:=\-]?[ ]*$", re.IGNORECASE
)
_DATE = re.compile(
    r"(?:(?:0?[1-9]|[12][0-9]|3[01])([/.\- ])(?:0?[1-9]|1[0-2])\1(?:19|20)[0-9]{2}|"
    r"(?:19|20)[0-9]{2}([/.\-])(?:0?[1-9]|1[0-2])\2(?:0?[1-9]|[12][0-9]|3[01]))"
)


# Product barcodes are long numbers too: they must not become a "contact".
_BARCODE_MARKER = re.compile(
    r"(?:bar[ \-]?code|code[ \-]?(?:[aà][ \-])?barres?|"
    r"(?<![A-Za-z])(?:ean|upc|gtin)(?:[ \-]?(?:8|12|13|14))?|"
    r"(?:ال)?بار[ ]?كود|(?:ال)?كود[ ]?(?:ال)?بار|الرمز الشريطي)"
    r"[ ]*[:=#\-]?[ ]*$",
    re.IGNORECASE,
)
# GS1 prefixes of goods commonly sold here: Europe, Maghreb, Egypt, Turkey, Asia.
_GS1_PREFIXES = (
    "3", "4", "5", "611", "613", "619", "622", "69", "80", "84", "868", "869",
    "885", "89",
)


def _checksum_ok(digits: str) -> bool:
    """GS1 check digit: weights 3, 1, 3 ... from the digit before the last."""
    total = sum(int(d) * (1 if i % 2 else 3) for i, d in enumerate(digits[-2::-1]))
    return (total + int(digits[-1])) % 10 == 0


def _is_barcode(shadow: str, start: int, end: int) -> bool:
    """An unbroken barcode: announced as one, or a valid EAN-13 of a known prefix.

    Never a 10 digit number, nor one written like an Algerian international one.
    """
    value = shadow[start:end]
    if not re.fullmatch(r"[0-9]{8}|[0-9]{12,14}", value):
        return False
    if value.startswith(("00", "213")):
        return False
    if _BARCODE_MARKER.search(shadow[max(0, start - 30) : start]):
        return True
    return (
        len(value) == 13 and value.startswith(_GS1_PREFIXES) and _checksum_ok(value)
    )


def _is_size_list(value: str) -> bool:
    """"06 08 10 12 14": a list of sizes or ages, not a number."""
    groups = re.findall(r"[0-9]+", value)
    if len(groups) < 4 or any(len(group) > 2 for group in groups):
        return False
    steps = {int(b) - int(a) for a, b in zip(groups, groups[1:])}
    return len(steps) == 1 and steps != {0}


def _find_phones(shadow: str) -> list[tuple[int, int]]:
    found = [m.span() for pattern in _SURE_PHONES for m in pattern.finditer(shadow)]

    for pattern in _NATIONAL:
        position = 0
        while match := pattern.search(shadow, position):
            value = match[0]
            before = shadow[max(0, match.start() - 2) : match.start()]
            # "1 050 1 200": "050" is the end of a price, not a prefix.
            thousands = bool(
                re.match(r"0[0-9]{2}[ .]", value) and re.search(r"[0-9][ .]$", before)
            )
            if (
                thousands
                or _DATE.match(value)
                or _is_size_list(value)
                or _is_barcode(shadow, *match.span())
            ):
                position = match.start() + 1
                continue
            found.append(match.span())
            position = match.end()

    for pattern in _OTHER_PHONES:
        for match in pattern.finditer(shadow):
            if _MONEY_AFTER.match(shadow, match.end()) or _is_barcode(
                shadow, *match.span()
            ):
                continue
            if _MONEY_BEFORE.search(shadow[max(0, match.start() - 15) : match.start()]):
                if not match[0].startswith("+"):
                    continue
            found.append(match.span())
    return found


# A second, simpler look, independent from the patterns above.
_MOBILE_LEFT = re.compile(
    r"(?<![0-9])(?:(?:\+|00)?213[ .\-]?|0)[567](?:[ .\-]?[0-9]){8}(?![0-9])"
)


def has_readable_mobile(text: str) -> bool:
    """True when an Algerian mobile number can still be read in ``text``."""
    return any(
        not _is_size_list(match[0])
        for match in _MOBILE_LEFT.finditer(plain_form(text))
    )


def normalize_phone(value: str) -> str:
    """Return "+<country><number>" from a matched number."""
    international = value.lstrip(" (").startswith("+")
    digits = re.sub(r"[^0-9]", "", value)
    if digits.startswith("00"):
        digits, international = digits[2:], True
    if digits.startswith("213") and len(digits) >= 11:
        rest = digits[3:].removeprefix("0")
        return "+213" + rest
    if international:
        return "+" + digits
    if digits.startswith("0") and len(digits) in (9, 10):
        return "+213" + digits[1:]
    if len(digits) == 9 and digits[0] in "567":
        return "+213" + digits
    # Unusual: kept as written.
    return digits


def _phones_in_link(link: str) -> list[str]:
    match = re.search(
        r"(?:wa\.me/|[?&]phone=|viber://chat\?number=)(?:\+|%2B)?([0-9]{8,15})",
        link,
        re.IGNORECASE,
    )
    if not match:
        return []
    digits = match[1]
    return [normalize_phone(digits if digits.startswith("0") else "+" + digits)]


# --- Person names (best effort) ----------------------------------------------

_AR = r"ء-غف-يٱ-ۓ"
_LATIN = r"A-Za-zÀ-ÖØ-öø-ſ"
_WORD = rf"(?:[{_AR}]+|[{_LATIN}](?:[{_LATIN}'’\-]*[{_LATIN}])?\.?)"
_WORD_RE = re.compile(_WORD)


def _words(text: str) -> frozenset[str]:
    return frozenset(_shadow(word)[0].lower() for word in text.split())


# Words that are never taken for a name. Alef forms are unified by _shadow().
_NOT_NAMES = _words(
    # Arabic and Darija
    "الكريم الكريمة المحترم المحترمة الكرام العزيز على في من الى إلى أو و يا لا ما مع "
    "رقم الرقم أرقام الهاتف هاتف هاتفي النقال الواتساب واتساب الواتس واتس أب اب فايبر "
    "الفايبر تلغرام تيليغرام عبر بنا معنا لنا لكم معكم عندنا عندكم للطلب للطلبات الطلب "
    "للطلبية طلبية للتواصل التواصل تواصل تواصلوا تواصلو للاتصال الاتصال اتصل اتصلوا "
    "اتصلو للاستفسار الاستفسار الجملة بالجملة جملة للجملة التجزئة بالتجزئة ولاية "
    "العنوان عنوان عنواننا السعر سعر الثمن دج دينار الف ألف مليون سنتيم كل هذا هاذا "
    "هذه المنتج السلعة سلعة ربي الله صاحب المحل محل محلنا الخاص خاص زبون الزبون "
    "الزبائن زبائن التاجر التجار توصيل التوصيل متوفر متوفرة جديد الجديد البيع للبيع "
    "حصري مجانا ديبو محلات مغلق مفتوح من أيام الايام يوم السبت الأحد الاثنين الثلاثاء "
    "الأربعاء الخميس الجمعة خدمة العملاء المبيعات الشراء الكمية القطعة قطعة حبة علبة "
    "كرتون فقط مباشرة الان "
    # Places and markets
    "الجزائر العاصمة وهران قسنطينة سطيف العلمة تبسة الحميز بلفور دبي باتنة عنابة "
    "بجاية البليدة تلمسان سكيكدة المسيلة مسيلة ورقلة غرداية بسكرة الوادي جيجل ميلة "
    "الشلف المدية بومرداس تيبازة البويرة تيارت مستغانم معسكر سعيدة قالمة برج "
    "بوعريريج خنشلة أم البواقي سوق شارع حي طريق ساحة باب الزوار "
    # French, English, transliterated
    "whatsapp whatsap watsap viber telegram insta instagram facebook tiktok snapchat "
    "tel tél telephone téléphone phone number num numero numéro mobile fix fax mail "
    "email contact contacts contactez nous vous notre votre nos vos pour par sur the "
    "us me our commande commandes commander info infos information informations gros "
    "demi detail détail prix price dz algerie algérie algeria la le les un une de du "
    "des au aux et ou en ici now livraison disponible dispo uniquement seulement "
    "service client clients magasin boutique shop store grossiste vente achat "
    "wilaya wilayas alger oran constantine setif sétif eulma el tebessa tébessa "
    "hamiz belfort batna annaba bejaia béjaïa blida tlemcen adresse address da dzd "
    "sms appel appels appelez call direct uniquement mobilis djezzy ooredoo gerant "
    "gérant responsable monsieur madame mr mme mlle nom commercial depot dépôt "
    "showroom stock nouveau nouvelle arrivage promo"
)

_PREFIX = r"(?<![" + _AR + _LATIN + r"\[])"
# The marker stays, the name after it is hidden.
_TITLES = re.compile(
    _PREFIX
    + r"(?:[ول]?(?:السيدة|السيد|للسيدة|للسيد|الاخت|الاخ|للاخت|للاخ|اخوكم|اختكم|"
    r"الحاجة|الحاج|للحاج|الشيخ|للشيخ|الاستاذ|عمي|المسير|المدير|صاحب المحل|"
    r"الاسم|تواصلوا مع|تواصلو مع|تواصل مع|التواصل مع|بائعكم)(?![" + _AR + r"])|"
    r"(?:mrs|mr|mme|mlle|monsieur|madame|hadj|haj|cheikh|g[ée]rant|responsable|"
    r"nom|demandez)(?![A-Za-zÀ-ɏ])\.?|M\.(?=[ ]*[A-Z]))"
    r"[ ]*[:\-]?[ ]*",
    re.IGNORECASE,
)
# The marker is part of the name ("abou X"): both are hidden.
_KUNYA = re.compile(
    _PREFIX + r"(?:[ول]?(?:ابو|لابو)|abou|abu)[ ]+(?=" + _WORD + r")",
    re.IGNORECASE,
)
# Weak markers: only a capitalised or Arabic word after them is a name.
_WEAK = re.compile(
    _PREFIX + r"(?:contactez|contact|chez|appelez|call)(?![A-Za-z])[ ]*[:\-]?[ ]*\n?[ ]*",
    re.IGNORECASE,
)


def _name_after(shadow: str, start: int, *, capital: bool) -> tuple[int, int] | None:
    """Span of the one to three name words that start at ``start``."""
    end = None
    position = start
    for _ in range(3):
        match = _WORD_RE.match(shadow, position)
        if not match:
            break
        word = match[0].rstrip(".")
        if word.lower() in _NOT_NAMES:
            break
        latin = not re.match(rf"[{_AR}]", word)
        if latin and (capital or end is not None) and not word[0].isupper():
            break
        end = match.end()
        space = re.compile(r"[ ]+").match(shadow, end)
        if not space:
            break
        position = space.end()
    return None if end is None else (start, end)


def _find_marked_names(shadow: str) -> list[tuple[int, int]]:
    spans = []
    for pattern, capital, keep_marker in (
        (_TITLES, False, True),
        (_KUNYA, False, False),
        (_WEAK, True, True),
    ):
        for match in pattern.finditer(shadow):
            span = _name_after(shadow, match.end(), capital=capital)
            if span:
                spans.append(span if keep_marker else (match.start(), span[1]))
    return spans


def _lines(shadow: str):
    position = 0
    for line in shadow.split("\n"):
        yield position, line
        position += len(line) + 1


_PLACEHOLDER = re.compile(r"\[(?:PHONE|EMAIL|LINK|HANDLE|NAME)\]")


def _find_names_by_line(shadow: str) -> list[tuple[int, int]]:
    """Names on a short line that carries a phone number, or on a signature."""
    spans = []
    lines = [(offset, line) for offset, line in _lines(shadow) if line.strip()]
    for offset, line in lines:
        if PHONE not in line:
            continue
        # Blank the placeholders so that their letters are not read as words.
        plain = _PLACEHOLDER.sub(lambda m: " " * len(m[0]), line)
        if _MONEY_AFTER.search(plain):
            continue
        words = list(_WORD_RE.finditer(plain))
        unknown = [
            word for word in words
            if word[0].rstrip(".").lower() not in _NOT_NAMES and len(word[0]) > 1
        ]
        # More words than this is a sentence, not "name: number".
        if len(unknown) > 3 or len(words) > 6:
            continue
        spans.extend((offset + w.start(), offset + w.end()) for w in unknown)

    if lines:
        offset, line = lines[-1]
        match = re.fullmatch(
            rf"[ ]*(?:✍|~|-{{1,3}})[ ]*(?P<name>{_WORD}(?:[ ]+{_WORD}){{0,2}})[ ]*",
            line,
        )
        if match:
            words = match["name"].split()
            if all(
                w.rstrip(".").lower() not in _NOT_NAMES
                and (re.match(rf"[{_AR}]", w) or w[0].isupper())
                for w in words
            ):
                spans.append((offset + match.start("name"), offset + match.end("name")))
    return spans


# --- Public function ----------------------------------------------------------


def _unique(values) -> tuple[str, ...]:
    return tuple(dict.fromkeys(values))


def mask_for_llm(text: str | None) -> Masked:
    """Hide contacts and names in ``text``. Send only ``Masked.text`` to a model."""
    if not text:
        return Masked("", Contacts())

    # Links first: a link can hold an "@" or a number.
    text, links = _replace(text, _spans(_LINK), LINK)
    text, emails = _replace(text, _spans(_EMAIL), EMAIL)
    text, numbers = _replace(text, _find_phones, PHONE)
    text, handles = _replace(text, _spans(_HANDLE), HANDLE)
    text, social = _replace(text, _spans(_SOCIAL, "value"), HANDLE)
    text, marked = _replace(text, _find_marked_names, NAME)
    text, by_line = _replace(text, _find_names_by_line, NAME)

    phones = [normalize_phone(value) for value in numbers]
    for link in links:
        phones.extend(_phones_in_link(link))
    contacts = Contacts(
        phones=_unique(phones),
        emails=_unique(emails),
        links=_unique(links),
        handles=_unique([*handles, *(value.strip() for value in social)]),
    )
    return Masked(text, contacts, len(marked) + len(by_line))
