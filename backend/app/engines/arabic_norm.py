"""Bilingual Arabic and English text normalization preserving source originals."""

import re
import unicodedata

# Arabic Tashkeel diacritics + Tatweel (Kashida)
_ARABIC_DIACRITICS_RE = re.compile(r"[\u0617-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
_PUNCTUATION_RE = re.compile(r"[^\w\s\u0600-\u06FF]")
_WHITESPACE_RE = re.compile(r"\s+")

_CHAR_TRANSLATION = str.maketrans({
    "أ": "ا",
    "إ": "ا",
    "آ": "ا",
    "ٱ": "ا",
    "ة": "ه",
    "ى": "ي",
    "ؤ": "و",
    "ئ": "ي",
    "٠": "0",
    "١": "1",
    "٢": "2",
    "٣": "3",
    "٤": "4",
    "٥": "5",
    "٦": "6",
    "٧": "7",
    "٨": "8",
    "٩": "9",
})

_NOISE_STOPWORDS = frozenset({
    "restaurant", "restaurants", "cafe", "cafes", "coffee", "bh", "bahrain",
    "wll", "co", "llc", "branch", "the",
    "مطعم", "مطاعم", "كافيه", "كوفي", "مقهى", "مقاهي", "البحرين", "فرع", "ذمم",
})

# Common Bahraini transliteration / spelling normalizations
_VARIANT_REPLACEMENTS = {
    "برغر": "برجر",
    "برقر": "برجر",
    "همبرغر": "همبرجر",
    "كوفي": "كافيه",
    "كافي": "كافيه",
    "تشيز": "جيز",
    "شاورمه": "شاورما",
    "جريل": "غريل",
    "مقهي": "مقهى",
}


def normalize_arabic(text: str, strip_stopwords: bool = False) -> str:
    """Normalize Arabic text (Alef, Teh Marbuta, Tashkeel, Tatweel, Eastern digits)."""
    if not text:
        return ""
    cleaned = unicodedata.normalize("NFKC", text.strip())
    cleaned = _ARABIC_DIACRITICS_RE.sub("", cleaned)
    cleaned = cleaned.translate(_CHAR_TRANSLATION)
    cleaned = _PUNCTUATION_RE.sub(" ", cleaned).lower()
    tokens = []
    for tok in _WHITESPACE_RE.split(cleaned.strip()):
        if not tok:
            continue
        tok = _VARIANT_REPLACEMENTS.get(tok, tok)
        if strip_stopwords and tok in _NOISE_STOPWORDS:
            continue
        tokens.append(tok)
    return " ".join(tokens)


def normalize_english(text: str, strip_stopwords: bool = False) -> str:
    """Normalize English business or dish name for deterministic matching."""
    if not text:
        return ""
    cleaned = unicodedata.normalize("NFKC", text.strip()).lower()
    cleaned = cleaned.replace("&", " and ").replace("'s", "s").replace("'", "")
    cleaned = _PUNCTUATION_RE.sub(" ", cleaned)
    tokens = [
        tok for tok in _WHITESPACE_RE.split(cleaned.strip())
        if tok and (not strip_stopwords or tok not in _NOISE_STOPWORDS)
    ]
    return " ".join(tokens)


def normalize_bilingual(text: str, strip_stopwords: bool = False) -> str:
    """Normalize mixed Arabic/English text uniformly."""
    if not text:
        return ""
    # Apply Arabic normalization rules first (safe on ASCII too), then English cleanup
    ar_norm = normalize_arabic(text, strip_stopwords=False)
    ar_norm = ar_norm.replace("&", " and ").replace("'s", "s").replace("'", "")
    tokens = [
        tok for tok in _WHITESPACE_RE.split(ar_norm.strip())
        if tok and (not strip_stopwords or tok not in _NOISE_STOPWORDS)
    ]
    return " ".join(tokens)
