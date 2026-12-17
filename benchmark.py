"""Throughput and O(n) scaling benchmark for ArPhonex."""

from __future__ import annotations

import random
import time

from arphonex import encode

FIRST_NAMES = [
    "مُحَمَّد",
    "أحمد",
    "إبراهيم",
    "مصطفى",
    "عبد الله",
    "عبد الرحمن",
    "عبد الرحيم",
    "السيد",
    "يوسف",
    "رمضان",
    "قاسم",
    "منذر",
    "فاطمة",
    "إلهام",
    "فؤاد",
    "وائل",
    "علاء",
    "خالد",
    "حامد",
    "جمال",
    "أبو بكر",
    "أم كلثوم",
]

LAST_NAMES = [
    "الشافعي",
    "المصري",
    "الحسيني",
    "عبد العزيز",
    "السيد",
    "منصور",
    "سليمان",
    "العربي",
    "عبد الفتاح",
    "إسماعيل",
]


def generate_dataset(count: int, seed: int = 42) -> list[str]:
    rng = random.Random(seed)
    return [
        f"{rng.choice(FIRST_NAMES)} {rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
        for _ in range(count)
    ]


def run_throughput_benchmark(count: int = 100_000) -> None:
    names = generate_dataset(count)

    # Warm-up
    for name in names[:1_000]:
        encode(name)

    start = time.perf_counter()
    for name in names:
        encode(name)
    elapsed = time.perf_counter() - start

    throughput = count / elapsed
    print(f"Dataset size : {count:,} Arabic full names (3-word)")
    print(f"Elapsed time : {elapsed:.4f} s")
    print(f"Throughput   : {throughput:,.0f} names/sec")
    print(f"Avg latency  : {(elapsed / count) * 1e6:.2f} us/name")


def run_linearity_check() -> None:
    print("\nO(n) Scaling Check (single string of length N chars):")
    base = "عبد الرحمن محمد إبراهيم مصطفى "
    for multiplier in (100, 1_000, 10_000):
        sample = base * multiplier
        start = time.perf_counter()
        encode(sample)
        elapsed = time.perf_counter() - start
        chars = len(sample)
        print(
            f"  N = {chars:>7,} chars -> {elapsed * 1000:7.3f} ms "
            f"({chars / elapsed / 1e6:5.2f} M chars/sec)"
        )


if __name__ == "__main__":
    run_throughput_benchmark(100_000)
    run_linearity_check()
