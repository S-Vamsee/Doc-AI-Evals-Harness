"""A label printed on the line above its value is found only as an exact, adjacent quote."""
from pathlib import Path

import pymupdf
import pytest

from src.policy import find_quote

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def form_page():
    return pymupdf.open(ROOT / "data" / "pdfs" / "form_001.pdf")[0]


def test_label_on_line_above_is_found(form_page):
    boxes = find_quote(form_page, "Full Name*\nJane Jacobs")
    assert len(boxes) == 1
    label, value = form_page.search_for("Full Name*")[0], form_page.search_for("Jane Jacobs")[0]
    assert boxes[0].contains(label) and boxes[0].contains(value)


def test_single_line_quote_unchanged(form_page):
    assert find_quote(form_page, "Jane Jacobs") == form_page.search_for("Jane Jacobs")


def test_quote_must_be_exact(form_page):
    assert find_quote(form_page, "Full Name\nJane Jacobs") == []


def test_lines_must_be_adjacent(form_page):
    assert find_quote(form_page, "Full Name*\nTransit Oriented Development") == []


def test_invented_line_is_not_found(form_page):
    assert find_quote(form_page, "Full Name*\nJohn Smith") == []
