"""Evaluation benchmark: ArPhonex v0.2 vs Classic Arabic Soundex vs Simple Normalization.

Measures Precision, Recall, F1-Score, and False-Positive Rate on a labeled
evaluation set of realistic Arabic name pairs (true phonetic/orthographic
variants vs hard negative non-matching names).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from arphonex import encode as arphonex_encode

# ---------------------------------------------------------------------------
# Baseline 1: Simple Orthographic Normalization (exact match after cleanup)
# ---------------------------------------------------------------------------
_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")
_SIMPLE_TRANS = str.maketrans("أإآٱةى", "ااااهي")


def simple_normalize(text: str) -> str:
    s = _DIACRITICS_RE.sub("", text).translate(_SIMPLE_TRANS)
    return " ".join(s.split())


# ---------------------------------------------------------------------------
# Baseline 2: Classic 6-Group Arabic Soundex (length 4 per word)
# Widely-used Soundex adaptation for Arabic (1:ب ف, 2:ج ح خ س ش ص ز ث ع غ ق ك ه,
# 3:ت د ذ ض ط ظ, 4:ل, 5:م ن, 6:ر; vowels ا و ي ء dropped; truncated to 4 chars).
# ---------------------------------------------------------------------------
_AR_SOUNDEX_MAP: dict[str, str] = {
    "ب": "1",
    "ف": "1",
    "ج": "2",
    "ح": "2",
    "خ": "2",
    "س": "2",
    "ش": "2",
    "ص": "2",
    "ز": "2",
    "ث": "2",
    "ع": "2",
    "غ": "2",
    "ق": "2",
    "ك": "2",
    "ه": "2",
    "ة": "2",
    "ت": "3",
    "د": "3",
    "ذ": "3",
    "ض": "3",
    "ط": "3",
    "ظ": "3",
    "ل": "4",
    "م": "5",
    "ن": "5",
    "ر": "6",
}


def arabic_soundex(text: str) -> str:
    cleaned = simple_normalize(text)
    keys: list[str] = []
    for word in cleaned.split():
        if not word:
            continue
        first = word[0]
        prev = _AR_SOUNDEX_MAP.get(first, "")
        out = [first]
        for ch in word[1:]:
            code = _AR_SOUNDEX_MAP.get(ch, "")
            if code and code != prev:
                out.append(code)
            prev = code
            if len(out) == 4:
                break
        keys.append("".join(out).ljust(4, "0"))
    return " ".join(keys)


# ---------------------------------------------------------------------------
# Labeled Evaluation Dataset (True Variants vs Hard Negative Pairs)
# ---------------------------------------------------------------------------
POSITIVE_PAIRS: list[tuple[str, str]] = [
    # Orthographic & vowel variations
    ("إبراهيم", "ابرهيم"),
    ("مصطفى", "مصطفي"),
    ("يوسف", "يسف"),
    ("مُحَمَّد", "محممد"),
    ("أحمد", "احمد"),
    ("إسماعيل", "اسماعيل"),
    ("فاطمة", "فاطمه"),
    ("خديجة", "خديجه"),
    ("عائشة", "عايشه"),
    ("آمنة", "امنه"),
    # Compound names
    ("عبد الله", "عبدالله"),
    ("عبد الرحمن", "عبدالرحمن"),
    ("عبد الرحيم", "عبدالرحيم"),
    ("عبد العزيز", "عبدالعزيز"),
    ("أبو بكر", "ابوبكر"),
    ("أبي بكر", "ابو بكر"),
    ("أم كلثوم", "امكلثوم"),
    ("ذو الفقار", "ذوالفقار"),
    # Definite article & hamza determinism
    ("السيد", "سيد"),
    ("الشافعي", "شافعي"),
    ("الحسيني", "حسيني"),
    ("المصري", "مصري"),
    ("إلهام", "الهام"),
    ("إلياس", "الياس"),
    # Internal hamza drops
    ("فؤاد", "فواد"),
    ("وائل", "وايل"),
    ("علاء", "علا"),
    ("رئيس", "ريس"),
    ("وفاء", "وفا"),
    ("شيماء", "شيما"),
    ("رائد", "رايد"),
    # Phonetic / dialectal confusions
    ("رمضان", "رمدان"),
    ("قاسم", "كاسم"),
    ("منذر", "منزر"),
    ("ثروت", "سروت"),
    ("عثمان", "عسمان"),
    ("صلاح", "سلاح"),
    ("طارق", "تارك"),
    ("ظافر", "زافر"),
    ("ذكي", "زكي"),
    # Multi-word full names
    ("محمد السيد إبراهيم", "مُحَمَّد سيد ابرهيم"),
    ("عبد الله مصطفى الشافعي", "عبدالله مصطفي شافعي"),
    ("فؤاد عبد الرحمن المصري", "فواد عبدالرحمن مصري"),
    ("إلهام قاسم يوسف", "الهام كاسم يسف"),
    ("وائل منذر رمضان", "وايل منزر رمدان"),
]

HARD_NEGATIVE_PAIRS: list[tuple[str, str]] = [
    # Distinct names that classic Soundex frequently collides
    ("حامد", "خالد"),
    ("جمال", "شمال"),
    ("حسن", "غسان"),
    ("جابر", "شابر"),
    ("سالم", "ظالم"),
    ("حسام", "عصام"),
    ("خالد", "جالد"),
    ("شريف", "جريف"),
    ("حسين", "غصين"),
    ("سعيد", "سيد"),
    ("كريم", "حريم"),
    ("قادر", "حادر"),
    ("سليم", "عليم"),
    ("شادي", "هادي"),
    ("جميل", "كميل"),
    ("غريب", "قريب"),
    ("حبيب", "خبيب"),
    ("عادل", "جادل"),
    ("ساهر", "قاهر"),
    ("صادق", "حاذق"),
    # Compound names that short keys collide
    ("عبد الرحمن", "عبد الرحيم"),
    ("عبد الله", "عبد العزيز"),
    ("عبد الفتاح", "عبد الغفار"),
    ("أبو بكر", "أبو زيد"),
    # Distinct names sharing consonant structure except key phonetic groups
    ("مراد", "مراز"),
    ("سمير", "زمير"),
    ("باسم", "باشم"),
    ("نادر", "ناظر"),
    ("تامر", "ثامر"),
    ("داليا", "زالية"),
    ("فارس", "فارش"),
    ("كامل", "حامل"),
    ("ماجد", "ماشد"),
    ("راشد", "راجد"),
    ("عمر", "قمر"),
    ("هاني", "خاني"),
    ("جهاد", "شهاد"),
    ("صالح", "فالح"),
    ("طارق", "فاروق"),
    ("مريم", "مرام"),
    ("ياسر", "ياسين"),
    ("وليد", "وحيد"),
    ("أمين", "أنين"),
    ("محمود", "مسعود"),
    ("إبراهيم", "إسماعيل"),
]


@dataclass
class Metrics:
    name: str
    tp: int
    fn: int
    fp: int
    tn: int

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if (self.tp + self.fp) else 0.0

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if (self.tp + self.fn) else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if (p + r) else 0.0

    @property
    def fpr(self) -> float:
        return self.fp / (self.fp + self.tn) if (self.fp + self.tn) else 0.0


def evaluate(name: str, encoder) -> Metrics:
    tp = sum(1 for a, b in POSITIVE_PAIRS if encoder(a) == encoder(b))
    fn = len(POSITIVE_PAIRS) - tp
    fp = sum(1 for a, b in HARD_NEGATIVE_PAIRS if encoder(a) == encoder(b))
    tn = len(HARD_NEGATIVE_PAIRS) - fp
    return Metrics(name=name, tp=tp, fn=fn, fp=fp, tn=tn)


def main() -> None:
    models = [
        ("Simple Normalization", simple_normalize),
        ("Classic Arabic Soundex", arabic_soundex),
        ("ArPhonex v0.2", arphonex_encode),
    ]

    print(
        f"Evaluation Set: {len(POSITIVE_PAIRS)} Positive Pairs + "
        f"{len(HARD_NEGATIVE_PAIRS)} Hard Negative Pairs\n"
    )
    print(
        f"{'Algorithm':<24} | {'Precision':>9} | {'Recall':>8} | {'F1-Score':>8} | "
        f"{'FPR (FP)':>10} | {'TP/Pos':>7}"
    )
    print("-" * 80)

    for label, fn in models:
        m = evaluate(label, fn)
        print(
            f"{m.name:<24} | {m.precision*100:8.2f}% | {m.recall*100:7.2f}% | "
            f"{m.f1*100:7.2f}% | {m.fpr*100:6.2f}% ({m.fp:>2}) | {m.tp:>2}/{len(POSITIVE_PAIRS)}"
        )


if __name__ == "__main__":
    main()
