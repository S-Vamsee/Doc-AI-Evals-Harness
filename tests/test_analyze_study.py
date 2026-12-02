"""The study's measures on small hand-made data, where the right numbers are known."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("analyze_study", ROOT / "scripts/analyze_study.py")
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)


def _row(run, provider, value, correct, verified, field="total", kind="label", doc="d1",
         type_="money"):
    return {"run": run, "provider": provider, "doc": doc, "field": field, "type": type_,
            "value": value, "expected_null": False, "correct": correct, "verified": verified,
            "kind": kind if verified else None}


def test_wilson_matches_a_known_value():
    low, high = study.wilson(8, 10)
    assert round(low, 3) == 0.490 and round(high, 3) == 0.943
    assert study.wilson(0, 0) is None
    low, high = study.wilson(0, 20)
    assert low == 0.0 and round(high, 3) == 0.161


def test_change_rate_counts_differing_pairs_within_a_provider():
    rows = [_row("r1", "a", "10", True, True), _row("r2", "a", "10", True, True),
            _row("r3", "a", "12", False, False),
            _row("r4", "b", "10", True, True)]  # one run of b: no pairs
    result = study.change_rate(rows)["all"]
    assert (result["k"], result["n"]) == (2, 3)


def test_provider_change_rate_compares_each_providers_usual_value():
    rows = [_row("r1", "a", "10", True, True), _row("r2", "a", "10", True, True),
            _row("r3", "b", "12", False, False), _row("r4", "b", "12", False, False),
            _row("r5", "c", "10", True, True)]
    result = study.provider_change_rate(rows)
    assert (result["k"], result["n"]) == (2, 3)  # a-b and b-c differ, a-c agree


def test_tiebreak_verified_pick_beats_majority_when_majority_is_wrong():
    # Three runs say 12 (wrong, unverified); two say 10 (right, verified).
    rows = [_row(f"r{i}", "a", "12", False, False) for i in range(3)] + \
           [_row(f"r{i}", "a", "10", True, True) for i in range(3, 5)]
    result = study.tiebreak(rows, "provider")
    assert result["disagreeing_fields"] == 1
    assert result["verified"]["k"] == 1 and result["majority"]["k"] == 0
    assert result["first"]["k"] == 0  # r0 said 12


def test_tiebreak_falls_back_to_majority_when_nothing_is_verified():
    rows = [_row("r1", "a", "10", True, False), _row("r2", "a", "10", True, False),
            _row("r3", "a", "12", False, False)]
    result = study.tiebreak(rows, "provider")
    assert result["verified"]["k"] == result["majority"]["k"] == 1


def test_error_rates_split_by_verified_and_lucky_correct():
    rows = [_row("r1", "a", "10", True, True), _row("r2", "a", "10", True, True),
            _row("r3", "a", "12", False, False), _row("r4", "a", "10", True, False),
            _row("r5", "a", None, True, False)]  # a correct "not printed": not an answer
    runs = {f"r{i}": {"provider": "a", "cost": 0.01, "pages": 1, "incomplete_pages": 0}
            for i in range(1, 6)}
    result = study.analyse(rows, runs)
    assert (result["error_when_verified"]["k"], result["error_when_verified"]["n"]) == (0, 2)
    assert (result["error_when_not_verified"]["k"],
            result["error_when_not_verified"]["n"]) == (1, 2)
    assert (result["lucky_correct"]["k"], result["lucky_correct"]["n"]) == (1, 3)
    assert (result["automation"]["k"], result["automation"]["n"]) == (2, 4)
    assert result["cost_per_correct_verified_field"] == pytest.approx(0.05 / 2)
    assert "95% range" in study.render(result)


def test_failed_calls_are_counted_apart_and_never_scored_as_wrong():
    ok = _row("r1", "a", "10", True, True)
    failed = {**_row("r2", "a", None, False, False), "failed": True}
    runs = {r: {"provider": "a", "cost": 0.0, "pages": 1, "incomplete_pages": 0}
            for r in ("r1", "r2")}
    result = study.analyse([ok, failed], runs)
    assert (result["failed_calls"]["k"], result["failed_calls"]["n"]) == (1, 2)
    assert result["providers"]["a"]["value_correct"]["n"] == 1
    assert result["change_rate"]["all"]["n"] == 0  # the failed run is not a "change"


def test_repeats_of_one_field_count_once():
    rows = [_row(f"r{i}", "a", "10", True, True) for i in range(8)] + \
           [_row(f"r{i}", "a", "x", False, False, field="other") for i in range(8)]
    runs = {f"r{i}": {"provider": "a", "cost": 0.0, "pages": 1, "incomplete_pages": 0}
            for i in range(8)}
    result = study.analyse(rows, runs)
    assert (result["fields_wrong_when_verified"]["k"],
            result["fields_wrong_when_verified"]["n"]) == (0, 1)
    assert (result["fields_wrong_when_not_verified"]["k"],
            result["fields_wrong_when_not_verified"]["n"]) == (1, 1)
