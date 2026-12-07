"""Day 9/10: the Step H measurement report, including the raw-vs-verified confusion
matrix and the three cost metrics, is written and tested on saved dev replies.

No model call happens here -- model_request is a fixture, exactly like
tests/test_development_run.py. The analysis script runs against the resulting
saved run, never a fresh call, per STUDY_PROTOCOL.md's rule that it is
tested on development documents before the held-back documents are run.
"""

import json
from pathlib import Path

from src.development_run import run_development
from src.measurement import build_measurement_report, render_measurement_report


ROOT = Path(__file__).resolve().parents[1]


def _abstaining_reply(messages):
    """Every requested field comes back with value None and an empty quote: never
    verified (no quote to ground it), and wrong wherever the key expects a real value."""
    if "top-level keys" in messages[0]["content"]:
        user = messages[1]["content"]
        requested = json.loads(user.split("Requested keyed field names: ", 1)[1].split("\n", 1)[0])
        content = json.dumps({"fields": {name: {"value": None, "quote": "",
                                                "kind": "labelled_value", "origin": "extracted"}
                                         for name in requested}})
    else:
        content = '{"facts": []}'
    return {"content": content, "usage": {},
            "api_created_at": None, "latency_seconds": 0.0}


def _cached_scan(_path, _baseline):
    return {"pages": ["Cached public scan text with enough words to pass the page minimum."
                      ] * 3, "cache_signature": "fixture-signature", "cache_hit": True}


def _run_fixture(tmp_path, model_request=_abstaining_reply):
    return run_development(root=ROOT, output_root=tmp_path,
                           model_request=model_request, scan_loader=_cached_scan)


def test_measurement_report_reads_only_the_saved_run(tmp_path):
    run_dir = _run_fixture(tmp_path)
    report = build_measurement_report(run_dir, root=ROOT)

    assert report["documents"] == 20
    assert report["documents_total"] == 20
    assert report["run_complete"] is True
    assert report["pages"] >= 20
    assert len(report["key_version_covered"]) == 20
    assert report["by_document_and_field_type"], "every keyed field must land in some bucket"
    assert sum(row["fields_scored"] for row in report["by_document_and_field_type"]) > 0
    # Every field was abstained (value: None) by the fixture reply, so value is wrong
    # wherever the key expects a real answer -- that must show up, not be hidden.
    assert any(row["value_accuracy"] is not None and row["value_accuracy"] < 100.0
               for row in report["by_document_and_field_type"])
    assert report["latency"]["count"] == report["pages"]


def test_measurement_report_renders_markdown_with_reported_scores(tmp_path):
    run_dir = _run_fixture(tmp_path)
    report = build_measurement_report(run_dir, root=ROOT)
    text = render_measurement_report(report)
    for heading in ("Value", "Verified", "Misses by kind", "Known gap",
                    "confusion matrix", "Cost ("):
        assert heading in text
    # Evidence presence/support are named only in the known-gap note, never as a
    # scored column -- the table header must not claim a score this run can't back.
    assert "| Document type | Field type | Fields scored | Value | Verified |" in text


def test_misses_by_kind_counts_every_non_verified_record(tmp_path):
    run_dir = _run_fixture(tmp_path)
    report = build_measurement_report(run_dir, root=ROOT)
    # The fixture abstains on every field, so every record is a real, caught miss,
    # never a silently-passed one, and none is misreported as "evidence confirmed".
    assert isinstance(report["misses_by_kind"], dict)
    assert sum(report["misses_by_kind"].values()) > 0
    assert all(isinstance(count, int) and count > 0 for count in report["misses_by_kind"].values())


def test_confusion_matrix_reconciles_with_the_keyed_denominator(tmp_path):
    run_dir = _run_fixture(tmp_path)
    report = build_measurement_report(run_dir, root=ROOT)
    cm = report["confusion_matrix"]
    assert cm["reconciles_with_keyed_denominator"] is True
    assert sum(cm["cells"].values()) == cm["total_keyed_fields"]
    # The fixture always returns an empty quote, so nothing can pass the evidence
    # check (verified requires a non-empty quote and a location) -- confirmed by
    # reading the actual run rather than assumed: both verified cells are zero.
    assert cm["cells"]["correct_and_verified"] == 0
    assert cm["cells"]["incorrect_and_verified"] == 0
    assert cm["cells"]["incorrect_and_not_verified"] > 0
    # Null-safe: no verified fields at all here, so precision/error-rate must be
    # reported as null, never as a division by zero or a fabricated 0%/100%.
    assert cm["verified_precision"] is None
    assert cm["verified_error_rate"] is None
    assert cm["false_acceptance_rate"] == 0.0
    assert cm["correct_verified_yield"] == 0.0


def test_classify_keyed_field_covers_all_six_outcomes_with_hand_built_records():
    """Unit-level, not pipeline-level: this is the exact case the Day-9 audit found in
    a real saved run (4 of 29 keyed-verified facts were wrong) -- incorrect_and_verified
    must be reachable, not defined away as impossible. Also proves ambiguous (more than
    one record claims the same field) and omitted (no record at all) are preserved
    rather than silently folded into "incorrect"."""
    from src.measurement import _classify_keyed_field

    def record(state):
        return {"relation": "x", "state": state}

    cases = [
        ({"field": "x", "exact": "pass"}, {"x": [record("verified")]}, "correct_and_verified"),
        ({"field": "x", "exact": "pass"}, {"x": [record("uncertain")]}, "correct_and_not_verified"),
        ({"field": "x", "exact": "fail"}, {"x": [record("verified")]}, "incorrect_and_verified"),
        ({"field": "x", "exact": "fail"}, {"x": [record("failed")]}, "incorrect_and_not_verified"),
        ({"field": "x", "exact": "fail"}, {}, "omitted"),
        ({"field": "x", "exact": "fail"}, {"x": [record("uncertain"), record("uncertain")]},
         "ambiguous"),
    ]
    for field_entry, records_by_relation, expected in cases:
        assert _classify_keyed_field(field_entry, records_by_relation) == expected


def test_build_confusion_matrix_reconciles_with_a_known_mixed_set():
    from src.measurement import build_confusion_matrix

    summary = {"page_results": [{"run_folder": "p1"}]}

    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        page_dir = Path(tmp) / "p1"
        page_dir.mkdir()
        result = {
            "scored": {"fields": [
                {"field": "a", "exact": "pass", "expected": "1"},
                {"field": "b", "exact": "pass", "expected": "2"},
                {"field": "c", "exact": "fail", "expected": None},
                {"field": "d", "exact": "fail", "expected": "4"},
                {"field": "e", "exact": "fail", "expected": "5"},
                {"field": "f", "exact": "fail", "expected": "6"},
            ]},
            "records": [
                {"relation": "a", "state": "verified", "source_call": "keyed"},
                {"relation": "b", "state": "uncertain", "source_call": "keyed"},
                {"relation": "c", "state": "verified", "source_call": "keyed"},
                {"relation": "d", "state": "failed", "source_call": "keyed"},
                {"relation": "f", "state": "uncertain", "source_call": "keyed"},
                {"relation": "f", "state": "uncertain", "source_call": "keyed"},
                {"relation": "open_only", "state": "verified", "source_call": "open"},
            ],
        }
        (page_dir / "result.json").write_text(json.dumps(result), encoding="utf-8")
        cm = build_confusion_matrix(summary, Path(tmp))

    assert cm["cells"] == {"correct_and_verified": 1, "correct_and_not_verified": 1,
                           "incorrect_and_verified": 1, "incorrect_and_not_verified": 1,
                           "omitted": 1, "ambiguous": 1}
    assert cm["total_keyed_fields"] == 6
    assert cm["reconciles_with_keyed_denominator"] is True
    assert cm["open_facts_unscored"] == 1
    assert cm["raw_accuracy"] == 33.33
    assert cm["verified_precision"] == 50.0
    assert cm["verified_error_rate"] == 50.0
    assert cm["false_acceptance_rate"] == 50.0
    assert cm["error_interception_rate"] == 50.0
    assert cm["correct_output_withholding_rate"] == 50.0
    assert cm["verification_coverage"] == 33.33
    assert cm["correct_verified_yield"] == 16.67
    # c is the one null-expected field; it can never land in correct_and_verified
    # (that cell requires a non-empty quote, which a correct abstention never has),
    # so the achievable ceiling for correct_verified_yield is below 100%.
    assert cm["populated_keyed_fields"] == 5
    assert cm["null_expected_keyed_fields"] == 1
    assert cm["correct_verified_yield_ceiling"] == 83.33
    # a=pass/verified, b=pass/uncertain, c=fail(null-expected)/verified,
    # d=fail/failed, e=omitted, f=fail/ambiguous -- of the 5 populated fields
    # (a,b,d,e,f), a and b are raw-exact-pass: 2/5.
    assert cm["populated_field_accuracy"] == 40.0
    # c is the only null-expected field, and it is raw-exact-fail (a false fill):
    # 0/1.
    assert cm["abstention_accuracy"] == 0.0
    # Of the 5 populated fields, only a is correct_and_verified or
    # incorrect_and_verified: 1/5.
    assert cm["populated_verification_coverage"] == 20.0
    # Of the 5 populated fields, only a is correct_and_verified: 1/5.
    assert cm["populated_correct_verified_yield"] == 20.0
    assert set(cm["metric_denominators"]) == {
        "raw_accuracy", "verified_precision", "verified_error_rate",
        "false_acceptance_rate", "error_interception_rate",
        "correct_output_withholding_rate", "verification_coverage",
        "correct_verified_yield", "populated_field_accuracy", "abstention_accuracy",
        "populated_verification_coverage", "populated_correct_verified_yield"}


def test_open_fact_sharing_a_keyed_relation_name_does_not_make_the_field_ambiguous():
    """Reconciliation finding, 2026-12-06: the open call often re-identifies a field
    under the same relation name as a keyed field. score_records() (policy.py) only
    ever scores keyed_checked (core_pipeline.py), so that collision never touches the
    frozen "exact" verdict -- but build_confusion_matrix previously grouped records by
    relation over the FULL records list (keyed + open), so a field with a uniquely
    correct keyed match and an unrelated open fact of the same name was misclassified
    "ambiguous" instead of correct_and_verified/correct_and_not_verified. Traced against
    both real live runs: every field this affected (29/103 in dev, 6/32 in held-back)
    already had exact == "pass" from its lone keyed record; the "ambiguous" cell counted
    a reporting artifact, not a genuine case of the model naming two different keyed
    answers for one field."""
    from src.measurement import build_confusion_matrix

    summary = {"page_results": [{"run_folder": "p1"}]}

    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        page_dir = Path(tmp) / "p1"
        page_dir.mkdir()
        result = {
            "scored": {"fields": [{"field": "invoice_number", "exact": "pass",
                                   "expected": "INV-1"}]},
            "records": [
                {"relation": "invoice_number", "state": "verified", "source_call": "keyed"},
                {"relation": "invoice_number", "state": "uncertain", "source_call": "open"},
            ],
        }
        (page_dir / "result.json").write_text(json.dumps(result), encoding="utf-8")
        cm = build_confusion_matrix(summary, Path(tmp))

    assert cm["cells"]["correct_and_verified"] == 1
    assert cm["cells"]["ambiguous"] == 0
    assert cm["open_facts_unscored"] == 1


def test_cost_metrics_have_three_distinct_null_safe_denominators(tmp_path):
    run_dir = _run_fixture(tmp_path)
    report = build_measurement_report(run_dir, root=ROOT)
    cost = report["cost"]
    # The fixture's replies carry no usage data, so total cost is zero and every
    # per-unit metric must come back null, not a fabricated number or a crash.
    assert cost["total_cost_usd_estimate"] == 0.0
    assert cost["cost_per_verified_fact_including_open_usd"] is None
    assert cost["cost_per_keyed_verified_field_usd"] is None
    assert cost["cost_per_correct_keyed_verified_field_usd"] is None
    assert cost["label"] == "hosted token-rate reference estimate, not confirmed billed cost"
    assert cost["denominators"]["verified_facts_including_open"] == 0
    assert "No incomplete calls" in cost["incomplete_call_disclosure"]


def test_incomplete_run_is_marked_prominently_and_not_silently_dropped(tmp_path, monkeypatch):
    import src.development_run as development_run

    real_open = __import__("pymupdf").open
    calls = {"n": 0}

    def flaky_open(path, *args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("Simulated unreadable file")
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(development_run.pymupdf, "open", flaky_open)
    run_dir = _run_fixture(tmp_path)
    report = build_measurement_report(run_dir, root=ROOT)
    assert report["run_complete"] is False
    assert report["documents"] < report["documents_total"]
    assert report["fields_scored_total"] < report["expected_fields_total"]
    assert report["run_failures"], "a document that failed outright must be named, not dropped"
    text = render_measurement_report(report)
    assert "INCOMPLETE RUN" in text
    assert "Run failures" in text
