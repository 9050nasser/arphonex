"""Unit test suite for ArPhonex driven by the language-agnostic test_vectors.json."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from arphonex import encode, main, match, search, similarity

VECTORS_PATH = Path(__file__).parent / "test_vectors.json"
VECTORS = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "case",
    VECTORS["equivalent_pairs"],
    ids=lambda c: f"{c['category']}:{c['a']}=={c['b']}",
)
def test_equivalent_pairs(case: dict[str, str]) -> None:
    assert encode(case["a"]) == case["expected"]
    assert encode(case["b"]) == case["expected"]


@pytest.mark.parametrize(
    "case",
    VECTORS["negative_pairs"],
    ids=lambda c: f"{c['category']}:{c['a']}!={c['b']}",
)
def test_negative_pairs(case: dict[str, str]) -> None:
    key_a = encode(case["a"])
    key_b = encode(case["b"])
    assert key_a == case["expected_a"]
    assert key_b == case["expected_b"]
    assert key_a != key_b


@pytest.mark.parametrize(
    "case",
    VECTORS["single_cases"],
    ids=lambda c: f"{c['category']}:{c['input']!r}(max={c['max_length']},pw={c['per_word']})",
)
def test_single_cases(case: dict) -> None:
    result = encode(
        case["input"],
        max_length=case["max_length"],
        per_word=case["per_word"],
    )
    assert result == case["expected"]


def test_negative_max_length() -> None:
    assert encode("إبراهيم", max_length=-5) == ""


def test_output_invariants() -> None:
    for case in VECTORS["equivalent_pairs"]:
        for sample in (case["a"], case["b"]):
            result = encode(sample)
            assert result.isascii()
            assert result == result.upper()


@pytest.mark.parametrize(
    "case",
    VECTORS["cross_script_pairs"],
    ids=lambda c: f"cross:{c['arabic']}=={c['latin']}",
)
def test_cross_script_pairs(case: dict[str, str]) -> None:
    assert encode(case["arabic"], cross_script=True) == case["expected"]
    assert encode(case["latin"], cross_script=True) == case["expected"]
    assert match(case["arabic"], case["latin"], cross_script=True)


def test_high_level_apis_and_cli() -> None:
    assert match("إبراهيم", "ابرهيم") is True
    assert match("حامد", "خالد") is False
    assert similarity("محمد", "محمد") == 1.0
    assert 0.70 <= similarity("إبراهيم", "ابرهيم") < 1.0
    assert similarity("حامد", "خالد") < 0.70

    results = search("Ibrahim", ["إبراهيم الشافعي", "خالد المصري", "محمد السيد"], cross_script=True)
    assert results and results[0][0] == "إبراهيم الشافعي"

    assert main(["-x", "-c", "إبراهيم", "Ibrahim"]) == 0
    assert main(["-c", "حامد", "خالد"]) == 1
