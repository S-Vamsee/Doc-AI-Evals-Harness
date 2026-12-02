"""Study analysis: does the evidence check tell which answer to trust when answers change?

Reads finished development or held-back runs and reports the measures written in the study
protocol before any data was collected: change rate, provider change rate, error rate when
verified and when not, lucky-correct rate, tiebreak accuracy, automation rate, and cost per
correct verified field. Every rate comes with its count and a 95% range (Wilson).

Usage:
  python scripts/analyze_study.py RUN_DIR [RUN_DIR ...] [--out FOLDER]
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from itertools import combinations
import json
from math import sqrt
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    """95% range for a proportion k/n; None when there is nothing to measure."""
    if n == 0:
        return None
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, centre - half), min(1.0, centre + half)


def rate(k: int, n: int) -> dict:
    span = wilson(k, n)
    return {"k": k, "n": n, "rate": None if n == 0 else k / n,
            "low": None if span is None else span[0], "high": None if span is None else span[1]}


def load_observations(run_dirs: list[Path]) -> tuple[list[dict], dict]:
    """One row per scored field per run; plus per-run facts (provider, cost, pages)."""
    rows, runs = [], {}
    types = {}
    for run_dir in run_dirs:
        run = run_dir.name
        pages = sorted(run_dir.glob("pages/*/*/result.json"))
        pins, cost, incomplete = set(), 0.0, 0
        for path in pages:
            result = json.loads(path.read_text(encoding="utf-8"))
            manifest_path = path.with_name("manifest.json")
            manifest = (json.loads(manifest_path.read_text(encoding="utf-8"))
                        if manifest_path.is_file() else {})
            pins.add(manifest.get("provider_pin") or "unpinned")
            cost += result.get("provider_cost_usd") or 0.0
            incomplete += not result.get("complete")
            doc = result["doc_id"]
            if doc not in types:
                truth = json.loads((ROOT / "data" / "ground_truth" / f"{doc}.json")
                                   .read_text(encoding="utf-8"))
                types[doc] = {f["field"]: f.get("type", "free_text") for f in truth["fields"]}
            records = {r["relation"]: r for r in result.get("records", [])
                       if r.get("source_call") == "keyed"}
            for field in (result.get("scored") or {}).get("fields", []):
                record = records.get(field["field"]) or {}
                rows.append({
                    "run": run, "doc": doc, "field": field["field"],
                    "type": types[doc].get(field["field"], "free_text"),
                    "value": None if field.get("extracted") is None else str(field["extracted"]),
                    "expected_null": field.get("expected") is None,
                    "correct": field.get("exact") == "pass",
                    "verified": field.get("evidence_state") == "verified",
                    "kind": record.get("evidence_kind"),
                    "failed": field.get("answer_status") == "extraction_failure",
                })
        runs[run] = {"provider": "/".join(sorted(pins)), "cost": cost, "pages": len(pages),
                     "incomplete_pages": incomplete}
    for row in rows:
        row["provider"] = runs[row["run"]]["provider"]
    return rows, runs


def change_rate(rows: list[dict]) -> dict:
    """Pairs of runs (same provider, same field) whose values differ, by field type."""
    groups = defaultdict(list)
    for row in rows:
        groups[(row["provider"], row["doc"], row["field"], row["type"])].append(row["value"])
    by_type, total = defaultdict(lambda: [0, 0]), [0, 0]
    for (_p, _d, _f, kind), values in groups.items():
        for a, b in combinations(values, 2):
            for bucket in (by_type[kind], total):
                bucket[0] += a != b
                bucket[1] += 1
    return {"all": rate(*total), "by_type": {k: rate(*v) for k, v in sorted(by_type.items())}}


def provider_change_rate(rows: list[dict]) -> dict:
    """Pairs of providers whose most common value for a field differs."""
    modal = defaultdict(dict)
    groups = defaultdict(list)
    for row in rows:
        groups[(row["doc"], row["field"], row["provider"])].append(row["value"])
    for (doc, field, provider), values in groups.items():
        modal[(doc, field)][provider] = Counter(values).most_common(1)[0][0]
    differ = pairs = 0
    for by_provider in modal.values():
        for a, b in combinations(sorted(by_provider), 2):
            differ += by_provider[a] != by_provider[b]
            pairs += 1
    return rate(differ, pairs)


def _pick(rows: list[dict], how: str) -> dict:
    values = [row["value"] for row in rows]
    if how == "first":
        chosen = rows[0]["value"]
    elif how == "majority":
        chosen = Counter(values).most_common(1)[0][0]
    else:  # verified: the most common verified value, else the majority
        verified = [row["value"] for row in rows if row["verified"]]
        chosen = (Counter(verified).most_common(1)[0][0] if verified
                  else Counter(values).most_common(1)[0][0])
    return next(row for row in rows if row["value"] == chosen)


def tiebreak(rows: list[dict], scope: str) -> dict:
    """On fields where runs disagree, how often each way of choosing gives the right value."""
    groups = defaultdict(list)
    for row in sorted(rows, key=lambda r: r["run"]):
        key = (row["doc"], row["field"]) + ((row["provider"],) if scope == "provider" else ())
        groups[key].append(row)
    disagree = [g for g in groups.values() if len({row["value"] for row in g}) > 1]
    return {"disagreeing_fields": len(disagree),
            **{how: rate(sum(_pick(g, how)["correct"] for g in disagree), len(disagree))
               for how in ("verified", "majority", "first")}}


def by_field(rows: list[dict]) -> dict:
    """Wrong fields out of distinct document fields: repeats of one field are not new evidence.

    A field counts as wrong if any of its repeats in this group was wrong.
    """
    groups = defaultdict(list)
    for row in rows:
        groups[(row["doc"], row["field"])].append(row["correct"])
    return rate(sum(not all(values) for values in groups.values()), len(groups))


def analyse(rows: list[dict], runs: dict) -> dict:
    """Failed calls (refused, busy, broken reply) are counted on their own and kept out of
    every answer-quality measure, so an outage can never look like a wrong answer."""
    all_rows, rows = rows, [r for r in rows if not r.get("failed")]
    answered = [r for r in rows if r["value"] is not None]
    verified = [r for r in answered if r["verified"]]
    unverified = [r for r in answered if not r["verified"]]
    correct_answered = [r for r in answered if r["correct"]]
    correct_verified = sum(r["correct"] for r in verified)
    cost = sum(info["cost"] for info in runs.values())
    providers = sorted({info["provider"] for info in runs.values()})
    per_provider = {}
    for provider in providers:
        mine = [r for r in rows if r["provider"] == provider]
        everything = [r for r in all_rows if r["provider"] == provider]
        ans = [r for r in mine if r["value"] is not None]
        ver = [r for r in ans if r["verified"]]
        per_provider[provider] = {
            "runs": sum(info["provider"] == provider for info in runs.values()),
            "failed_calls": rate(sum(bool(r.get("failed")) for r in everything), len(everything)),
            "value_correct": rate(sum(r["correct"] for r in mine), len(mine)),
            "verified": rate(len(ver), len(mine)),
            "verified_but_wrong": sum(not r["correct"] for r in ver),
            "error_when_verified": rate(sum(not r["correct"] for r in ver), len(ver)),
            "error_when_not_verified": rate(sum(not r["correct"] for r in ans if not r["verified"]),
                                            sum(not r["verified"] for r in ans)),
            "incomplete_pages": sum(info["incomplete_pages"] for info in runs.values()
                                    if info["provider"] == provider),
            "cost_usd": sum(info["cost"] for info in runs.values() if info["provider"] == provider),
        }
    kinds = defaultdict(lambda: [0, 0])
    for r in verified:
        kinds[r["kind"] or "unknown"][0] += not r["correct"]
        kinds[r["kind"] or "unknown"][1] += 1
    return {
        "runs": len(runs), "observations": len(rows),
        "failed_calls": rate(sum(bool(r.get("failed")) for r in all_rows), len(all_rows)),
        "providers": per_provider,
        "change_rate": change_rate(rows),
        "provider_change_rate": provider_change_rate(rows),
        "fields_wrong_when_verified": by_field(verified),
        "fields_wrong_when_not_verified": by_field(unverified),
        "error_when_verified": rate(sum(not r["correct"] for r in verified), len(verified)),
        "error_when_not_verified": rate(sum(not r["correct"] for r in unverified), len(unverified)),
        "lucky_correct": rate(sum(not r["verified"] for r in correct_answered),
                              len(correct_answered)),
        "automation": rate(len(verified), len(answered)),
        "error_by_evidence_kind": {k: rate(*v) for k, v in sorted(kinds.items())},
        "tiebreak_within_provider": tiebreak(rows, "provider"),
        "tiebreak_across_providers": tiebreak(rows, "all"),
        "cost_usd": cost,
        "cost_per_correct_verified_field": None if not correct_verified else cost / correct_verified,
    }


def _pct(item: dict) -> str:
    if item["rate"] is None:
        return f"{item['k']}/{item['n']}"
    return (f"{item['k']}/{item['n']} = {100 * item['rate']:.1f}% "
            f"(95% range {100 * item['low']:.1f}-{100 * item['high']:.1f}%)")


def render(result: dict) -> str:
    lines = [f"# Study analysis: {result['runs']} runs, {result['observations']} field answers", "",
             f"Failed calls, kept out of every measure below: {_pct(result['failed_calls'])}", "",
             "## Per provider", "",
             "| Provider | Runs | Failed calls | Value correct | Verified | Verified but wrong | "
             "Error when verified | Error when not verified | Incomplete pages | Cost |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for name, p in result["providers"].items():
        lines.append(f"| {name} | {p['runs']} | {_pct(p['failed_calls'])} | "
                     f"{_pct(p['value_correct'])} | {_pct(p['verified'])} "
                     f"| {p['verified_but_wrong']} | {_pct(p['error_when_verified'])} | "
                     f"{_pct(p['error_when_not_verified'])} | {p['incomplete_pages']} | "
                     f"${p['cost_usd']:.4f} |")
    lines += ["", "## Measures from the protocol", "",
              f"- Change rate between runs (same provider): {_pct(result['change_rate']['all'])}"]
    for kind, item in result["change_rate"]["by_type"].items():
        lines.append(f"  - {kind}: {_pct(item)}")
    lines += [f"- Provider change rate: {_pct(result['provider_change_rate'])}",
              f"- Distinct fields wrong when verified: "
              f"{_pct(result['fields_wrong_when_verified'])}",
              f"- Distinct fields wrong when not verified: "
              f"{_pct(result['fields_wrong_when_not_verified'])}",
              "- The rates below count every repeat of a field. Repeats are not independent, so "
              "their ranges are too narrow; use the two lines above for conclusions.",
              f"- Error rate when verified: {_pct(result['error_when_verified'])}",
              f"- Error rate when not verified: {_pct(result['error_when_not_verified'])}",
              f"- Lucky-correct rate: {_pct(result['lucky_correct'])}",
              f"- Automation rate (verified share of answers): {_pct(result['automation'])}"]
    for scope in ("within_provider", "across_providers"):
        t = result[f"tiebreak_{scope}"]
        lines.append(f"- Tiebreak {scope.replace('_', ' ')}: {t['disagreeing_fields']} fields "
                     f"disagree; verified pick {_pct(t['verified'])}, majority "
                     f"{_pct(t['majority'])}, first run {_pct(t['first'])}")
    lines.append("- Error rate by evidence kind:")
    for kind, item in result["error_by_evidence_kind"].items():
        lines.append(f"  - {kind}: {_pct(item)}")
    per = result["cost_per_correct_verified_field"]
    lines += [f"- Cost: ${result['cost_usd']:.4f} in all; "
              + (f"${per:.6f} per correct, verified field" if per else "no correct verified field")]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("runs", nargs="+", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    missing = [str(path) for path in args.runs if not path.is_dir()]
    if missing:
        parser.error(f"Run folders not found: {missing}")
    rows, runs = load_observations(args.runs)
    result = analyse(rows, runs)
    report = render(result)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(report)
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "analysis.json").write_text(json.dumps(result, indent=2) + "\n",
                                                encoding="utf-8")
        (args.out / "analysis.md").write_text(report, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
