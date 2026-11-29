"""Owner-approved printed labels: the words on the page that say what a value is."""

from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path
import re
import unicodedata

LABELS_PATH = Path(__file__).resolve().parents[1] / "data" / "printed_labels.json"

# label            the label is printed with the value, on the same line
# in_sentence      the value sits in a sentence; the anchor words must be in the quote
# table_cell       the value is a table cell: "label" is its row label and "column" its
#                  column header; code checks the cell's position, not the quote's words
# table_header     the label is a column header, so it cannot be in the row's quote
# none_printed     nothing printed says what the value is (letterhead names, signatures)
# not_in_text_layer the label is printed in the page image but missing from the text
# not_needed       the answer is null, so there is nothing to support
#
# Optional "role_words" (label and in_sentence only): when one sentence holds two values
# for the same label ("increased from 250 to 400"), the value must come right after one
# of these words ("from" for the old value, "to" for the new one).
#
# letterhead       no label: the value is the name printed in the page's top lines
# only_date        no label: the page prints exactly one date, and it is the value
# image_label      the label is printed only in the page image (a W-2 box title); it is
#                  read with Tesseract directly above the value
#
# Optional "cell_order" (table_cell only): the value is that numbered value in its cell,
# from the left ("08:00 - 16:00": start is 1, end is 2).
STATUSES = {"label", "in_sentence", "table_cell", "table_header", "none_printed",
            "not_in_text_layer", "not_needed", "letterhead", "only_date", "image_label"}
NEEDS_LABEL = {"label", "in_sentence", "table_cell", "image_label"}


@lru_cache(maxsize=1)
def load_printed_labels(path: Path = LABELS_PATH) -> dict:
    """``{doc_id: {field: {"status": ..., "label": ...}}}``, or empty before approval."""
    if not Path(path).is_file():
        return {}
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("owner_approved") is not True:
        raise ValueError("Printed labels exist but are not marked owner_approved")
    documents = data.get("documents", {})
    for doc_id, fields in documents.items():
        for name, entry in fields.items():
            if entry.get("status") not in STATUSES:
                raise ValueError(f"Unknown label status for {doc_id}.{name}")
            if entry["status"] in NEEDS_LABEL and not str(entry.get("label", "")).strip():
                raise ValueError(f"{doc_id}.{name} needs its printed label")
            if entry["status"] == "table_cell" and not str(entry.get("column", "")).strip():
                raise ValueError(f"{doc_id}.{name} needs its column header")
            words = entry.get("role_words")
            if words is not None and (entry["status"] not in {"label", "in_sentence"}
                                      or not isinstance(words, list) or not words
                                      or not all(isinstance(w, str) and w.strip()
                                                 for w in words)):
                raise ValueError(f"{doc_id}.{name} has invalid role words")
            order = entry.get("cell_order")
            if order is not None and (entry["status"] != "table_cell"
                                      or not isinstance(order, int) or not 1 <= order <= 9):
                raise ValueError(f"{doc_id}.{name} has an invalid cell order")
    return documents


def _norm(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def quote_has_label(quote: str, label: str) -> bool:
    """Whole-word match, so "Total" is not found inside "Subtotal"."""
    pattern = r"(?<!\w)" + re.escape(_norm(label)) + r"(?!\w)"
    return re.search(pattern, _norm(quote)) is not None
