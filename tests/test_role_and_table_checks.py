"""Two values that share one label: role words for sentences, row and column for tables.

Each wrong-but-plausible answer below would have passed the plain label check, because the
quote holds the label and the value. These checks must catch them; the right answers must
still be verified.
"""
from pathlib import Path

import pymupdf
import pytest

from src.policy import FactRecord, verify_text_record

ROOT = Path(__file__).resolve().parents[1]
AMENDMENT = ("The expense cap in clause 4.1 of MSA-2026-01 is increased from 250.00 USD to "
             "400.00 USD per Statement of Work")
WINDOW = ("The acceptance window in clause 5.1 is extended from ten to fifteen business days "
          "for Deliverables under SOW-2026-03 only.")


def _record(field, value, quote, page=1):
    return FactRecord.model_validate({
        "fact_id": "f1", "kind": "labelled_value", "subject": None, "relation": field,
        "value": value, "origin": "extracted",
        "evidence": {"page": page, "quote": quote, "bbox": None},
        "state": "uncertain", "reason": "x", "stage": "none", "exact": "unscored",
        "judge": "unscored", "human_verdict": None})


def _cap(role):
    return {"type": "money", "label_status": "in_sentence", "printed_label": "expense cap",
            "role_words": [role]}


@pytest.fixture(scope="module")
def amendment():
    with pymupdf.open(ROOT / "data" / "pdfs" / "contract_amendment_001.pdf") as pdf:
        yield pdf[0]


@pytest.fixture(scope="module")
def filing():
    with pymupdf.open(ROOT / "data" / "pdfs" / "filing_001.pdf") as pdf:
        yield pdf[1]


@pytest.mark.parametrize("field,role,value,state", [
    ("old_expense_cap", "from", "250.00 USD", "verified"),
    ("new_expense_cap", "to", "400.00 USD", "verified"),
    ("old_expense_cap", "from", "400.00 USD", "uncertain"),   # swapped
    ("new_expense_cap", "to", "250.00 USD", "uncertain"),     # swapped
])
def test_role_word_tells_old_from_new(amendment, field, role, value, state):
    checked = verify_text_record(_record(field, value, AMENDMENT), amendment, _cap(role))
    assert checked.state == state, checked.reason
    if state == "uncertain":
        assert checked.check_layer == "support" and "right after" in checked.reason


@pytest.mark.parametrize("value,state", [("fifteen", "verified"), ("15", "verified"),
                                         ("ten", "uncertain"), ("10", "uncertain")])
def test_role_word_with_number_words(amendment, value, state):
    spec = {"type": "number", "label_status": "in_sentence",
            "printed_label": "acceptance window", "role_words": ["to"]}
    checked = verify_text_record(_record("acceptance_window_days", value, WINDOW), amendment,
                                 spec)
    assert checked.state == state, checked.reason


def _cell(row):
    return {"type": "money", "label_status": "table_cell", "printed_label": row,
            "table_column": "2024"}


@pytest.mark.parametrize("row,value,quote,state", [
    ("Net income", "6,561", "Net income 6,561 2,304", "verified"),
    ("Gross profit", "30,333", "Gross profit 30,333 19,418", "verified"),
    ("Net income", "2,304", "Net income 6,561 2,304", "uncertain"),      # 2023 column
    ("Gross profit", "19,418", "Gross profit 30,333 19,418", "uncertain"),  # 2023 column
    ("Net income", "30,333", "Gross profit 30,333 19,418", "uncertain"),  # wrong row
])
def test_table_cell_row_and_column(filing, row, value, quote, state):
    checked = verify_text_record(_record("x", value, quote, page=2), filing, _cell(row))
    assert checked.state == state, checked.reason
    if state == "verified":
        cell = pymupdf.Rect(checked.evidence.bbox)
        assert value in filing.get_textbox(cell + (-1, -1, 1, 1))
    else:
        assert checked.check_layer == "support" and "row under" in checked.reason


@pytest.mark.parametrize("value,state", [("#NV-10482", "verified"), ("NV-10482", "uncertain")])
def test_identifier_with_a_dropped_prefix_is_not_supported(value, state):
    """Live finding, 29 Nov: "NV-10482" was verified from "Order #NV-10482" in 3 of 3 runs."""
    with pymupdf.open(ROOT / "data" / "pdfs" / "receipt_002.pdf") as pdf:
        checked = verify_text_record(
            _record("order_number", value, "Order #NV-10482  2026-01-06 14:12"), pdf[0],
            {"type": "identifier", "label_status": "label", "printed_label": "Order"})
    assert checked.state == state, checked.reason


@pytest.mark.parametrize("quote", ["Invoice no. INV-2026-0142", "Invoice: INV-2026-0142 ·",
                                   "(INV-2026-0142)", "ref INV-2026-0142."])
def test_identifier_boundaries_that_are_fine(quote):
    from src.policy import value_supported_by_quote
    assert value_supported_by_quote("INV-2026-0142", quote, "identifier")
    assert not value_supported_by_quote("NV-2026-0142", quote, "identifier")


def test_table_cell_must_be_inside_the_quote(filing):
    """A correct value is not verified from a quote that points somewhere else."""
    checked = verify_text_record(_record("x", "6,561", "Gross profit 30,333 19,418", page=2),
                                 filing, _cell("Net income"))
    assert checked.state == "uncertain"
