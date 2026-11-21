"""Draft the printed label for every keyed field, for the owner to verify. No model calls."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import re
import sys

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.policy import value_supported_by_quote  # noqa: E402

TYPES = {"identifier": "identifier", "date": "date", "money": "money", "number": "number"}


def page_lines(doc_id: str, page: int) -> tuple[list[str], str]:
    """Text-layer lines, or the saved scan reading for image-only pages."""
    with pymupdf.open(ROOT / "data" / "pdfs" / f"{doc_id}.pdf") as pdf:
        text = pdf[page - 1].get_text(sort=True)
    if len(text.strip()) >= 40:
        return [line.strip() for line in text.splitlines() if line.strip()], "text layer"
    cached = json.loads((ROOT / "results" / "ocr" / f"{doc_id}.json").read_text(encoding="utf-8"))
    scan = cached["pages"][page - 1]
    scan = scan.get("text", "") if isinstance(scan, dict) else str(scan)
    return [line.strip() for line in scan.splitlines() if line.strip()], "scan reading"


def find_value(lines: list[str], value, field_type: str | None, date_order: str | None) -> list[int]:
    hits = [i for i, line in enumerate(lines)
            if value_supported_by_quote(value, line, field_type, date_order=date_order)]
    if not hits and field_type not in TYPES:
        target = str(value).casefold().split(",")[0].strip()
        hits = [i for i, line in enumerate(lines) if target and target in line.casefold()]
    return hits


def _segments(line: str) -> list[str]:
    """Split a sorted text line where columns are separated by wide gaps."""
    return [part.strip() for part in re.split(r"\s{3,}", line) if part.strip()]


def label_before(line: str, value, field_type: str | None, date_order: str | None) -> str:
    """The printed text just before the value, within the value's own column."""
    parts = _segments(line)
    index = next((i for i, part in enumerate(parts)
                  if value_supported_by_quote(value, part, field_type, date_order=date_order)
                  or str(value).casefold().split(",")[0] in part.casefold()), None)
    if index is None:
        return ""
    part = parts[index]
    first = re.search(r"[\d$₹£€#]", part) if field_type in TYPES else None
    raw = str(value).split(",")[0]
    position = part.casefold().find(raw.casefold())
    if first and (position < 0 or first.start() < position):
        position = first.start()
    before = part[:position].strip(" :-–|	") if position > 0 else ""
    if not before and index > 0:
        before = parts[index - 1].strip(" :-–|	")
    words = before.split()
    return " ".join(words[-6:]) if len(words) > 6 else before


def main(output: Path) -> None:
    rows = []
    for path in sorted((ROOT / "data" / "ground_truth").glob("*.json")):
        truth = json.loads(path.read_text(encoding="utf-8"))
        doc_id = truth["doc_id"]
        for field in truth["fields"]:
            value, page = field.get("value"), field["page"]
            row = {"doc_id": doc_id, "field": field["field"], "page": page,
                   "key_value": "" if value is None else value}
            if value is None:
                row.update(proposed_label="not needed", basis="answer is null",
                           printed_line="")
                rows.append(row)
                continue
            lines, source = page_lines(doc_id, page)
            hits = find_value(lines, value, TYPES.get(field.get("type")),
                              field.get("date_order") or truth.get("date_order"))
            if not hits:
                row.update(proposed_label="", basis=f"value not found in {source}",
                           printed_line="")
            else:
                line = lines[hits[0]]
                label = label_before(line, value, TYPES.get(field.get("type")),
                                     field.get("date_order") or truth.get("date_order"))
                if not label and hits[0] > 0:
                    above = lines[hits[0] - 1]
                    label = above if len(above) <= 40 else ""
                    basis = f"line above, {source}" if label else f"none printed, {source}"
                else:
                    basis = f"same line, {source}" if label else f"none printed, {source}"
                if len(hits) > 1:
                    basis += f"; value appears on {len(hits)} lines"
                row.update(proposed_label=label or "none_printed", basis=basis,
                           printed_line=line[:120])
            rows.append(row)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=["doc_id", "field", "page", "key_value",
                                                    "proposed_label", "basis", "printed_line",
                                                    "owner_label"])
        writer.writeheader()
        for row in rows:
            writer.writerow({**row, "owner_label": ""})
    print(f"{len(rows)} fields written to {output}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
