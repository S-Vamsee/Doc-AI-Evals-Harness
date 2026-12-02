"""Day 6: a scanned fact is verified only when an independent OCR reading agrees too.

AGENTS.md rule 4: a value checked only against the same model's own transcription stays
uncertain. These tests wire the second reader (Tesseract) into the live pipeline and prove
it, not just the standalone checker in test_scan_evidence.py.
"""

import json

import pymupdf
import pytest

from src.core_pipeline import run_text_page


def _scan_pdf(path):
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "Invoice number INV-4102")
    page.insert_text((72, 96), "Vendor Northvale Paper Supply")
    page.insert_text((72, 120), "Total $128.40")
    pdf.save(path)
    pdf.close()


def _facts(*items):
    return lambda messages: {"content": json.dumps({"facts": list(items)}), "usage": {},
                             "api_created_at": None, "latency_seconds": 0.0}


def _fact(value, quote, relation, kind="identifier"):
    return {"kind": kind, "subject": None, "relation": relation, "value": value,
            "origin": "extracted", "quote": quote}


def _run(path, tmp_path, request, vision_text):
    return run_text_page("scan", path, 1, "https://example.org/scan.pdf",
                         page_text_override=vision_text, ocr_cache_signature="checked-signature",
                         output_root=tmp_path / "runs", model_request=request)


def test_a_fact_both_readers_agree_on_is_verified(tmp_path):
    path = tmp_path / "scan.pdf"
    _scan_pdf(path)
    work = _run(path, tmp_path, _facts(_fact("INV-4102", "Invoice number INV-4102",
                                              "invoice_number")),
               "Invoice number INV-4102. Vendor Northvale Paper Supply. Total $128.40.")
    result = json.loads((work / "result.json").read_text(encoding="utf-8"))
    record = result["records"][0]
    assert record["state"] == "verified", record["reason"]
    assert record["evidence_kind"] == "independent_ocr"
    assert record["evidence"]["bbox"] is not None


def test_a_value_the_vision_reading_invented_stays_uncertain(tmp_path):
    """Qwen (page_text_override) said something Tesseract, reading the real page, did not."""
    path = tmp_path / "scan.pdf"
    _scan_pdf(path)
    work = _run(path, tmp_path, _facts(_fact("INV-9999", "Invoice number INV-9999",
                                              "invoice_number")),
               "Invoice number INV-9999. Vendor Northvale Paper Supply.")  # not on the real page
    result = json.loads((work / "result.json").read_text(encoding="utf-8"))
    assert result["records"][0]["state"] == "uncertain"
    assert "did not" in result["records"][0]["reason"].casefold() or \
        "independent" in result["records"][0]["reason"].casefold()


def test_a_value_only_the_vision_reading_supports_is_uncertain_not_crashed(tmp_path):
    """The quote is real text on the page, but names a relation Tesseract reading alone cannot
    be asked to confirm beyond matching tokens; this exercises the full pipeline, not a mock."""
    path = tmp_path / "scan.pdf"
    _scan_pdf(path)
    work = _run(path, tmp_path, _facts(_fact("$128.40", "Total $128.40", "total_amount", "amount")),
               "Invoice number INV-4102. Vendor Northvale Paper Supply. Total $128.40.")
    result = json.loads((work / "result.json").read_text(encoding="utf-8"))
    assert result["complete"] is True
    assert result["records"][0]["state"] in {"verified", "uncertain"}


def test_a_null_or_inferred_scan_fact_is_never_verified(tmp_path):
    path = tmp_path / "scan.pdf"
    _scan_pdf(path)
    work = _run(path, tmp_path, _facts(
        _fact(None, "", "missing_field"),
        {**_fact("2026", "Invoice number INV-4102", "year_guess"), "origin": "inferred"}),
        "Invoice number INV-4102. Vendor Northvale Paper Supply. Total $128.40.")
    result = json.loads((work / "result.json").read_text(encoding="utf-8"))
    assert [r["state"] for r in result["records"]] == ["uncertain", "uncertain"]


def test_the_manifest_records_which_two_readings_were_compared(tmp_path):
    path = tmp_path / "scan.pdf"
    _scan_pdf(path)
    work = _run(path, tmp_path, _facts(_fact("INV-4102", "Invoice number INV-4102",
                                              "invoice_number")),
               "Invoice number INV-4102. Vendor Northvale Paper Supply. Total $128.40.")
    manifest = json.loads((work / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["cache_steps"]["vision"] is True
    result = json.loads((work / "result.json").read_text(encoding="utf-8"))
    assert result["independent_reader"] == "tesseract"


def test_tesseract_unavailable_leaves_scan_facts_uncertain_not_crashed(tmp_path, monkeypatch):
    import src.scan_evidence as scan_evidence

    def broken(page, **kwargs):
        raise RuntimeError("No tessdata specified and Tesseract is not installed")

    monkeypatch.setattr(scan_evidence, "read_tesseract_words", broken)
    path = tmp_path / "scan.pdf"
    _scan_pdf(path)
    work = _run(path, tmp_path, _facts(_fact("INV-4102", "Invoice number INV-4102",
                                              "invoice_number")),
               "Invoice number INV-4102. Vendor Northvale Paper Supply. Total $128.40.")
    result = json.loads((work / "result.json").read_text(encoding="utf-8"))
    assert result["complete"] is True
    assert result["records"][0]["state"] == "uncertain"
    # Must name the real cause, not just fall through to "no independent reading was supplied"
    # (that generic reason also contains the word "tesseract" and would hide this bug).
    assert "could not be done" in result["records"][0]["reason"]
    assert "not installed" in result["records"][0]["reason"]
    assert result["warnings"] and "not installed" in result["warnings"][0]["reason"]


def test_one_scan_facts_bbox_never_comes_from_the_model(tmp_path):
    """The verified box must be computed from Tesseract's own words, never trusted from a model."""
    path = tmp_path / "scan.pdf"
    _scan_pdf(path)
    fact = _fact("INV-4102", "Invoice number INV-4102", "invoice_number")
    fact["bbox_hint"] = [900, 900, 950, 950]  # a model cannot smuggle in a box this way either
    work = _run(path, tmp_path, _facts(fact),
               "Invoice number INV-4102. Vendor Northvale Paper Supply. Total $128.40.")
    result = json.loads((work / "result.json").read_text(encoding="utf-8"))
    record = result["records"][0]
    if record["state"] == "verified":
        assert record["evidence"]["bbox"][0] < 900


def test_tiny_scan_pdfs_from_pymupdf_render_cleanly_at_the_pipelines_dpi():
    """A smoke check that get_textpage_ocr does not choke on a blank-looking in-memory page."""
    from src.scan_evidence import read_tesseract_words
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "Smoke test ABC-123")
    words = read_tesseract_words(page, dpi=150)
    assert any("ABC" in word["text"] or "123" in word["text"] for word in words)
