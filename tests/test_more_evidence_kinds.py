"""Five more kinds of printed evidence, each with a right answer and wrong ones it must refuse.

Live replies from 29 Nov left 24 correct answers unverified. These kinds prove them from
the page, and each wrong-but-plausible answer below must stay uncertain.
"""
import os
from pathlib import Path

import pymupdf
import pytest

from src.policy import FactRecord, find_quote, verify_text_record

ROOT = Path(__file__).resolve().parents[1]


def _page(doc, number=1):
    pdf = pymupdf.open(ROOT / "data" / "pdfs" / f"{doc}.pdf")
    return pdf[number - 1]


def _check(doc, value, quote, spec, page=1):
    record = FactRecord.model_validate({
        "fact_id": "f1", "kind": "labelled_value", "subject": None, "relation": "field",
        "value": value, "origin": "extracted",
        "evidence": {"page": page, "quote": quote, "bbox": None},
        "state": "uncertain", "reason": "x", "stage": "none", "exact": "unscored",
        "judge": "unscored", "human_verdict": None})
    return verify_text_record(record, _page(doc, page), spec)


# --- the page text's wide gaps are part of an exact quote -------------------------------

def test_quote_with_the_page_texts_wide_gap_is_found():
    page = _page("invoice_001")
    assert len(find_quote(page, "Larkfield Stationers                    TAX INVOICE")) == 1


def test_wide_gap_cannot_skip_printed_words():
    page = _page("invoice_001")
    assert find_quote(page, "Larkfield Stationers        INV-2026-0142") == []


# --- letterhead --------------------------------------------------------------------------

LETTERHEAD = {"type": "name", "label_status": "letterhead"}


@pytest.mark.parametrize("doc,value,quote,state", [
    ("invoice_001", "Larkfield Stationers",
     "Larkfield Stationers                    TAX INVOICE", "verified"),
    ("utility_001", "Brightside Energy", "Brightside Energy", "verified"),
    ("invoice_001", "TAX INVOICE",
     "Larkfield Stationers                    TAX INVOICE", "uncertain"),  # document type
    ("invoice_002", "Riverside High School", "Bill to: Riverside High School",
     "uncertain"),  # the customer, printed lower down
])
def test_letterhead(doc, value, quote, state):
    checked = _check(doc, value, quote, LETTERHEAD)
    assert checked.state == state, checked.reason
    if state == "verified":
        assert checked.evidence_kind == "letterhead"


# --- only one date -------------------------------------------------------------------------

@pytest.mark.parametrize("doc,value,quote,order,state", [
    ("receipt_001", "18/09/2026", "18/09/2026 08:42", "DMY", "verified"),
    ("receipt_002", "2026-01-06", "Order #NV-10482  2026-01-06 14:12", None, "verified"),
    ("receipt_001", "09/18/2026", "18/09/2026 08:42", "DMY", "uncertain"),  # not this date
    ("invoice_001", "2026-09-18", "18 September 2026", None, "uncertain"),  # page has 2 dates
])
def test_only_date(doc, value, quote, order, state):
    spec = {"type": "date", "label_status": "only_date", "date_order": order}
    assert _check(doc, value, quote, spec).state == state


# --- label on the line above, checked on the page ------------------------------------------

LIST_QUOTE = "Adult                         Student                         Senior (65 and over)"


@pytest.mark.parametrize("label,state", [("Membership type", "verified"),
                                         ("Interests", "uncertain")])
def test_label_above_the_quote_on_the_page(label, state):
    checked = _check("form_library_001", "Adult, Student, Senior (65 and over)", LIST_QUOTE,
                     {"type": "free_text", "label_status": "label", "printed_label": label})
    assert checked.state == state, checked.reason
    if state == "verified":
        assert checked.evidence_kind == "label_above"


def test_list_needs_every_item_in_order():
    spec = {"type": "free_text", "label_status": "label", "printed_label": "Membership type"}
    assert _check("form_library_001", "Adult, Senior (65 and over), Student", LIST_QUOTE,
                  spec).state == "uncertain"
    assert _check("form_library_001", "Adult, Student, Child", LIST_QUOTE,
                  spec).state == "uncertain"


# --- a second table layout, and values that share one cell ---------------------------------

def _notice(column, order=None):
    spec = {"type": "free_text", "label_status": "table_cell",
            "printed_label": "Market Road and Station Lane", "table_column": column}
    if order:
        spec["cell_order"] = order
    return spec


@pytest.mark.parametrize("value,quote,spec,state", [
    ("Tuesday 13 October 2026", "Tuesday 13 October 2026", {**_notice("Date"), "type": "date"},
     "verified"),  # printed in two rows; only the Market Road row counts
    ("08:00", "08:00 - 16:00", _notice("Hours", 1), "verified"),
    ("16:00", "08:00 - 16:00", _notice("Hours", 2), "verified"),
    ("16:00", "08:00 - 16:00", _notice("Hours", 1), "uncertain"),  # end given as start
    ("08:00", "08:00 - 16:00", _notice("Date"), "uncertain"),      # wrong column
])
def test_notice_table(value, quote, spec, state):
    checked = _check("notice_001", value, quote, spec)
    assert checked.state == state, checked.reason


# --- labels that exist only in the page image ----------------------------------------------

def _ocr_works():
    from src.scan_evidence import read_tesseract_words
    try:
        return bool(read_tesseract_words(_page("w2_001"), dpi=100))
    except Exception:
        return False


# On GitHub (CI is set) a missing Tesseract must fail, not hide behind a skip.
needs_ocr = pytest.mark.skipif(not os.getenv("CI") and not _ocr_works(),
                               reason="Tesseract is not installed on this computer")


def test_missing_ocr_leaves_the_fact_uncertain_instead_of_crashing(monkeypatch):
    import src.policy as policy
    import src.scan_evidence as scan

    def missing(*_args, **_kwargs):
        raise RuntimeError("Tesseract is not installed")

    monkeypatch.setattr(scan, "read_tesseract_words", missing)
    monkeypatch.setattr(policy, "_OCR_WORDS", {})
    checked = _check("w2_001", "80,000.00", "80,000.00",
                     _w2("Wages, tips, other compensation"))
    assert checked.state == "uncertain" and "OCR is not available" in checked.reason


def _w2(label, kind="money"):
    return {"type": kind, "label_status": "image_label", "printed_label": label}


@needs_ocr
@pytest.mark.parametrize("value,quote,label,kind,state", [
    ("80,000.00", "80,000.00", "Wages, tips, other compensation", "money", "verified"),
    ("80,000.00", "80,000.00", "Social security wages", "money", "verified"),
    ("9,200.00", "9,200.00", "Federal income tax withheld", "money", "verified"),
    ("Northstar Demo Payroll LLC", "Northstar Demo Payroll LLC",
     "Employer's name, address, and ZIP code", "name", "verified"),
    ("Alex Q Sample Jr.", "Alex Q                        Sample                        Jr.",
     "Employee's first name and initial", "name", "verified"),
    ("Northstar Demo Payroll LLC", "Northstar Demo Payroll LLC",
     "Employee's first name and initial", "name", "uncertain"),
    ("4,960.00", "4,960.00", "Wages, tips, other compensation", "money", "uncertain"),
    ("80,000.00", "80,000.00", "Federal income tax withheld", "money", "uncertain"),
    ("9,200.00", "9,200.00", "Social security tax withheld", "money", "uncertain"),
])
def test_w2_label_read_from_the_image(value, quote, label, kind, state):
    checked = _check("w2_001", value, quote, _w2(label, kind))
    assert checked.state == state, checked.reason
    if state == "verified":
        assert checked.evidence_kind == "image_label"
