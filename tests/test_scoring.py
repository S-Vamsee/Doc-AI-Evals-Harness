"""Typed comparisons preserve identifiers and abstentions."""

from src.policy import score_records, typed_equal


def _record(relation, value):
    return {
        "fact_id": f"f_{relation}", "kind": "field", "subject": None,
        "relation": relation, "value": value, "origin": "extracted",
        "evidence": {"page": 1, "quote": str(value or ""), "bbox": None},
        "state": "uncertain", "reason": "Not checked.", "stage": "none",
        "exact": "unscored", "judge": "unscored", "human_verdict": None,
    }


def test_money_and_written_date_normalize_without_guessing():
    key = {
        "total_amount": {"value": 17348.36, "type": "money", "printed_marker": "₹"},
        "invoice_date": {"value": "2026-09-18", "type": "date"},
    }
    result = score_records([_record("total_amount", "₹17,348.36"),
                            _record("invoice_date", "18 September 2026")], key)
    assert result["exact_passed"] == 2
    assert result["scored"] == 2


def test_identifier_keeps_leading_zeros_and_optional_hash_prefix():
    key = {"invoice_number": {"value": "0006664805", "type": "identifier",
                              "prefix_matters": False}}
    assert score_records([_record("invoice_number", "#0006664805")], key)["exact_passed"] == 1
    assert score_records([_record("invoice_number", "6664805")], key)["exact_passed"] == 0
    key["invoice_number"]["prefix_matters"] = True
    assert score_records([_record("invoice_number", "#0006664805")], key)["exact_passed"] == 0


def test_explicit_null_passes_but_omitted_field_fails():
    key = {"payment_method": {"value": None, "type": "free_text"}}
    assert score_records([_record("payment_method", None)], key)["exact_passed"] == 1
    omitted = score_records([], key)
    assert omitted["scored"] == 1
    assert omitted["exact_passed"] == 0
    assert omitted["missing_fields"] == ["payment_method"]


def test_populated_and_abstention_accuracy_are_reported_separately():
    """A model that abstains more cannot buy a higher headline accuracy without it showing."""
    key = {
        "total_amount": {"value": "100", "type": "number"},
        "invoice_date": {"value": "2026-09-18", "type": "date"},
        "payment_method": {"value": None, "type": "free_text"},
        "parcel_number": {"value": None, "type": "identifier"},
    }
    # 1 of 2 populated fields right (missed invoice_date), 1 of 2 null fields right
    # (false-filled payment_method with a value instead of abstaining).
    records = [
        _record("total_amount", "100"),
        _record("invoice_date", "2026-01-01"),
        _record("payment_method", "card"),
        _record("parcel_number", None),
    ]
    result = score_records(records, key)
    assert result["populated_fields"] == 2
    assert result["populated_field_accuracy"] == 50.0
    assert result["null_fields"] == 2
    assert result["abstention_accuracy"] == 50.0
    assert result["false_abstention_rate"] == 0.0
    assert result["false_fill_rate"] == 50.0
    assert result["accuracy"] == 50.0  # overall mixes both and must not be read alone


def test_omitted_populated_field_counts_as_false_abstention():
    key = {"total_amount": {"value": 100, "type": "number"}}
    result = score_records([], key)
    assert result["false_abstention_rate"] == 100.0
    assert result["false_fill_rate"] is None  # no null fields in this key


def test_ambiguous_numeric_date_needs_declared_order():
    assert typed_equal("01/08/2026", "2026-08-01", "date", date_order="DMY")
    assert not typed_equal("01/08/2026", "2026-08-01", "date", date_order="MDY")
    assert not typed_equal("01/08/2026", "2026-08-01", "date")


def test_count_is_numeric_but_not_money():
    assert typed_equal("41,280", 41280, "number")


def test_number_words_match_digits_for_number_fields():
    assert typed_equal("fifteen", 15, "number")
    assert typed_equal("twenty-one", 21, "number")
    assert typed_equal("forty-one thousand two hundred eighty", 41280, "number")
    assert typed_equal("one hundred and five", 105, "number")
    assert not typed_equal("fourteen", 15, "number")
    assert not typed_equal("fifteen business days", 15, "number")


def test_weekday_and_ordinal_date_formats_normalize():
    assert typed_equal("2026-10-13", "Tuesday 13 October 2026", "date")
    assert typed_equal("2026-09-25", "25th day of September 2026", "date")


def test_trailing_punctuation_is_formatting_for_names_not_identifiers():
    assert typed_equal("Mama's Creations, Inc", "MAMA'S CREATIONS, INC.", "name")
    assert not typed_equal("NV-10482", "#NV-10482", "identifier",
                           prefix_matters=True)
    assert not typed_equal("Meridian Supply Company", "Meridian Supply Co.", "name")


def test_weekday_and_month_abbreviations_without_added_year():
    assert typed_equal("Monday 12 October", "Mon 12 Oct", "free_text")
    assert not typed_equal("2026-10-12", "Mon 12 Oct", "free_text")
    assert typed_equal("Mon 12 Oct 2026", "2026-10-12", "date")


def test_wilson_range_has_an_explicit_denominator():
    from src.policy import wilson_interval

    low, high = wilson_interval(95, 97)
    assert 90 < low < 98
    assert 98 < high < 100
    assert wilson_interval(0, 0) is None


def test_report_prints_count_and_range_with_accuracy():
    from src.policy import render_policy_report

    report = render_policy_report(
        counts={"facts_in": 1, "verified": 1, "uncertain": 0, "failed": 0, "skipped": 0},
        document_types={"invoice": 1}, failures=[],
        scored={"exact_passed": 95, "scored": 97, "accuracy": 97.94},
    )
    assert "95 of 97" in report
    assert "Wilson" in report
