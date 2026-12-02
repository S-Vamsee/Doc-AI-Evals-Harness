"""What a page is, before any model sees it: its kind, its language and its form fields."""

from __future__ import annotations

from collections import Counter
import re
import unicodedata

import pymupdf

MIN_PAGE_TEXT = 40
IMAGE_SHARE = 0.3  # a picture this large may hold text that the text layer does not

_SCRIPTS = {"LATIN": "Latin", "DEVANAGARI": "Devanagari", "CYRILLIC": "Cyrillic",
            "ARABIC": "Arabic", "HEBREW": "Hebrew", "GREEK": "Greek", "TELUGU": "Telugu",
            "TAMIL": "Tamil", "BENGALI": "Bengali", "THAI": "Thai", "HANGUL": "Korean",
            "CJK": "CJK", "HIRAGANA": "CJK", "KATAKANA": "CJK"}
_ENGLISH = set("the of and to in for is on by this that with are be or from as at it not will "
               "your you an have has was were may must can any all please which".split())
_OTHER_LATIN = set("le la les de des du et est pour der die das und ist mit von el los las para "
                   "con del y il di della per che o os da em een het van voor".split())


def page_kind(page: pymupdf.Page) -> tuple[str, str]:
    """``(kind, note)``. Only a page with nothing on it at all is called empty."""
    text = page.get_text(sort=True).strip()
    if len(text) >= MIN_PAGE_TEXT:
        return "text", ""
    if page.get_images():
        return "scan", "scanned page, not checked until Day 6"
    if text:
        return "little_text", f"too little text to process ({len(text)} characters)"
    if page.get_drawings():
        return "drawn", "the page has drawn shapes but no readable text"
    return "empty", "empty page, nothing to read"


def page_language(text: str) -> dict:
    """The main script, and whether the words look English. Not a language detector.

    ``looks_english`` is None when a page (a form of names and numbers) holds too few
    common words to tell.
    """
    letters = Counter()
    for char in text:
        if char.isalpha():
            first = unicodedata.name(char, "").split(" ")[0].split("-")[0]
            letters[_SCRIPTS.get(first, "other")] += 1
    if not letters:
        return {"script": None, "looks_english": None}
    script = letters.most_common(1)[0][0]
    if script != "Latin":
        return {"script": script, "looks_english": False}
    words = re.findall(r"[^\W\d_]+", text.casefold())
    english = sum(word in _ENGLISH for word in words)
    other = sum(word in _OTHER_LATIN for word in words)
    accented = sum(not word.isascii() for word in words)
    if max(english, other) < 0.05 * len(words) and accented < 0.1 * len(words):
        return {"script": script, "looks_english": None}
    return {"script": script, "looks_english": english > other and accented < 0.1 * len(words)}


def text_warnings(text: str) -> list[str]:
    """Reasons to distrust the text layer itself."""
    visible = [char for char in text if not char.isspace()]
    broken = sum(ord(char) == 0xFFFD or unicodedata.category(char) in {"Co", "Cn"}
                 for char in visible)
    if visible and broken / len(visible) > 0.05:
        return [f"{broken} of {len(visible)} characters in the text layer are unreadable symbols"]
    return []


def image_share(page: pymupdf.Page) -> float:
    """The largest share of the page covered by a single picture."""
    area = abs(page.rect.get_area()) or 1.0
    return max((abs((pymupdf.Rect(item["bbox"]) & page.rect).get_area()) / area
                for item in page.get_image_info()), default=0.0)


def page_warnings(page: pymupdf.Page, text: str) -> list[str]:
    warnings = text_warnings(text)
    share = image_share(page)
    if share >= IMAGE_SHARE:
        warnings.append(f"an image covers about {round(share * 10)} tenths of this page; any "
                        "words inside it were not read")
    language = page_language(text)
    if language["looks_english"] is False:
        warnings.append(f"the page does not look English (main script: {language['script']}); "
                        "the checks were only tested on English pages")
    return warnings


def form_fields(page: pymupdf.Page) -> list[dict]:
    """Fillable fields as the PDF stores them, apart from the printed text."""
    return [{"name": widget.field_name, "kind": widget.field_type_string,
             "value": widget.field_value,
             "bbox": [round(number, 2) for number in widget.rect]}
            for widget in page.widgets()]


def tick_boxes(page: pymupdf.Page) -> list[pymupdf.Rect]:
    """Where ticks are drawn. A tick's symbol reads as a digit or letter in the text."""
    return [widget.rect for widget in page.widgets()
            if widget.field_type_string in {"CheckBox", "RadioButton"}]
