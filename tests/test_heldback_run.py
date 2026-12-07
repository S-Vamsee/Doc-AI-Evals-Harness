"""Day 10 authorization: the held-back execution path (run_heldback()) is tested
only against synthetic documents, a synthetic freeze manifest, and a mocked model.
The real 7 held-back documents are never read through a model in this file --
confirmed by construction, since every test builds its own tiny tmp_path dataset
and never points root at the real repository's data/held_back/.
"""

import hashlib
import json
from pathlib import Path

import pymupdf
import pytest

from src.development_run import run_heldback, run_development
from src.field_definitions import load_field_definitions
from src.measurement import build_measurement_report


FIELD_DEFINITIONS_MD = """# Synthetic approved definitions

## Shared rules for every field

1. Return null when the field value is not printed.
2. Never derive a field value from another value or from an identifier.
3. Copy identifiers and currency markers exactly as printed; add none.
4. Return dates as printed.
5. Leave out specimen or sample markings.

## `doc_a`

- `alpha` — The alpha field printed on the page.
- `bravo` — The bravo field printed on the page.
- `charlie` — The charlie field printed on the page.
- `delta` — The delta field printed on the page; never printed on doc_a, always null.

## `doc_b`

- `echo` — The echo field printed on the page.
- `foxtrot` — The foxtrot field printed on the page.
- `golf` — The golf field printed on the page.
- `hotel` — The hotel field printed on the page.
"""

GT_VALUE_ALPHA = "SYNTH-ALPHA-VALUE-7731"
GT_VALUE_ECHO = "SYNTH-ECHO-VALUE-4420"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _make_pdf(path: Path, text: str) -> None:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text, fontsize=11)
    doc.save(path)
    doc.close()


def _ground_truth_a(source_url) -> dict:
    return {"doc_id": "doc_a", "source_url": source_url, "fields": [
        {"field": "alpha", "value": GT_VALUE_ALPHA, "page": 1, "type": "free_text"},
        {"field": "bravo", "value": "bravo-value", "page": 1, "type": "free_text"},
        {"field": "charlie", "value": "charlie-value", "page": 1, "type": "free_text"},
        {"field": "delta", "value": None, "page": 1, "type": "free_text",
         "note": "never printed on this document"},
    ]}


def _ground_truth_b(source_url) -> dict:
    return {"doc_id": "doc_b", "source_url": source_url, "fields": [
        {"field": "echo", "value": GT_VALUE_ECHO, "page": 1, "type": "free_text"},
        {"field": "foxtrot", "value": "foxtrot-value", "page": 1, "type": "free_text"},
        {"field": "golf", "value": "golf-value", "page": 1, "type": "free_text"},
        {"field": "hotel", "value": "hotel-value", "page": 1, "type": "free_text"},
    ]}


def _build_heldback_fixture(tmp_path: Path, *, doc_a_source_url=None) -> Path:
    """A private, no-public-URL pair of synthetic frozen documents -- the shape of
    the real held-back set, never its content."""
    root = tmp_path
    held_back = root / "data" / "held_back"
    gt_dir = held_back / "ground_truth"
    gt_dir.mkdir(parents=True)

    pdf_a = held_back / "doc_a.pdf"
    pdf_b = held_back / "doc_b.pdf"
    _make_pdf(pdf_a, "Synthetic held-back document A page text, long enough to pass the "
                     "minimum text-layer length check used to skip OCR for this fixture.")
    _make_pdf(pdf_b, "Synthetic held-back document B page text, long enough to pass the "
                     "minimum text-layer length check used to skip OCR for this fixture.")

    gt_a_path = gt_dir / "doc_a.json"
    gt_b_path = gt_dir / "doc_b.json"
    gt_a_path.write_text(json.dumps(_ground_truth_a(doc_a_source_url)), encoding="utf-8")
    gt_b_path.write_text(json.dumps(_ground_truth_b(None)), encoding="utf-8")

    manifest = {"documents": [
        {"pdf": "doc_a.pdf", "pdf_sha256": _sha(pdf_a),
         "ground_truth": "ground_truth/doc_a.json", "ground_truth_sha256": _sha(gt_a_path),
         "expected_field_count": 4},
        {"pdf": "doc_b.pdf", "pdf_sha256": _sha(pdf_b),
         "ground_truth": "ground_truth/doc_b.json", "ground_truth_sha256": _sha(gt_b_path),
         "expected_field_count": 4},
    ], "totals": {"fields": 8, "null_expected_fields": 1}}
    (held_back / "FREEZE_MANIFEST.json").write_text(json.dumps(manifest), encoding="utf-8")
    (held_back / "document_types.json").write_text(json.dumps([
        {"doc_id": "doc_a", "type": "synthetic test document A"},
        {"doc_id": "doc_b", "type": "synthetic test document B"},
    ]), encoding="utf-8")
    return root


def _patch_definitions(monkeypatch, tmp_path: Path) -> callable:
    """The four separate import-time bindings of DEFINITIONS_PATH (field_definitions,
    run_eval, core_pipeline, development_run) each need their own patch -- a plain
    `import x; x.DEFINITIONS_PATH = ...` on only one module leaves the other three
    reading the real, 20-document-only data/field_definitions.md.

    The fixture file itself must live under the real repository ROOT (never under
    data/, and never a real document) because run_eval.py and core_pipeline.py both
    call ``DEFINITIONS_PATH.relative_to(ROOT)`` with their own hard-coded ROOT
    constant (not the ``root=`` argument passed to run_heldback) -- confirmed by a
    ValueError when the fixture was first placed under tmp_path, outside ROOT. A
    tmp_path-rooted fixture is not possible without also patching ROOT in three
    modules, which is a larger and riskier patch than the test needs."""
    import src.field_definitions as field_definitions
    import src.core_pipeline as core_pipeline
    import src.development_run as development_run
    import run_eval

    fixture_dir = field_definitions.DEFINITIONS_PATH.parents[1] / "results" / "_test_fixtures"
    fixture_dir.mkdir(parents=True, exist_ok=True)
    fixture_path = fixture_dir / f"field_definitions_{tmp_path.name}.md"
    fixture_path.write_text(FIELD_DEFINITIONS_MD, encoding="utf-8")
    for module in (field_definitions, run_eval, core_pipeline, development_run):
        monkeypatch.setattr(module, "DEFINITIONS_PATH", fixture_path)
    load_field_definitions.cache_clear()

    def cleanup():
        load_field_definitions.cache_clear()
        fixture_path.unlink(missing_ok=True)

    return cleanup


@pytest.fixture
def heldback_root(tmp_path, monkeypatch):
    root = _build_heldback_fixture(tmp_path)
    cleanup = _patch_definitions(monkeypatch, tmp_path)
    yield root
    cleanup()


def _abstaining_reply(messages):
    if "top-level keys" in messages[0]["content"]:
        user = messages[1]["content"]
        requested = json.loads(user.split("Requested keyed field names: ", 1)[1].split("\n", 1)[0])
        content = json.dumps({"fields": {name: {"value": None, "quote": "",
                                                "kind": "labelled_value", "origin": "extracted"}
                                         for name in requested}})
    else:
        content = '{"facts": []}'
    return {"content": content, "usage": {}, "api_created_at": None, "latency_seconds": 0.0}


def _recording_reply(requests):
    def reply(messages):
        requests.append(messages)
        return _abstaining_reply(messages)
    return reply


def _raise_if_called(messages):
    raise AssertionError("A live or unmocked model call happened during an offline test")


def test_heldback_run_executes_with_synthetic_frozen_data_and_mocked_model(heldback_root, tmp_path):
    run = run_heldback(root=heldback_root, output_root=tmp_path / "out",
                       model_request=_abstaining_reply)
    manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    summary = json.loads((run / "summary.json").read_text(encoding="utf-8"))
    assert manifest["environment"] == "live-heldback"
    assert summary["complete"] is True
    assert summary["documents"] == 2
    assert summary["documents_total"] == 2
    assert "live_heldback_runs" in str(run)
    assert summary["expected_fields_total"] == 8
    assert summary["fields_scored_total"] == 8
    assert "Held-back run" in (run / "report.md").read_text(encoding="utf-8")
    # Both docs' ground truth has source_url: null (the real held-back set's own
    # shape for private documents) -- the existing local-tryout sentinel must be
    # used, never an invented public URL.
    assert all(item["source_url"].startswith("local-tryout:") for item in manifest["documents"])


def test_heldback_refuses_on_a_modified_frozen_pdf(heldback_root, tmp_path):
    pdf_a = heldback_root / "data" / "held_back" / "doc_a.pdf"
    pdf_a.write_bytes(pdf_a.read_bytes() + b"\x00")  # tamper after the manifest was written
    with pytest.raises(RuntimeError, match="Frozen fingerprint mismatch"):
        run_heldback(root=heldback_root, output_root=tmp_path / "out",
                     model_request=_raise_if_called)


def test_heldback_ignores_a_stray_pdf_not_listed_in_the_manifest(heldback_root, tmp_path):
    stray = heldback_root / "data" / "held_back" / "doc_z.pdf"
    _make_pdf(stray, "A stray document that was never frozen and must never be picked up "
                     "by a glob-based loader, only by the manifest's own explicit list.")
    run = run_heldback(root=heldback_root, output_root=tmp_path / "out",
                       model_request=_abstaining_reply)
    summary = json.loads((run / "summary.json").read_text(encoding="utf-8"))
    assert summary["documents"] == 2  # not 3


def test_heldback_run_never_leaks_ground_truth_values_into_the_model_prompt(heldback_root, tmp_path):
    requests = []
    run_heldback(root=heldback_root, output_root=tmp_path / "out",
                model_request=_recording_reply(requests))
    assert requests, "the fixture must actually have called the mocked model"
    for messages in requests:
        for message in messages:
            assert GT_VALUE_ALPHA not in message["content"]
            assert GT_VALUE_ECHO not in message["content"]


def test_heldback_and_development_runs_produce_the_same_manifest_and_summary_shape(
        heldback_root, tmp_path, monkeypatch):
    dev_root = heldback_root  # reuse the same tmp repo root for the dev-side fixture
    pdfs_dir = dev_root / "data" / "pdfs"
    pdfs_dir.mkdir()
    gt_dir = dev_root / "data" / "ground_truth"
    gt_dir.mkdir()
    pdf_c = pdfs_dir / "doc_c.pdf"
    _make_pdf(pdf_c, "Synthetic development document C page text, long enough to pass "
                     "the minimum text-layer length check used to skip OCR for this test.")
    gt_c = {"doc_id": "doc_c", "source_url": "https://example.test/doc_c", "fields": [
        {"field": "india", "value": "india-value", "page": 1, "type": "free_text"},
        {"field": "juliet", "value": "juliet-value", "page": 1, "type": "free_text"},
        {"field": "kilo", "value": "kilo-value", "page": 1, "type": "free_text"},
        {"field": "lima", "value": "lima-value", "page": 1, "type": "free_text"},
    ]}
    (gt_dir / "doc_c.json").write_text(json.dumps(gt_c), encoding="utf-8")
    (dev_root / "data" / "sources.json").write_text(json.dumps(
        [{"doc_id": "doc_c", "type": "test_document",
          "source_url": "https://example.test/doc_c"}]), encoding="utf-8")

    import src.field_definitions as field_definitions
    extra_definitions = FIELD_DEFINITIONS_MD + (
        "\n## `doc_c`\n\n- `india` — The india field.\n- `juliet` — The juliet field.\n"
        "- `kilo` — The kilo field.\n- `lima` — The lima field.\n")
    fixture_path = field_definitions.DEFINITIONS_PATH
    fixture_path.write_text(extra_definitions, encoding="utf-8")
    load_field_definitions.cache_clear()

    dev_run = run_development(root=dev_root, output_root=tmp_path / "dev_out",
                              model_request=_abstaining_reply)
    held_run = run_heldback(root=heldback_root, output_root=tmp_path / "held_out",
                            model_request=_abstaining_reply)
    load_field_definitions.cache_clear()

    dev_manifest = json.loads((dev_run / "manifest.json").read_text(encoding="utf-8"))
    held_manifest = json.loads((held_run / "manifest.json").read_text(encoding="utf-8"))
    dev_summary = json.loads((dev_run / "summary.json").read_text(encoding="utf-8"))
    held_summary = json.loads((held_run / "summary.json").read_text(encoding="utf-8"))

    assert set(dev_manifest) == set(held_manifest)
    assert set(dev_summary) == set(held_summary)
    assert dev_manifest["environment"] != held_manifest["environment"]
    assert "live_dev_runs" in str(dev_run) and "live_heldback_runs" in str(held_run)
    # Same code, same prompt construction: a run with identical code_version and
    # prompt material (both use the patched, shared field-definitions fixture) must
    # report identical code_version hashes.
    assert dev_manifest["code_version"] == held_manifest["code_version"]


def test_heldback_run_honors_the_cost_cap_and_stops_before_the_second_document(
        heldback_root, tmp_path):
    def expensive_reply(messages):
        reply = _abstaining_reply(messages)
        reply["usage"] = {"prompt_tokens": 100000, "completion_tokens": 100000,
                          "prompt_cache_hit_tokens": 0, "prompt_cache_miss_tokens": 100000}
        reply["api_created_at"] = 1700000000  # a fixed off-peak timestamp
        return reply

    run = run_heldback(root=heldback_root, output_root=tmp_path / "out",
                       model_request=expensive_reply, max_cost_usd=0.1)
    summary = json.loads((run / "summary.json").read_text(encoding="utf-8"))
    assert summary["complete"] is False
    assert summary["documents"] < summary["documents_total"]
    assert any(item.get("stage") == "spend_limit" for item in summary["failures"])


def test_heldback_run_marks_a_failed_document_as_incomplete_not_silently_dropped(
        heldback_root, tmp_path, monkeypatch):
    import src.development_run as development_run

    real_open = pymupdf.open
    calls = {"n": 0}

    def flaky_open(path, *args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("Simulated unreadable file")
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(development_run.pymupdf, "open", flaky_open)
    run = run_heldback(root=heldback_root, output_root=tmp_path / "out",
                       model_request=_abstaining_reply)
    summary = json.loads((run / "summary.json").read_text(encoding="utf-8"))
    assert summary["complete"] is False
    assert summary["documents"] < summary["documents_total"]
    assert any(item.get("stage") == "input_or_ocr" for item in summary["failures"])
    assert "INCOMPLETE RUN" in (run / "report.md").read_text(encoding="utf-8")


def test_measurement_report_reads_a_heldback_run_without_crashing_on_dev_only_paths(
        heldback_root, tmp_path):
    run = run_heldback(root=heldback_root, output_root=tmp_path / "out",
                       model_request=_abstaining_reply)
    report = build_measurement_report(run, root=heldback_root)
    assert report["documents"] == 2
    assert report["run_complete"] is True
    assert report["by_document_and_field_type"], "the held-back run must still bucket by field type"
    # The held-back set's own document_types.json registry resolves real types --
    # a held-back run must not be stuck reporting every document as "unknown"
    # just because it has no data/sources.json entry.
    reported_types = {row["document_type"] for row in report["by_document_and_field_type"]}
    assert "unknown" not in reported_types
    assert reported_types == {"synthetic test document A", "synthetic test document B"}


def test_run_heldback_is_gated_even_when_called_directly_bypassing_the_cli(tmp_path):
    (tmp_path / "data").mkdir()
    with pytest.raises(RuntimeError, match="not frozen"):
        run_heldback(root=tmp_path, output_root=tmp_path / "out",
                     model_request=_raise_if_called)
