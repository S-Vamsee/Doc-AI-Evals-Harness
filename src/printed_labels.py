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
# table_header     the label is a column header, so it cannot be in the row's quote
# none_printed     nothing printed says what the value is (letterhead names, signatures)
# not_in_text_layer the label is printed in the page image but missing from the text
# not_needed       the answer is null, so there is nothing to support
STATUSES = {"label", "in_sentence", "table_header", "none_printed", "not_in_text_layer",
            "not_needed"}
NEEDS_LABEL = {"label", "in_sentence"}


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
    return documents


def _norm(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def quote_has_label(quote: str, label: str) -> bool:
    """Whole-word match, so "Total" is not found inside "Subtotal"."""
    pattern = r"(?<!\w)" + re.escape(_norm(label)) + r"(?!\w)"
    return re.search(pattern, _norm(quote)) is not None
