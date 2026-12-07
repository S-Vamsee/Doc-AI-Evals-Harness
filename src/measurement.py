"""Day 9/10: the Step H measurement report, rehearsed offline against saved replies.

Reads only what a development run already wrote to disk (manifest.json, summary.json,
and each page's result.json under run_folder). Makes no model call of its own.

Confusion-matrix classification reuses score_records' own canonical match (the
"exact" verdict in result["scored"]["fields"]) rather than re-joining facts to answer-key
fields by name on its own -- that avoids a second, possibly-disagreeing notion of what
counts as a match for a field that was extracted twice (ambiguous) or never (omitted).
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _truth_dir(root: Path, environment: str) -> Path:
    """The same report shape works for either dataset -- only the ground-truth
    folder differs, and that is read from the run's own manifest, never guessed."""
    if environment == "live-heldback":
        return root / "data" / "held_back" / "ground_truth"
    return root / "data" / "ground_truth"


def _field_types(root: Path, doc_id: str, environment: str = "live-dev") -> dict[str, str]:
    key_path = _truth_dir(root, environment) / f"{doc_id}.json"
    fields = _load_json(key_path)["fields"]
    return {field["field"]: field["type"] for field in fields}


def _document_types(root: Path, environment: str) -> dict[str, str]:
    """doc_id -> human-readable type, for the measurement report's per-type
    breakdown only -- never fed into any extraction prompt. The held-back set has
    its own sidecar registry (held_back/document_types.json), separate from the
    frozen manifest and ground truth; a document missing from it (or a dev run,
    which always has a sources.json) falls back to "unknown", not a crash."""
    if environment == "live-heldback":
        path = root / "data" / "held_back" / "document_types.json"
        if not path.is_file():
            return {}
        return {entry["doc_id"]: entry["type"] for entry in _load_json(path)}
    return {entry["doc_id"]: entry["type"] for entry in _load_json(root / "data" / "sources.json")}


def _non_verified_kind(record: dict) -> str:
    """A label for why a non-verified record is what it is, from fields that are
    actually populated on every code path (state/stage/evidence_support), not from
    check_layer: that field is only set inside _with_state/_verified and the one line
    in core_pipeline.py (run_text_page), so most "uncertain" records leave it at its
    unset default of None -- indistinguishable from "passed both checks" if read on
    its own. Confirmed against a real saved run: 473 of 556 records were state
    "uncertain" with check_layer None, almost all from code paths that never call
    _with_state. Treating that None as a pass would silently misreport a majority of
    records as fully evidenced when they were never checked at that layer at all.
    """
    return f"{record['state']}:{record.get('stage')}:{record.get('evidence_support')}"


def _classify_keyed_field(field_entry: dict, records_by_relation: dict[str, list[dict]]) -> str:
    """One of: omitted, ambiguous, correct_and_verified, correct_and_not_verified,
    incorrect_and_verified, incorrect_and_not_verified. "exact" is taken as-is from
    score_records, never recomputed here."""
    matches = records_by_relation.get(field_entry["field"], [])
    if not matches:
        return "omitted"
    if len(matches) > 1:
        return "ambiguous"
    correct = field_entry["exact"] == "pass"
    verified = matches[0]["state"] == "verified"
    if correct and verified:
        return "correct_and_verified"
    if correct and not verified:
        return "correct_and_not_verified"
    if not correct and verified:
        return "incorrect_and_verified"
    return "incorrect_and_not_verified"


def _rate(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator * 100, 2) if denominator else None


def build_confusion_matrix(summary: dict, run_dir: Path) -> dict:
    """Raw-extraction-correctness vs. verification, over every keyed field in every
    completed page of this run. Open (unscored) facts are counted separately, never
    folded into these cells -- they have no answer-key entry to be correct or wrong
    against. Does not touch or reactivate the AI judge.

    A null-expected field (the answer key itself says "correct is: nothing") can
    never land in the two "verified" cells: counts["verified"] in core_pipeline.py
    (line ~596) and the FactRecord validator both require a non-empty quote, which
    a correct abstention never has. So correct_and_verified (TP) structurally
    excludes every correctly-abstained null field -- correct_verified_yield (TP /
    all keyed fields) can never reach 100% on a set with null-expected fields, for
    a reason that has nothing to do with extraction quality. populated_keyed_fields
    / null_expected_keyed_fields and a yield_ceiling are reported below so that
    isn't misread as a quality problem.
    """
    run_dir = Path(run_dir)
    cells = {"correct_and_verified": 0, "correct_and_not_verified": 0,
             "incorrect_and_verified": 0, "incorrect_and_not_verified": 0,
             "omitted": 0, "ambiguous": 0}
    open_fact_count = 0
    total_keyed_fields = 0
    populated_keyed_fields = 0
    null_expected_keyed_fields = 0
    populated_correct = 0          # raw-exact correct, populated fields only
    null_correct = 0               # raw-exact correct (correctly abstained), null-expected only
    populated_tp = 0                # correct_and_verified, populated fields only
    populated_verified = 0          # correct_and_verified + incorrect_and_verified, populated only

    for page in summary["page_results"]:
        result_path = run_dir / page["run_folder"] / "result.json"
        if not result_path.is_file():
            continue
        result = _load_json(result_path)
        scored = result.get("scored") or {}
        fields = scored.get("fields", [])
        # Keyed-only, matching exactly what score_records() scored (core_pipeline.py
        # calls score_records(keyed_checked, answer_key) -- the open call's records are
        # never part of that grouping). Grouping by relation over the full records list
        # here instead would let an open-call fact that happens to share a keyed field's
        # relation name force a correctly, uniquely keyed-scored field into "ambiguous",
        # or substitute the open record's verification state for the keyed one's --
        # a second, disagreeing notion of "matches this field" that the module's own
        # docstring says to avoid. Confirmed against both real runs: every field this
        # mis-grouping affected already had exact == "pass" from its lone keyed record.
        records_by_relation: dict[str, list[dict]] = {}
        for record in result.get("records", []):
            if record.get("source_call") == "open":
                open_fact_count += 1
            else:
                records_by_relation.setdefault(record["relation"], []).append(record)
        for field_entry in fields:
            cell = _classify_keyed_field(field_entry, records_by_relation)
            cells[cell] += 1
            total_keyed_fields += 1
            is_populated = field_entry.get("expected") is not None
            if is_populated:
                populated_keyed_fields += 1
                populated_correct += field_entry.get("exact") == "pass"
                populated_tp += cell == "correct_and_verified"
                populated_verified += cell in ("correct_and_verified", "incorrect_and_verified")
            else:
                null_expected_keyed_fields += 1
                null_correct += field_entry.get("exact") == "pass"

    tp = cells["correct_and_verified"]
    fn_v = cells["correct_and_not_verified"]
    fp_v = cells["incorrect_and_verified"]
    tn_v = cells["incorrect_and_not_verified"]
    determinate = tp + fn_v + fp_v + tn_v
    reconciled = determinate + cells["omitted"] + cells["ambiguous"] == total_keyed_fields

    return {
        "total_keyed_fields": total_keyed_fields,
        "populated_keyed_fields": populated_keyed_fields,
        "null_expected_keyed_fields": null_expected_keyed_fields,
        "cells": cells,
        "excluded_from_main_cells": {
            "omitted": cells["omitted"], "ambiguous": cells["ambiguous"],
            "reason": "omitted = no matching record at all (field never extracted); "
                      "ambiguous = more than one record claimed this field name, so no "
                      "single value can be judged correct or wrong without guessing "
                      "which one the model meant. The 4 rates derived only from the main "
                      "cells (verified_precision, verified_error_rate, "
                      "false_acceptance_rate, error_interception_rate) are therefore "
                      "conditional on classifiable extraction outputs only -- they do not "
                      "represent omitted or ambiguous fields, which are real extraction "
                      "failures counted in excluded_from_main_cells, not folded into "
                      "these rates' denominators and not implied to be covered by them.",
        },
        "reconciles_with_keyed_denominator": reconciled,
        "open_facts_unscored": open_fact_count,
        "metric_denominators": {
            "raw_accuracy": "(correct_and_verified + correct_and_not_verified) / "
                            "total_keyed_fields -- includes omitted and ambiguous fields "
                            "as failures; this is the only one of the 8 rates computed "
                            "over every keyed field, not just the classifiable ones.",
            "verified_precision": "correct_and_verified / (correct_and_verified + "
                                  "incorrect_and_verified) -- of fields this run actually "
                                  "verified; conditional on verified+classifiable fields "
                                  "existing, null if none were verified.",
            "verified_error_rate": "incorrect_and_verified / (correct_and_verified + "
                                   "incorrect_and_verified) -- same denominator as "
                                   "verified_precision.",
            "false_acceptance_rate": "incorrect_and_verified / (incorrect_and_verified + "
                                     "incorrect_and_not_verified) -- of classifiable "
                                     "incorrect fields only; null if there were none.",
            "error_interception_rate": "incorrect_and_not_verified / "
                                       "(incorrect_and_verified + "
                                       "incorrect_and_not_verified) -- same denominator "
                                       "as false_acceptance_rate.",
            "correct_output_withholding_rate": "correct_and_not_verified / "
                                               "(correct_and_verified + "
                                               "correct_and_not_verified) -- of "
                                               "classifiable correct fields only.",
            "verification_coverage": "(correct_and_verified + incorrect_and_verified) / "
                                     "total_keyed_fields.",
            "correct_verified_yield": "correct_and_verified / total_keyed_fields -- see "
                                      "correct_verified_yield_ceiling; a null-expected "
                                      "field can never contribute to the numerator.",
            "populated_field_accuracy": "raw-exact-pass populated fields / "
                                        "populated_keyed_fields -- extraction correctness "
                                        "only, not verification; null if there are none.",
            "abstention_accuracy": "raw-exact-pass null-expected fields / "
                                   "null_expected_keyed_fields -- correctly-withheld "
                                   "nulls only; null if there are none.",
            "populated_verification_coverage": "(correct_and_verified + "
                                               "incorrect_and_verified), populated fields "
                                               "only / populated_keyed_fields -- same cells "
                                               "as verification_coverage, with null-expected "
                                               "fields removed from the denominator, not "
                                               "just absent from the numerator.",
            "populated_correct_verified_yield": "correct_and_verified, populated fields "
                                                "only / populated_keyed_fields -- what this "
                                                "run actually reached against the "
                                                "correct_verified_yield_ceiling.",
        },
        "raw_accuracy": _rate(tp + fn_v, total_keyed_fields),
        "verified_precision": _rate(tp, tp + fp_v),
        "verified_error_rate": _rate(fp_v, tp + fp_v),
        "false_acceptance_rate": _rate(fp_v, fp_v + tn_v),
        "error_interception_rate": _rate(tn_v, fp_v + tn_v),
        "correct_output_withholding_rate": _rate(fn_v, tp + fn_v),
        "verification_coverage": _rate(tp + fp_v, total_keyed_fields),
        "correct_verified_yield": _rate(tp, total_keyed_fields),
        "correct_verified_yield_ceiling": _rate(populated_keyed_fields, total_keyed_fields),
        # Raw-exact accuracy split by populated vs. null-expected -- the same split
        # score_records() already reports per page (populated_field_accuracy /
        # abstention_accuracy), aggregated here across the whole run. Distinct from
        # the four cells above: these are extraction correctness only, not verified.
        "populated_field_accuracy": _rate(populated_correct, populated_keyed_fields),
        "abstention_accuracy": _rate(null_correct, null_expected_keyed_fields),
        # Same two rates as verification_coverage / correct_verified_yield, but with
        # null-expected fields removed from the denominator entirely (not just
        # excluded from the numerator) -- the ceiling above shows the best this run
        # could structurally reach; these show what it actually reached on the
        # fields that could reach it.
        "populated_verification_coverage": _rate(populated_verified, populated_keyed_fields),
        "populated_correct_verified_yield": _rate(populated_tp, populated_keyed_fields),
    }


def build_measurement_report(run_dir: Path, root: Path = ROOT) -> dict:
    """Rehearse the Step H report (MASTER_PLAN.md) against one saved run's replies."""
    run_dir = Path(run_dir)
    manifest = _load_json(run_dir / "manifest.json")
    summary = _load_json(run_dir / "summary.json")
    document_types = _document_types(root, manifest["environment"])

    buckets: dict[tuple[str, str], dict] = {}
    misses_by_kind: dict[str, int] = {}
    latencies: list[float] = []
    cost_by_doc: dict[str, float] = {}
    all_verified_count = 0       # every verified record, keyed or open
    keyed_verified_count = 0     # verified AND matched to a scored/keyed field
    correct_verified_count = 0   # verified AND exact == pass
    pages_with_incomplete_calls = 0

    def bucket(doc_type: str, field_type: str) -> dict:
        return buckets.setdefault((doc_type, field_type), {
            "fields_scored": 0, "value_pass": 0, "verified_pass": 0,
        })

    for page in summary["page_results"]:
        doc_id = page["doc_id"]
        doc_type = document_types.get(doc_id, "unknown")
        cost_by_doc[doc_id] = cost_by_doc.get(doc_id, 0.0) + (
            page.get("reference_cost_usd_estimate") or 0.0)
        if page.get("latency_seconds") is not None:
            latencies.append(page["latency_seconds"])
        call_status = page.get("call_status") or {}
        if not all((call_status.get(call) or {}).get("complete", True)
                   for call in ("keyed", "open")):
            pages_with_incomplete_calls += 1

        result_path = run_dir / page["run_folder"] / "result.json"
        if not result_path.is_file():
            continue
        result = _load_json(result_path)
        scored = result.get("scored") or {}
        exact_by_field = {item["field"]: item["exact"] for item in scored.get("fields", [])}
        # Same keyed-only grouping as build_confusion_matrix, for the same reason: an
        # open-call fact sharing a keyed field's relation name must not make that keyed
        # record look non-unique, or a correctly keyed-verified field is undercounted.
        keyed_by_relation: dict[str, list[dict]] = {}
        for record in result.get("records", []):
            if record.get("source_call") != "open":
                keyed_by_relation.setdefault(record["relation"], []).append(record)
            if record["state"] == "verified":
                all_verified_count += 1
                matched_field = exact_by_field.get(record["relation"])
                if (record.get("source_call") != "open" and matched_field is not None
                        and len(keyed_by_relation[record["relation"]]) == 1):
                    keyed_verified_count += 1
                    if matched_field == "pass":
                        correct_verified_count += 1
            else:
                kind = _non_verified_kind(record)
                misses_by_kind[kind] = misses_by_kind.get(kind, 0) + 1

        field_types = _field_types(root, doc_id, manifest["environment"])
        for field_name, field_type in field_types.items():
            if field_name not in exact_by_field:
                continue  # not keyed on this page
            slot = bucket(doc_type, field_type)
            slot["fields_scored"] += 1
            slot["value_pass"] += exact_by_field[field_name] == "pass"
            matches = keyed_by_relation.get(field_name, [])
            if matches and matches[0]["state"] == "verified":
                slot["verified_pass"] += 1

    by_bucket = []
    for (doc_type, field_type), slot in sorted(buckets.items()):
        n = slot["fields_scored"]
        by_bucket.append({
            "document_type": doc_type, "field_type": field_type, "fields_scored": n,
            "value_accuracy": _rate(slot["value_pass"], n),
            "verified_rate": _rate(slot["verified_pass"], n),
        })

    total_cost = round(sum(cost_by_doc.values()), 8)

    def cost_per(count: int) -> float | None:
        return round(total_cost / count, 8) if count else None

    cost = {
        "total_cost_usd_estimate": total_cost,
        "cost_per_verified_fact_including_open_usd": cost_per(all_verified_count),
        "cost_per_keyed_verified_field_usd": cost_per(keyed_verified_count),
        "cost_per_correct_keyed_verified_field_usd": cost_per(correct_verified_count),
        "denominators": {
            "verified_facts_including_open": all_verified_count,
            "keyed_verified_fields": keyed_verified_count,
            "correct_keyed_verified_fields": correct_verified_count,
        },
        "label": "hosted token-rate reference estimate, not confirmed billed cost",
        "pages_with_an_incomplete_call": pages_with_incomplete_calls,
        "incomplete_call_disclosure": (
            "A call with call_status.complete == False contributes no usage data and "
            "so no cost to this estimate for that call -- it is excluded, not free. "
            f"{pages_with_incomplete_calls} of {summary['pages']} pages here had at "
            "least one incomplete call." if pages_with_incomplete_calls else
            "No incomplete calls in this run; every page's full keyed and open call "
            "usage is reflected above."),
    }

    latency = None
    if latencies:
        latency = {
            "count": len(latencies),
            "typical_seconds": round(statistics.median(latencies), 3),
            "worst_seconds": round(max(latencies), 3),
            "range_seconds": [round(min(latencies), 3), round(max(latencies), 3)],
        }

    confusion = build_confusion_matrix(summary, run_dir)

    return {
        "run_id": manifest["run_id"],
        "code_version": manifest["code_version"],
        "key_version_covered": {entry["doc_id"]: entry["answer_key_sha256"]
                                 for entry in manifest["documents"]},
        "run_complete": summary.get("complete"),
        "documents": summary["documents"],
        "documents_total": summary.get("documents_total"),
        "pages": summary["pages"],
        "fields_scored_total": summary.get("fields_scored_total"),
        "expected_fields_total": summary.get("expected_fields_total"),
        "run_failures": summary.get("failures") or [],
        "by_document_and_field_type": by_bucket,
        "misses_by_kind": misses_by_kind,
        "cost": cost,
        "latency": latency,
        "confusion_matrix": confusion,
        "known_gap": "Evidence presence and Evidence support (BUILD_BRIEF_v2.md section 3) "
                      "are not reported as separate rates here. check_layer, the field that "
                      "would distinguish them, is only set by _with_state/_verified in "
                      "policy.py and one line in core_pipeline.py; most non-verified records "
                      "are built on other paths that leave it at its unset default of None, "
                      "which is indistinguishable from \"passed\". Only Value (exact match) "
                      "and Verified (state == verified) are reported per-bucket below; "
                      "misses_by_kind uses state/stage/evidence_support instead, which are "
                      "populated on every path.",
    }


def render_measurement_report(report: dict) -> str:
    lines = ["# Measurement report (Step H)", ""]
    if report["run_complete"] is False:
        lines += ["## INCOMPLETE RUN -- do not present this as a full benchmark", ""]
    lines += [
        f"Run: {report['run_id']}; code version: {report['code_version']}.",
        f"Documents: {report['documents']} of {report['documents_total']}; "
        f"pages: {report['pages']}; keyed fields scored: {report['fields_scored_total']} "
        f"of {report['expected_fields_total']} expected.",
        f"Answer-key coverage: {len(report['key_version_covered'])} documents, "
        "one SHA-256 per document (see key_version_covered).",
        f"Known gap: {report['known_gap']}",
    ]
    if report["run_failures"]:
        lines += ["", "## Run failures (fields from these are excluded above, not hidden)", ""]
        lines += [f"- {json.dumps(item, ensure_ascii=False)}" for item in report["run_failures"]]
    lines += ["", "## Value and Verified, by document type and field type", "",
             "| Document type | Field type | Fields scored | Value | Verified |",
             "| --- | --- | ---: | ---: | ---: |"]
    for row in report["by_document_and_field_type"]:
        lines.append(
            f"| {row['document_type']} | {row['field_type']} | {row['fields_scored']} | "
            f"{row['value_accuracy']}% | {row['verified_rate']}% |")
    lines += ["", "## Misses by kind (state:stage:evidence_support)", ""]
    if report["misses_by_kind"]:
        for kind, count in sorted(report["misses_by_kind"].items()):
            lines.append(f"- {kind}: {count}")
    else:
        lines.append("- none")

    cm = report["confusion_matrix"]
    lines += ["", "## Raw-versus-verified confusion matrix (keyed fields only)", "",
             f"Total keyed fields: {cm['total_keyed_fields']} "
             f"({cm['populated_keyed_fields']} populated-expected, "
             f"{cm['null_expected_keyed_fields']} null-expected); reconciles exactly "
             f"with the four cells plus omitted/ambiguous: "
             f"{cm['reconciles_with_keyed_denominator']}.",
             f"Open (unscored) facts, reported separately: {cm['open_facts_unscored']}.",
             f"Excluded-from-main-cells note: {cm['excluded_from_main_cells']['reason']}",
             "", "| Cell | Count |", "| --- | ---: |"]
    for name, count in cm["cells"].items():
        lines.append(f"| {name} | {count} |")
    lines += ["", f"- Raw accuracy: {cm['raw_accuracy']}% "
                   f"({cm['metric_denominators']['raw_accuracy']})",
             f"- Verified precision: {cm['verified_precision']}% "
             f"({cm['metric_denominators']['verified_precision']})",
             f"- Verified error rate: {cm['verified_error_rate']}% "
             f"({cm['metric_denominators']['verified_error_rate']})",
             f"- False acceptance rate: {cm['false_acceptance_rate']}% "
             f"({cm['metric_denominators']['false_acceptance_rate']})",
             f"- Error interception rate: {cm['error_interception_rate']}% "
             f"({cm['metric_denominators']['error_interception_rate']})",
             f"- Correct-output withholding rate: {cm['correct_output_withholding_rate']}% "
             f"({cm['metric_denominators']['correct_output_withholding_rate']})",
             f"- Verification coverage: {cm['verification_coverage']}% "
             f"({cm['metric_denominators']['verification_coverage']})",
             f"- Correct verified yield: {cm['correct_verified_yield']}% "
             f"(ceiling given null-expected fields: {cm['correct_verified_yield_ceiling']}%; "
             f"{cm['metric_denominators']['correct_verified_yield']})"]

    cost = report["cost"]
    lines += ["", "## Cost (" + cost["label"] + ")", "",
             f"- Total: ${cost['total_cost_usd_estimate']}",
             f"- Per verified fact, including open: ${cost['cost_per_verified_fact_including_open_usd']} "
             f"(n={cost['denominators']['verified_facts_including_open']})",
             f"- Per keyed verified field: ${cost['cost_per_keyed_verified_field_usd']} "
             f"(n={cost['denominators']['keyed_verified_fields']})",
             f"- Per correct keyed verified field: ${cost['cost_per_correct_keyed_verified_field_usd']} "
             f"(n={cost['denominators']['correct_keyed_verified_fields']})",
             f"- {cost['incomplete_call_disclosure']}"]
    if report["latency"]:
        lat = report["latency"]
        lines.append(f"- Latency: typical {lat['typical_seconds']}s, worst "
                     f"{lat['worst_seconds']}s, range {lat['range_seconds']}, "
                     f"count {lat['count']}")
    else:
        lines.append("- Latency: no timed pages in this run")
    return "\n".join(lines) + "\n"
