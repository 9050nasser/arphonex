"""ArPhonex — Lightweight, deterministic, O(n) Arabic & Cross-Script phonetic encoding.

Converts Arabic (and optionally Latin-transliterated Arabic) names into compact
uppercase ASCII phonetic keys suitable for database B-Tree indexing and
Two-Stage fuzzy search. Strict O(n) time complexity, zero external dependencies.
"""

from __future__ import annotations

import argparse
import re
import sys
from typing import Iterable

__all__ = ["encode", "match", "similarity", "search", "levenshtein", "__version__"]
__version__ = "0.3.0"

# ---------------------------------------------------------------------------
# Stage 1: Arabic Diacritics & Orthographic Normalization
# ---------------------------------------------------------------------------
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

_NON_ARABIC_RE = re.compile(r"[^ءابتثجحخدذرزسشصضطظعغفقكلمنهوي\s]+")
_NON_CROSS_RE = re.compile(r"[^ءابتثجحخدذرزسشصضطظعغفقكلمنهويa-zA-Z'\-\s]+")
_ARABIC_CHAR_RE = re.compile(r"[ءابتثجحخدذرزسشصضطظعغفقكلمنهوي]")
_LATIN_WORD_RE = re.compile(r"^[a-zA-Z]+$")

# ---------------------------------------------------------------------------
# Stage 2: Compound Prefixes & Definite Article
# ---------------------------------------------------------------------------
_COMPOUND_PREFIXES: dict[str, str] = {
    "عبد": "عبد",
    "ابو": "ابو",
    "ابي": "ابو",
    "ام": "ام",
    "ذو": "ذو",
    "ذي": "ذو",
}

_AL_EXCEPTIONS: frozenset[str] = frozenset({"الله"})

# ---------------------------------------------------------------------------
# Stage 3 & 4: Arabic Phonetic Mapping & Compression
# ---------------------------------------------------------------------------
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

_INTERNAL_SKIP: frozenset[str] = frozenset("اويء")

# ---------------------------------------------------------------------------
# Cross-Script (Latin Transliterated Arabic) Tables
# ---------------------------------------------------------------------------
_LATIN_COMPOUND_PREFIXES: dict[str, str] = {
    "abd": "abd",
    "abdel": "abdl",
    "abdal": "abdl",
    "abdul": "abdl",
    "abu": "abu",
    "abo": "abu",
    "abi": "abu",
    "umm": "um",
    "um": "um",
    "om": "um",
}

_LATIN_ARTICLES: frozenset[str] = frozenset({"al", "el", "ul"})
_LATIN_AL_EXCEPTIONS: frozenset[str] = frozenset({"allah", "alaa", "ali"})
_LATIN_VOWELS: frozenset[str] = frozenset("aeiou")

_LATIN_DIGRAPHS: dict[str, str] = {
    "kh": "G",
    "gh": "G",
    "sh": "X",
    "ch": "X",
    "th": "S",
    "dh": "Z",
    "ph": "F",
}

_LATIN_SINGLE: dict[str, str] = {
    "b": "B",
    "p": "B",
    "t": "T",
    "s": "S",
    "j": "J",
    "g": "J",  # Egyptian/Levantine hard G (e.g. Gamal == Jamal == جمال)
    "h": "H",
    "x": "X",
    "d": "D",
    "z": "Z",
    "r": "R",
    "f": "F",
    "v": "F",
    "k": "K",
    "q": "K",
    "c": "K",
    "l": "L",
    "m": "M",
    "n": "N",
    "w": "W",
    "y": "Y",
}


def _merge_compounds(words: list[str]) -> list[str]:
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
    if len(word) > 3 and word.startswith("ال") and word not in _AL_EXCEPTIONS:
        return word[2:]
    return word


def _encode_arabic_token(token: str, max_length: int) -> str:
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


def _merge_latin_compounds(words: list[str]) -> list[str]:
    merged: list[str] = []
    i = 0
    n = len(words)
    while i < n:
        w = words[i]
        canonical = _LATIN_COMPOUND_PREFIXES.get(w)
        if canonical is not None and i + 1 < n:
            nxt = words[i + 1]
            if canonical == "abd" and nxt in _LATIN_ARTICLES and i + 2 < n:
                merged.append("abdl" + words[i + 2])
                i += 3
                continue
            merged.append(canonical + nxt)
            i += 2
        elif w in _LATIN_ARTICLES and i + 1 < n:
            merged.append(words[i + 1])
            i += 2
        else:
            merged.append(w)
            i += 1
    return merged


def _encode_latin_token(token: str, max_length: int) -> str:
    """Encode a Latin-transliterated Arabic name into the ArPhonex ASCII key space."""
    w = token.lower().replace("-", "").replace("'", "")
    if not w or max_length <= 0:
        return ""

    # Strip leading definite article el/al if length > 4 and not an exception
    if len(w) > 4 and w[:2] in ("al", "el") and w not in _LATIN_AL_EXCEPTIONS:
        w = w[2:]

    # Normalize common compound prefixes inside fused names (abdel/abdul/abdal -> abdl)
    for pref in ("abdel", "abdul", "abdal"):
        if w.startswith(pref) and len(w) > len(pref):
            w = "abdl" + w[len(pref):]
            break

    out: list[str] = []
    prev = ""
    i = 0
    n = len(w)

    while i < n and len(out) < max_length:
        # Check 2-char phonetic digraphs first
        if i + 1 < n:
            dg = w[i : i + 2]
            dg_code = _LATIN_DIGRAPHS.get(dg)
            if dg_code is not None:
                if dg_code != prev:
                    out.append(dg_code)
                    prev = dg_code
                i += 2
                continue

        ch = w[i]
        if i == 0:
            if ch in _LATIN_VOWELS:
                code = "A"
            elif ch == "c" and i + 1 < n and w[i + 1] in "eiy":
                code = "S"
            else:
                code = _LATIN_SINGLE.get(ch, "")
            if code:
                out.append(code)
                prev = code
            i += 1
            continue

        # Internal vowels and internal w/y are dropped (matching Arabic Stage 4)
        if ch in _LATIN_VOWELS or ch in ("w", "y"):
            i += 1
            continue

        if ch == "c" and i + 1 < n and w[i + 1] in "eiy":
            code = "S"
        else:
            code = _LATIN_SINGLE.get(ch, "")

        if code and code != prev:
            out.append(code)
            prev = code
        i += 1

    return "".join(out)


def encode(
    text: str,
    max_length: int = 8,
    *,
    per_word: bool = True,
    cross_script: bool = False,
) -> str:
    """Encode Arabic (or Latin-transliterated Arabic) text into an ASCII phonetic key.

    Args:
        text: Input Arabic (or mixed Latin/Arabic when cross_script=True) string.
        max_length: Maximum length of each encoded key (default: 8).
        per_word: If True (default), encode each word independently joined by space.
        cross_script: If True, also encode Latin-transliterated Arabic names into
            the same ArPhonex phonetic key space (e.g. "Ibrahim" == "إبراهيم").

    Returns:
        Uppercase ASCII phonetic key string.
    """
    if not text or max_length <= 0:
        return ""

    normalized = text.translate(_NORM_TABLE)

    if not cross_script:
        cleaned = _NON_ARABIC_RE.sub(" ", normalized)
        words = cleaned.split()
        if not words:
            return ""
        words = [_strip_definite_article(w) for w in _merge_compounds(words)]
        if not per_word:
            return _encode_arabic_token("".join(words), max_length)
        encoded = [_encode_arabic_token(w, max_length) for w in words]
        return " ".join(k for k in encoded if k)

    # Cross-script mode: preserve both Arabic and Latin tokens
    cleaned = _NON_CROSS_RE.sub(" ", normalized)
    raw_tokens = cleaned.split()
    if not raw_tokens:
        return ""

    # Separate contiguous Arabic vs Latin runs for proper compound prefix merging
    keys: list[str] = []
    i = 0
    n = len(raw_tokens)
    while i < n:
        tok = raw_tokens[i]
        if _ARABIC_CHAR_RE.search(tok):
            ar_run: list[str] = []
            while i < n and _ARABIC_CHAR_RE.search(raw_tokens[i]):
                ar_only = _NON_ARABIC_RE.sub("", raw_tokens[i])
                if ar_only:
                    ar_run.append(ar_only)
                i += 1
            for w in (_strip_definite_article(x) for x in _merge_compounds(ar_run)):
                k = _encode_arabic_token(w, max_length)
                if k:
                    keys.append(k)
        else:
            lat_run: list[str] = []
            while i < n and not _ARABIC_CHAR_RE.search(raw_tokens[i]):
                lat_clean = raw_tokens[i].lower().strip("-'")
                if lat_clean:
                    lat_run.append(lat_clean)
                i += 1
            for w in _merge_latin_compounds(lat_run):
                k = _encode_latin_token(w, max_length)
                if k:
                    keys.append(k)

    if not per_word:
        # Deduplicate adjacent codes across joined keys and truncate
        joined = "".join(keys)
        if not joined:
            return ""
        out = [joined[0]]
        for ch in joined[1:]:
            if ch != out[-1]:
                out.append(ch)
                if len(out) == max_length:
                    break
        return "".join(out)

    return " ".join(keys)


def levenshtein(a: str, b: str) -> int:
    """Compute Levenshtein edit distance in O(min(m, n)) space."""
    if a == b:
        return 0
    if len(a) < len(b):
        a, b = b, a
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        curr = [i]
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            curr.append(min(curr[j - 1] + 1, prev[j] + 1, prev[j - 1] + cost))
        prev = curr
    return prev[-1]


def match(
    a: str,
    b: str,
    max_length: int = 8,
    *,
    per_word: bool = True,
    cross_script: bool = False,
) -> bool:
    """Return True if two strings share the exact same non-empty ArPhonex key."""
    ka = encode(a, max_length, per_word=per_word, cross_script=cross_script)
    kb = encode(b, max_length, per_word=per_word, cross_script=cross_script)
    return bool(ka) and ka == kb


def similarity(
    a: str,
    b: str,
    max_length: int = 8,
    *,
    per_word: bool = True,
    cross_script: bool = False,
) -> float:
    """Compute a 0.0..1.0 similarity score combining ArPhonex keys and Levenshtein.

    Exact string matches return 1.0. Phonetic matches return 0.70..0.99 depending
    on character-level edit similarity. Non-matching keys are scored by phonetic
    key edit similarity scaled below 0.70.
    """
    sa, sb = a.strip(), b.strip()
    if not sa or not sb:
        return 0.0
    if sa == sb:
        return 1.0

    ka = encode(sa, max_length, per_word=per_word, cross_script=cross_script)
    kb = encode(sb, max_length, per_word=per_word, cross_script=cross_script)
    if not ka or not kb:
        return 0.0

    max_raw = max(len(sa), len(sb))
    raw_sim = 1.0 - (levenshtein(sa, sb) / max_raw)

    if ka == kb:
        return round(0.70 + 0.30 * raw_sim, 4)

    max_k = max(len(ka), len(kb))
    key_sim = 1.0 - (levenshtein(ka, kb) / max_k)
    return round(0.65 * key_sim, 4)


def search(
    query: str,
    candidates: Iterable[str],
    top_k: int = 5,
    max_length: int = 8,
    *,
    cross_script: bool = False,
) -> list[tuple[str, float]]:
    """Two-Stage Search: ArPhonex token blocking followed by similarity ranking."""
    q_key = encode(query, max_length, per_word=True, cross_script=cross_script)
    if not q_key or top_k <= 0:
        return []

    q_tokens = q_key.split()
    matched: list[tuple[str, float]] = []

    for cand in candidates:
        c_key = encode(cand, max_length, per_word=True, cross_script=cross_script)
        if not c_key:
            continue
        c_tokens = c_key.split()
        if all(any(ct.startswith(qt) for ct in c_tokens) for qt in q_tokens):
            score = similarity(query, cand, max_length, cross_script=cross_script)
            matched.append((cand, score))

    matched.sort(key=lambda item: item[1], reverse=True)
    return matched[:top_k]


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for `arphonex`."""
    parser = argparse.ArgumentParser(
        prog="arphonex",
        description="ArPhonex — Arabic & Cross-Script phonetic encoder CLI.",
    )
    parser.add_argument("text", nargs="+", help="Text to encode (or two texts with --compare)")
    parser.add_argument("-l", "--max-length", type=int, default=8, help="Max key length per word (default: 8)")
    parser.add_argument("--no-per-word", action="store_true", help="Emit a single combined key")
    parser.add_argument("-x", "--cross-script", action="store_true", help="Enable Latin-to-Arabic cross-script encoding")
    parser.add_argument("-c", "--compare", action="store_true", help="Compare two names and print match & similarity")
    parser.add_argument("--version", action="version", version=f"arphonex {__version__}")

    args = parser.parse_args(argv)
    per_word = not args.no_per_word

    if args.compare:
        if len(args.text) != 2:
            parser.error("--compare requires exactly two text arguments")
        a, b = args.text
        ka = encode(a, args.max_length, per_word=per_word, cross_script=args.cross_script)
        kb = encode(b, args.max_length, per_word=per_word, cross_script=args.cross_script)
        sim = similarity(a, b, args.max_length, per_word=per_word, cross_script=args.cross_script)
        status = "MATCH" if (ka and ka == kb) else "NO MATCH"
        print(f"{status} | A={ka} | B={kb} | similarity={sim:.4f}")
        return 0 if status == "MATCH" else 1

    joined = " ".join(args.text)
    print(encode(joined, args.max_length, per_word=per_word, cross_script=args.cross_script))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
