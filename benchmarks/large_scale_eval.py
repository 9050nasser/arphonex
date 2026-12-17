"""Large-scale real-world evaluation of ArPhonex v0.2 on 50,000+ Arabic names.

Datasets used (downloaded into datasets/):
  1. mdanok/Arabic-Names/Names/Full-Names-List.txt (~37,080 names)
  2. mdanok/Arabic-Names/Sahaba-Names/Full-Sahaba-Names-List.txt (~9,243 full names)
  3. Eslam2014/arabic_names_with_gender/arabic_names_with_gender.csv (~6,353 modern names)

Evaluates:
  - Invariants & throughput across all unique real Arabic names
  - Collision & Bucket Size distribution (Mean, P95, P99, Max, Scan Reduction %)
  - Noisy Query Recall on 50,000 realistic Arabic spelling/phonetic perturbations
"""

from __future__ import annotations

import csv
import random
import statistics
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from arphonex import encode as arphonex_encode
from evaluate import arabic_soundex, simple_normalize

DATASETS_DIR = ROOT / "datasets"


def load_real_names() -> list[str]:
    curated = DATASETS_DIR / "arabic_names_52k.txt"
    if curated.exists():
        return [
            line.strip()
            for line in curated.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    names: list[str] = []

    f1 = DATASETS_DIR / "mdanok_arabic_names" / "Names" / "Full-Names-List.txt"
    if f1.exists():
        names.extend(
            line.strip()
            for line in f1.read_text(encoding="utf-8", errors="ignore").splitlines()
            if line.strip()
        )

    f2 = DATASETS_DIR / "mdanok_arabic_names" / "Sahaba-Names" / "Full-Sahaba-Names-List.txt"
    if f2.exists():
        names.extend(
            line.strip()
            for line in f2.read_text(encoding="utf-8", errors="ignore").splitlines()
            if line.strip()
        )

    f3 = DATASETS_DIR / "eslam_arabic_names" / "arabic_names_with_gender.csv"
    if f3.exists():
        with f3.open("r", encoding="utf-8-sig", errors="ignore") as fp:
            reader = csv.DictReader(fp)
            for row in reader:
                val = (row.get("name") or "").strip()
                if val:
                    names.append(val)

    # Deduplicate preserving order & keep only entries with at least one Arabic letter
    seen: set[str] = set()
    unique: list[str] = []
    for n in names:
        if n not in seen and arphonex_encode(n):
            seen.add(n)
            unique.append(n)
    return unique


def perturb_arabic_name(name: str, rng: random.Random) -> str:
    """Apply realistic Arabic user-input spelling/phonetic errors."""
    s = name

    # 1. Strip diacritics randomly (most users don't type tashkeel)
    if rng.random() < 0.85:
        s = "".join(ch for ch in s if not (0x064B <= ord(ch) <= 0x065F or ord(ch) == 0x0670))

    # 2. Hamza & orthographic drops (super common)
    for src, dst in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ة", "ه"), ("ى", "ي"), ("ؤ", "و"), ("ئ", "ي")):
        if src in s and rng.random() < 0.7:
            s = s.replace(src, dst)

    # 3. Phonetic / dialectal substitutions (1 random realistic typo)
    swaps = [
        ("ق", "ك"), ("ص", "س"), ("ث", "س"), ("ذ", "ز"),
        ("ظ", "ز"), ("ض", "د"), ("ط", "ت"),
    ]
    applicable = [(a, b) for a, b in swaps if a in s]
    if applicable and rng.random() < 0.55:
        a, b = rng.choice(applicable)
        s = s.replace(a, b, 1)

    # 4. Compound spacing or definite article variation
    if "عبد " in s and rng.random() < 0.7:
        s = s.replace("عبد ", "عبد")
    elif "عبدال" in s and rng.random() < 0.5:
        s = s.replace("عبدال", "عبد ال")

    words = s.split()
    if words and len(words[0]) > 4 and words[0].startswith("ال") and words[0] != "الله" and rng.random() < 0.5:
        words[0] = words[0][2:]
        s = " ".join(words)

    # 5. Occasional tatweel or extra spaces
    if rng.random() < 0.15:
        s = f"  {s}  "

    return s


def percentile(sorted_vals: list[int], p: float) -> int:
    if not sorted_vals:
        return 0
    idx = min(len(sorted_vals) - 1, int(len(sorted_vals) * p))
    return sorted_vals[idx]


def analyze_encoder(label: str, encoder, names: list[str], noisy_queries: list[tuple[str, str]]) -> None:
    t0 = time.perf_counter()
    buckets: dict[str, list[str]] = defaultdict(list)
    for name in names:
        key = encoder(name)
        buckets[key].append(name)
    index_time = time.perf_counter() - t0

    sizes = sorted(len(v) for v in buckets.values())
    n_names = len(names)
    n_keys = len(buckets)
    mean_b = statistics.mean(sizes)
    p95 = percentile(sizes, 0.95)
    p99 = percentile(sizes, 0.99)
    max_b = sizes[-1]
    reduction = (1.0 - (mean_b / n_names)) * 100.0

    # Measure Recall & Avg Candidate Set Size on noisy queries
    hits = 0
    cand_total = 0
    for orig, noisy in noisy_queries:
        qk = encoder(noisy)
        cands = buckets.get(qk, [])
        cand_total += len(cands)
        if orig in cands:
            hits += 1

    recall = (hits / len(noisy_queries)) * 100.0
    avg_cands = cand_total / len(noisy_queries)

    print(
        f"{label:<22} | Keys: {n_keys:>6,} | Mean: {mean_b:5.2f} | "
        f"P95: {p95:>3} | P99: {p99:>3} | Max: {max_b:>4} | "
        f"Recall: {recall:6.2f}% | AvgCands: {avg_cands:6.1f} | "
        f"ScanSkip: {reduction:6.3f}% | {n_names/index_time:,.0f} n/s"
    )

    if label == "ArPhonex v0.2":
        top5 = Counter({k: len(v) for k, v in buckets.items()}).most_common(5)
        print("\n  Top 5 largest ArPhonex buckets (inspect for potential over-merging):")
        for k, cnt in top5:
            sample = ", ".join(buckets[k][:6])
            print(f"    {k:<12} ({cnt:>3} names): {sample} ...")
        print()


def main() -> None:
    names = load_real_names()
    print(f"Loaded {len(names):,} unique real Arabic names from combined open-source corpora.\n")

    # Verify invariants on all real names
    for n in names:
        k = arphonex_encode(n)
        assert k.isascii() and k == k.upper(), f"Invariant violated on {n!r} -> {k!r}"
    print(f"[OK] All {len(names):,} names passed ASCII-uppercase & zero-crash invariants.\n")

    # Generate 50,000 realistic noisy queries
    rng = random.Random(2026)
    sample_pool = rng.choices(names, k=50_000)
    noisy_queries = [(orig, perturb_arabic_name(orig, rng)) for orig in sample_pool]

    print(f"Evaluating on {len(names):,} indexed names & {len(noisy_queries):,} noisy queries:\n")
    for label, fn in (
        ("Simple Normalization", simple_normalize),
        ("Classic Arabic Soundex", arabic_soundex),
        ("ArPhonex v0.2", arphonex_encode),
    ):
        analyze_encoder(label, fn, names, noisy_queries)


if __name__ == "__main__":
    main()
