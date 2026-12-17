"""ArPhonex — Lightweight, deterministic Arabic phonetic encoding algorithm.

Converts Arabic names and words into compact uppercase ASCII phonetic keys
suitable for database indexing and fuzzy-search candidate generation.
Strict O(n) time complexity with zero external dependencies.
"""

from __future__ import annotations

import re

__all__ = ["encode"]
__version__ = "0.2.0"

# Stage 1: Diacritics (U+064B..U+065F, U+0670) & Tatweel (U+0640) removal
# combined with orthographic and Persian/Urdu variant normalization.
_REMOVE_CHARS: dict[int, None] = {
    cp: None for cp in (*range(0x064B, 0x0660), 0x0670, 0x0640)
}

_ORTHO_MAP: dict[int, str] = str.maketrans(
    {
        "أ": "ا",
        "إ": "ا",
        "آ": "ا",
        "ٱ": "ا",
        "ة": "ه",
        "ہ": "ه",  # Urdu Heh Goal (U+06C1)
        "ھ": "ه",  # Heh Doachashmee (U+06BE)
        "ى": "ي",
        "ی": "ي",  # Farsi Yeh (U+06CC)
        "ؤ": "ء",
        "ئ": "ء",
        "ک": "ك",  # Keheh (U+06A9)
    }
)

_NORM_TABLE: dict[int, int | str | None] = {**_REMOVE_CHARS, **_ORTHO_MAP}

# After _NORM_TABLE, only these normalized Arabic letters are valid.
# Everything else (punctuation, digits including Arabic-Indic ٠-٩, Latin) becomes a space.
_NON_ARABIC_RE = re.compile(r"[^ءابتثجحخدذرزسشصضطظعغفقكلمنهوي\s]+")

# Stage 2: Compound prefixes (post-normalization) mapped to their canonical prefix form.
_COMPOUND_PREFIXES: dict[str, str] = {
    "عبد": "عبد",
    "ابو": "ابو",
    "ابي": "ابو",
    "ام": "ام",
    "ذو": "ذو",
    "ذي": "ذو",
}

# Words starting with "ال" that must not have "ال" stripped.
_AL_EXCEPTIONS: frozenset[str] = frozenset({"الله"})

# Stage 3: Phonetic mapping table.
_PHONETIC_MAP: dict[str, str] = {
    "ا": "A",
    "ع": "A",
    "ء": "A",
    "ب": "B",
    "ت": "T",
    "ط": "T",
    "س": "S",
    "ص": "S",
    "ث": "S",
    "ج": "J",
    "ش": "X",
    "ح": "H",
    "ه": "H",
    "خ": "G",
    "غ": "G",
    "د": "D",
    "ض": "D",
    "ز": "Z",
    "ذ": "Z",
    "ظ": "Z",
    "ر": "R",
    "ف": "F",
    "ك": "K",
    "ق": "K",
    "ل": "L",
    "م": "M",
    "ن": "N",
    "و": "W",
    "ي": "Y",
}

# Stage 4: Characters dropped when at index >= 1.
_INTERNAL_SKIP: frozenset[str] = frozenset("اويء")


def _merge_compounds(words: list[str]) -> list[str]:
    """Merge recognized compound prefixes with the following word."""
    merged: list[str] = []
    i = 0
    n = len(words)
    while i < n:
        word = words[i]
        canonical = _COMPOUND_PREFIXES.get(word)
        if canonical is not None and i + 1 < n:
            merged.append(canonical + words[i + 1])
            i += 2
        else:
            merged.append(word)
            i += 1
    return merged


def _strip_definite_article(word: str) -> str:
    """Strip leading 'ال' if word length > 3 and not in exceptions."""
    if len(word) > 3 and word.startswith("ال") and word not in _AL_EXCEPTIONS:
        return word[2:]
    return word


def _encode_token(token: str, max_length: int) -> str:
    """Encode a single normalized Arabic token into its phonetic ASCII key."""
    if not token or max_length <= 0:
        return ""

    first_code = _PHONETIC_MAP.get(token[0])
    if first_code is None:
        return ""

    if max_length == 1:
        return first_code

    out: list[str] = [first_code]
    prev = first_code

    for ch in token[1:]:
        if ch in _INTERNAL_SKIP:
            continue
        code = _PHONETIC_MAP.get(ch)
        if code is None or code == prev:
            continue
        out.append(code)
        if len(out) == max_length:
            break
        prev = code

    return "".join(out)


def encode(text: str, max_length: int = 8, *, per_word: bool = True) -> str:
    """Encode Arabic text into a deterministic uppercase ASCII phonetic key.

    Args:
        text: Input Arabic (or mixed) string.
        max_length: Maximum length of each encoded key (default: 8).
        per_word: If True (default), encode each word independently and join
            with spaces. If False, concatenate words and emit a single key.

    Returns:
        Uppercase ASCII phonetic key string (empty string if no Arabic letters).
    """
    if not text or max_length <= 0:
        return ""

    # Stage 1: Strip diacritics/tatweel, normalize orthography, strip non-Arabic.
    normalized = text.translate(_NORM_TABLE)
    cleaned = _NON_ARABIC_RE.sub(" ", normalized)
    words = cleaned.split()
    if not words:
        return ""

    # Stage 2: Merge compound prefixes and strip definite article 'ال'.
    words = [_strip_definite_article(w) for w in _merge_compounds(words)]

    # Stage 3 & 4: Phonetic mapping, compression, and truncation.
    if not per_word:
        return _encode_token("".join(words), max_length)

    encoded = [_encode_token(w, max_length) for w in words]
    return " ".join(k for k in encoded if k)
