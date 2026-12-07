"""Judge-free measurement across a dataset of answer-keyed documents.

run_development() (the 20 public development PDFs) and run_heldback() (the 7 frozen
held-back documents) both delegate to _run_dataset(): identical extraction, OCR,
verification, scoring, cost accounting and measurement logic. Only dataset paths,
output namespace, environment-specific safety controls (the freeze gate) and the
spend cap differ, passed in as parameters -- no duplicated pipeline logic.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from datetime import datetime, timezone

import pymupdf

from src.model_config import public_model_label
from src.core_pipeline import (KEYED_PROMPT, LOCAL_TRYOUT_SOURCE, PUBLIC_MODEL_LABEL,
                               SYSTEM_PROMPT, _code_version, run_text_page)
from src.field_definitions import DEFINITIONS_PATH
from src.vision import vision_cache_signature


ROOT = Path(__file__).resolve().parents[1]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_cached_scan(path: Path, baseline_dir: Path) -> dict:
    saved_path = baseline_dir / f"{path.stem}.json"
    if not saved_path.is_file():
        raise FileNotFoundError(f"Saved scan reading is missing for {path.stem}")
    saved = json.loads(saved_path.read_text(encoding="utf-8"))
    signature = vision_cache_signature(path)
    if saved.get("cache_signature") != signature or not saved.get("pages"):
        raise ValueError(f"Saved scan reading is stale for {path.stem}")
    return {"pages": saved["pages"], "cache_signature": signature, "cache_hit": True}


def _run_dataset(*, root: Path, environment: str, selection: str,
                 pdfs: list[Path], truth_dir: Path,
                 doc_metadata: dict[str, dict] | None, require_public_source: bool,
                 max_truth_fields: int | None,
                 output_root: Path, model_request, scan_loader,
                 ocr_baseline_dir: Path, max_cost_usd: float,
                 report_title: str,
                 document_types: dict[str, str] | None = None) -> Path:
    """Shared runner. doc_metadata is the sources.json-style lookup (type/source_url
    per doc_id); None means there is no such lookup (the held-back set), so
    source_url is taken from the ground-truth file itself, or (if that is also
    absent, for a private document) the project's own existing local-tryout
    sentinel keyed by the file's real SHA-256, exactly as tryout.py already uses it
    for private, no-public-URL documents.

    document_types is a separate, reporting-only doc_id -> human-readable type
    lookup (held_back/document_types.json for the held-back set); it is never used
    when doc_metadata is given (dev's sources.json already carries type). Like
    document_type generally, it only reaches the per-page report and the aggregate
    measurement report -- never the model prompt."""
    root = Path(root)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    work = output_root / f"{environment.replace('-', '_')}_runs" / run_id
    work.mkdir(parents=True, exist_ok=False)
    expected_fields_total = 0
    for path in pdfs:
        key_path = truth_dir / f"{path.stem}.json"
        expected_fields_total += len(json.loads(key_path.read_text(encoding="utf-8"))["fields"])
    manifest = {"environment": environment, "run_id": run_id, "selection": selection,
                "model_label": public_model_label(),
                "prompt_sha256": hashlib.sha256(
                    (KEYED_PROMPT + "\n" + SYSTEM_PROMPT + "\n").encode("utf-8") +
                    DEFINITIONS_PATH.read_bytes()).hexdigest(),
                "field_definitions_sha256": hashlib.sha256(
                    DEFINITIONS_PATH.read_bytes()).hexdigest(),
                "code_version": _code_version(), "documents": [], "pages": []}
    rows = []
    failures = []
    total_cost = 0.0
    from run_eval import load_truth

    for pdf_path in pdfs:
        doc_id = pdf_path.stem
        key_path = truth_dir / f"{doc_id}.json"
        try:
            with pymupdf.open(pdf_path) as pdf:
                page_count = len(pdf)
            truth = load_truth(key_path, doc_id, page_count,
                               require_source_url=require_public_source,
                               max_fields=max_truth_fields)
            document_type = (document_types or {}).get(doc_id, "document")
            source_url = truth.get("source_url")
            if doc_metadata is not None:
                source = doc_metadata[doc_id]
                document_type = source.get("type", "document")
                if require_public_source:
                    if truth["source_url"] != source["source_url"] or not truth[
                            "source_url"].startswith("https://"):
                        raise ValueError("Answer key and public source URL disagree")
                source_url = truth["source_url"]
            if not source_url:
                source_url = f"{LOCAL_TRYOUT_SOURCE}{_sha(pdf_path)[:12]}"
            pages_to_run = sorted({field["page"] for field in truth["fields"]})
            manifest["documents"].append({
                "doc_id": doc_id, "source_url": source_url,
                "pdf_sha256": _sha(pdf_path), "answer_key_sha256": _sha(key_path),
                "keyed_pages": pages_to_run,
            })
            cached = None
            for page_number in pages_to_run:
                with pymupdf.open(pdf_path) as pdf:
                    has_text = len(pdf[page_number - 1].get_text(sort=True).strip()) >= 40
                override = None
                signature = None
                if not has_text:
                    if cached is None:
                        cached = scan_loader(pdf_path, ocr_baseline_dir)
                        cache_copy = output_root / "ocr" / f"{doc_id}.json"
                        cache_copy.parent.mkdir(parents=True, exist_ok=True)
                        _write(cache_copy, cached)
                    override = cached["pages"][page_number - 1]
                    signature = cached["cache_signature"]
                key = {field["field"]: {name: value for name, value in field.items()
                                         if name not in {"field", "page"}}
                       for field in truth["fields"] if field["page"] == page_number}
                page_work = run_text_page(
                    doc_id, pdf_path, page_number, source_url,
                    answer_key=key, document_type=document_type,
                    output_root=work / "pages", model_request=model_request,
                    page_text_override=override, ocr_cache_signature=signature,
                )
                result = json.loads((page_work / "result.json").read_text(encoding="utf-8"))
                if not result["complete"]:
                    failures.append({"doc_id": doc_id, "page": page_number,
                                     "failure": result["failures"][0]})
                page_manifest = page_work / "manifest.json"
                if page_manifest.is_file():
                    manifest["pages"].append({
                        "doc_id": doc_id, "page": page_number,
                        "manifest": str(page_manifest.relative_to(work)),
                        "prompt_sha256": json.loads(page_manifest.read_text(
                            encoding="utf-8"))["prompt_sha256"],
                    })
                row = {"doc_id": doc_id, "page": page_number,
                       "source_mode": result.get("source_mode", "unknown"),
                       "complete": result["complete"],
                       "call_status": result.get("call_status"),
                       "open_overlap_count": len(result.get("open_overlaps", [])),
                       "open_fact_count": sum(record.get("source_call") == "open"
                                              for record in result.get("records", [])),
                       "counts": result.get("counts"),
                       "scored_fields": (result.get("scored") or {}).get("scored"),
                       "exact_passed": (result.get("scored") or {}).get("exact_passed"),
                       "judge_scoring_enabled": False,
                       "reference_cost_usd_estimate": result.get(
                           "reference_cost_usd_estimate", 0.0),
                       "latency_seconds": result.get("latency_seconds"),
                       "run_folder": str(page_work.relative_to(work))}
                rows.append(row)
                total_cost += row["reference_cost_usd_estimate"] or 0.0
                print(f"{doc_id} page {page_number}: " + (
                    "complete" if result["complete"] else "incomplete"), flush=True)
                refused = result.get("refused_status")
                if refused is not None:
                    failures.append({"stage": "account", "reason":
                                     f"The model service refused this account (code {refused}); "
                                     "the rest of the run was not attempted"})
                    break
                if total_cost > max_cost_usd:
                    failures.append({"stage": "spend_limit", "reason":
                                     "Running hosted estimate exceeded the owner limit"})
                    break
            if total_cost > max_cost_usd or any(item.get("stage") == "account"
                                                for item in failures):
                break
        except Exception as exc:
            failures.append({"doc_id": doc_id, "stage": "input_or_ocr",
                             "reason": f"{type(exc).__name__}: {exc}"})
            print(f"{doc_id}: incomplete at input_or_ocr", flush=True)
    summary = {"complete": not failures and len(manifest["documents"]) == len(pdfs),
               "documents": len(manifest["documents"]), "documents_total": len(pdfs),
               "pages": len(rows),
               "fields_scored_total": sum((row["scored_fields"] or 0) for row in rows),
               "expected_fields_total": expected_fields_total,
               "judge_calls": 0, "page_results": rows, "failures": failures,
               "reference_cost_usd_estimate": round(total_cost, 8)}
    _write(work / "manifest.json", manifest)
    _write(work / "summary.json", summary)
    lines = [f"# {report_title}", ""]
    if not summary["complete"]:
        lines.append("## INCOMPLETE RUN -- do not present this as a full benchmark")
        lines.append("")
    lines += [f"Run: {run_id}; environment: {environment}; "
             f"model label: {public_model_label()}; judge calls: 0.",
             f"Documents attempted: {summary['documents']} of {summary['documents_total']}; "
             f"keyed fields scored: {summary['fields_scored_total']} of "
             f"{summary['expected_fields_total']} expected; "
             f"keyed pages: {summary['pages']}; complete: {summary['complete']}.",
             f"Hosted token-rate reference estimate: ${total_cost:.6f}; billed cost unverified.",
             "", "| Document | Page | Source | Keyed call | Open call | Open facts (experimental) | Open overlaps | Facts | Verified | Uncertain | Failed | Exact |",
             "| --- | ---: | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for row in rows:
        counts = row["counts"] or {}
        exact = f"{row['exact_passed']}/{row['scored_fields']}" if row[
            "scored_fields"] is not None else "unscored"
        lines.append(f"| {row['doc_id']} | {row['page']} | {row['source_mode']} | "
                     f"{'complete' if (row['call_status'] or {}).get('keyed', {}).get('complete') else 'incomplete'} | "
                     f"{'complete' if (row['call_status'] or {}).get('open', {}).get('complete') else 'incomplete'} | "
                     f"{row['open_fact_count']} | "
                     f"{row['open_overlap_count']} | "
                     f"{counts.get('facts_in', 0)} | {counts.get('verified', 0)} | "
                     f"{counts.get('uncertain', 0)} | {counts.get('failed', 0)} | {exact} |")
    if failures:
        lines.extend(["", "## Failures", ""])
        lines.extend(f"- {json.dumps(item, ensure_ascii=False)}" for item in failures)
    (work / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return work


def run_development(*, root: Path = ROOT, output_root: Path | None = None,
                    model_request=None, scan_loader=load_cached_scan,
                    max_cost_usd: float = 1.0,
                    text_only: bool = False) -> Path:
    """Run every answer-key page of the 20 public development PDFs; a one-reader
    scan stays uncertain. Unchanged signature and behavior from before the
    held-back path existed."""
    root = Path(root)
    if output_root is None:
        output_root = Path(os.getenv("HARNESS_RESULTS_DIR",
                                         str(root / "results" / "environments" / "live-dev")))
    output_root = Path(output_root)
    sources = {entry["doc_id"]: entry for entry in json.loads(
        (root / "data" / "sources.json").read_text(encoding="utf-8"))}
    pdfs = sorted((root / "data" / "pdfs").glob("*.pdf"))
    truth_dir = root / "data" / "ground_truth"
    if text_only:
        selected = []
        for path in pdfs:
            key_path = truth_dir / f"{path.stem}.json"
            fields = json.loads(key_path.read_text(encoding="utf-8"))["fields"]
            keyed_pages = sorted({field["page"] for field in fields})
            with pymupdf.open(path) as pdf:
                if all(len(pdf[number - 1].get_text(sort=True).strip()) >= 40
                       for number in keyed_pages):
                    selected.append(path)
        pdfs = selected
    return _run_dataset(
        root=root, environment="live-dev",
        selection="text_only" if text_only else "all_public_documents",
        pdfs=pdfs, truth_dir=truth_dir, doc_metadata=sources,
        require_public_source=True, max_truth_fields=8,
        output_root=output_root, model_request=model_request, scan_loader=scan_loader,
        ocr_baseline_dir=root / "results" / "ocr", max_cost_usd=max_cost_usd,
        report_title="Development run")


def run_heldback(*, root: Path = ROOT, output_root: Path | None = None,
                 model_request=None, scan_loader=load_cached_scan,
                 max_cost_usd: float = 0.25) -> Path:
    """Run every keyed page of the 7 frozen held-back documents, after validating
    the freeze at this exact call -- not only at the scripts/environments.py CLI
    boundary, so a direct call bypassing that CLI is still gated. Builds its page
    list strictly from FREEZE_MANIFEST.json's own document list, never a folder
    glob, so a stray file dropped into data/held_back/ cannot be picked up."""
    from scripts.environments import frozen_heldback

    root = Path(root)
    manifest_record = frozen_heldback(root)
    held_back_root = root / "data" / "held_back"
    pdfs = [held_back_root / entry["pdf"] for entry in manifest_record["documents"]]
    if output_root is None:
        output_root = Path(os.getenv("HARNESS_RESULTS_DIR",
                                         str(root / "results" / "environments" / "live-heldback")))
    output_root = Path(output_root)
    types_path = held_back_root / "document_types.json"
    document_types = ({entry["doc_id"]: entry["type"]
                       for entry in json.loads(types_path.read_text(encoding="utf-8"))}
                      if types_path.is_file() else None)
    return _run_dataset(
        root=root, environment="live-heldback", selection="frozen_held_back_set",
        pdfs=pdfs, truth_dir=held_back_root / "ground_truth", doc_metadata=None,
        require_public_source=False, max_truth_fields=None,
        output_root=output_root, model_request=model_request, scan_loader=scan_loader,
        ocr_baseline_dir=root / "results" / "ocr", max_cost_usd=max_cost_usd,
        report_title="Held-back run", document_types=document_types)


def compare_development_runs(old: Path, new: Path) -> dict:
    """Compare keyed fields only after checking all fixed inputs and code."""
    old, new = Path(old), Path(new)
    left = json.loads((old / "manifest.json").read_text(encoding="utf-8"))
    right = json.loads((new / "manifest.json").read_text(encoding="utf-8"))

    def identity(manifest: dict) -> dict:
        return {"code_version": manifest["code_version"],
                "prompt_sha256": manifest["prompt_sha256"],
                "documents": manifest["documents"],
                "pages": [{"doc_id": item["doc_id"], "page": item["page"],
                           "prompt_sha256": item["prompt_sha256"]}
                          for item in manifest["pages"]]}

    if identity(left) != identity(right):
        raise ValueError("Development comparison needs identical inputs, prompts, and code")

    def fields(folder: Path) -> tuple[dict, dict]:
        summary = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
        if not summary["complete"]:
            raise ValueError("Development comparison needs two complete runs")
        found = {}
        for page in summary["page_results"]:
            result = json.loads((folder / page["run_folder"] / "result.json").read_text(
                encoding="utf-8"))
            for item in result["scored"]["fields"]:
                found[(page["doc_id"], page["page"], item["field"])] = item
        return found, summary

    before, old_summary = fields(old)
    after, new_summary = fields(new)
    if before.keys() != after.keys():
        raise ValueError("Development comparison needs the same keyed fields")
    counts = {"better": 0, "worse": 0, "unchanged": 0, "changed_no_flip": 0}
    changes = []
    for doc_id, page, field in sorted(before):
        prior, current = before[(doc_id, page, field)], after[(doc_id, page, field)]
        if prior["exact"] == current["exact"] and prior["extracted"] == current["extracted"]:
            counts["unchanged"] += 1
            continue
        if prior["exact"] == "fail" and current["exact"] == "pass":
            direction = "better"
        elif prior["exact"] == "pass" and current["exact"] == "fail":
            direction = "worse"
        else:
            direction = "changed_no_flip"
        counts[direction] += 1
        changes.append({"doc_id": doc_id, "page": page, "field": field,
                        "direction": direction, "old_exact": prior["exact"],
                        "new_exact": current["exact"],
                        "old_value": prior["extracted"],
                        "new_value": current["extracted"]})
    def totals(summary: dict) -> dict:
        return {name: sum((page.get("counts") or {}).get(name, 0)
                          for page in summary["page_results"])
                for name in ("facts_in", "verified", "uncertain", "failed", "skipped")}
    return {"identical_inputs": True, "old_run": old.name, "new_run": new.name,
            "keyed_fields": len(before), **counts, "changes": changes,
            "old_counts": totals(old_summary), "new_counts": totals(new_summary)}
