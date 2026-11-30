"""One spelling for stored titles and typed words (docs/search.md, steps 1 and 2).

``normalize`` removes writing differences. ``phonetic_key`` turns an Arabic or a
Latin Darija word into one consonant skeleton: شنطة, chanta and shanta all give
"shnt". Both are applied the same way to offers and to queries.
"""

import re
import unicodedata

_ARABIC_FORMS = str.maketrans(
    {"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ة": "ه", "ى": "ي", "ؤ": "و", "ئ": "ي",
     "ـ": None, "œ": "oe", "Œ": "oe"}
)
_DINAR_ARABIC = re.compile(r"د\s*[.\-/]\s*ج")
_NOT_WORD = re.compile(r"[\W_]+")
_ATTACHED_CURRENCY = re.compile(r"(?<![^\W\d_])([0-9]+)(?:دج|da|dzd)(?![^\W\d_])")
_CURRENCY = frozenset({"دج", "da", "dzd", "dinar", "dinars", "دينار"})
_ARTICLE = "ال"


def normalize(text: str) -> str:
    """Lower case, no accents or vowel marks, one form per letter, ASCII digits."""
    text = unicodedata.normalize("NFKC", text).translate(_ARABIC_FORMS)
    text = _DINAR_ARABIC.sub(" ", text)
    chars = []
    for char in unicodedata.normalize("NFKD", text):
        if unicodedata.category(char) in ("Mn", "Me", "Cf"):
            continue
        digit = unicodedata.decimal(char, None)
        chars.append(char if digit is None else str(digit))
    text = unicodedata.normalize("NFC", "".join(chars)).lower()
    text = _ATTACHED_CURRENCY.sub(r"\1", _NOT_WORD.sub(" ", text))
    words = []
    for word in text.split():
        if word in _CURRENCY:
            continue
        # The article, when enough of a word is left without it.
        if word.startswith(_ARTICLE) and len(word) >= 5:
            word = word[len(_ARTICLE):]
        words.append(word)
    return " ".join(words)


# --- Phonetic key ---------------------------------------------------------------

_FROM_ARABIC = {
    "ب": "b", "پ": "b", "ت": "t", "ط": "t", "ث": "t", "ج": "j", "ح": "h", "ه": "h",
    "خ": "kh", "د": "d", "ض": "d", "ذ": "d", "ظ": "d", "ر": "r", "ز": "z", "س": "s",
    "ص": "s", "ش": "sh", "غ": "gh", "ف": "f", "ڥ": "f", "ڤ": "f", "ق": "q",
    "ك": "k", "ل": "l", "م": "m", "ن": "n", "ڨ": "g", "گ": "g", "چ": "sh",
}
_HAS_ARABIC = re.compile(r"[؀-ۿ]")
# A digit used as a letter: alone, inside a word with at least two letters.
_DARIJA_DIGITS = {"9": "q", "3": "", "7": "h", "5": "kh", "2": ""}
_LONE_DIGIT = re.compile(r"(?<![0-9])[23579](?![0-9])")
_DIGRAPHS = (
    ("dj", "j"), ("tch", "sh"), ("ch", "\x01"), ("sh", "\x01"), ("kh", "\x02"),
    ("gh", "\x03"), ("th", "t"), ("ph", "f"), ("ck", "k"), ("qu", "k"),
)
_SOFT_C = re.compile(r"c(?=[eiy])")
_SOFT_G = re.compile(r"g(?=[eiy])")
_LATIN = str.maketrans(
    {"c": "k", "p": "b", "v": "f", "x": "ks", "a": None, "e": None, "i": None,
     "o": None, "u": None, "y": None, "w": None}
)
_DOUBLED = re.compile(r"(.)\1+")


def _word_key(word: str) -> str:
    if _HAS_ARABIC.search(word):
        # A final ه is most often a ta marbuta: it is not pronounced.
        if len(word) > 2 and word.endswith("ه"):
            word = word[:-1]
        key = "".join(
            _FROM_ARABIC.get(char, char if char.isascii() and char.isalnum() else "")
            for char in word
        )
    else:
        if sum(char.isalpha() for char in word) >= 2:
            word = _LONE_DIGIT.sub(lambda m: _DARIJA_DIGITS[m[0]], word)
        # French plural.
        if len(word) > 3 and word.endswith("s"):
            word = word[:-1]
        # Sounds of two letters are set aside before single letters are mapped.
        for written, sound in _DIGRAPHS:
            word = word.replace(written, sound)
        word = _SOFT_G.sub("j", _SOFT_C.sub("s", word))
        key = word.translate(_LATIN)
        key = key.replace("\x01", "sh").replace("\x02", "kh").replace("\x03", "gh")
    # Numbers are kept as they are: "100" is not "10".
    return key if key.isdigit() else _DOUBLED.sub(
        lambda m: m[0] if m[1].isdigit() else m[1], key
    )


def phonetic_key(text: str) -> str:
    """Consonant skeletons of the words of ``text``, separated by spaces."""
    return " ".join(filter(None, (_word_key(w) for w in normalize(text).split())))
