# Measurement report (Step H)

## INCOMPLETE RUN -- do not present this as a full benchmark

Run: 20261207T044904188175Z; code version: 651bbf02c55ff20781c5f3013553b2ad0468c55ecfaa83bc2a8b114008058745.
Documents: 7 of 7; pages: 6; keyed fields scored: 32 of 44 expected.
Answer-key coverage: 7 documents, one SHA-256 per document (see key_version_covered).
Known gap: Evidence presence and Evidence support (BUILD_BRIEF_v2.md section 3) are not reported as separate rates here. check_layer, the field that would distinguish them, is only set by _with_state/_verified in policy.py and one line in core_pipeline.py; most non-verified records are built on other paths that leave it at its unset default of None, which is indistinguishable from "passed". Only Value (exact match) and Verified (state == verified) are reported per-bucket below; misses_by_kind uses state/stage/evidence_support instead, which are populated on every path.

## Run failures (fields from these are excluded above, not hidden)

- {"doc_id": "vcu_health_itemized_bill", "stage": "input_or_ocr", "reason": "FileNotFoundError: Saved scan reading is missing for vcu_health_itemized_bill"}
- {"doc_id": "certificate_of_insurance_princeton", "page": 1, "failure": {"stage": "extraction", "call": "open", "attempt": 1, "reason": "ValueError: Open response hit its output limit; raw JSON was saved", "retries": []}}
- {"doc_id": "lta_bill_of_lading", "stage": "input_or_ocr", "reason": "FileNotFoundError: Saved scan reading is missing for lta_bill_of_lading"}
- {"doc_id": "maryland_property_assessment", "page": 1, "failure": {"stage": "extraction", "call": "open", "attempt": 1, "reason": "ValueError: Open response hit its output limit; raw JSON was saved", "retries": []}}

## Value and Verified, by document type and field type

| Document type | Field type | Fields scored | Value | Verified |
| --- | --- | ---: | ---: | ---: |
| SEC filing excerpt | free_text | 2 | 50.0% | 0.0% |
| SEC filing excerpt | identifier | 1 | 100.0% | 0.0% |
| SEC filing excerpt | money | 3 | 0.0% | 0.0% |
| certificate of insurance | date | 1 | 100.0% | 0.0% |
| certificate of insurance | free_text | 2 | 0.0% | 0.0% |
| certificate of insurance | identifier | 2 | 50.0% | 50.0% |
| certificate of insurance | money | 2 | 100.0% | 100.0% |
| certificate of insurance | name | 1 | 100.0% | 0.0% |
| property assessment notice | date | 1 | 100.0% | 0.0% |
| property assessment notice | free_text | 1 | 100.0% | 0.0% |
| property assessment notice | identifier | 2 | 100.0% | 0.0% |
| property assessment notice | money | 5 | 60.0% | 0.0% |
| property assessment notice | name | 1 | 100.0% | 0.0% |
| tax form | free_text | 4 | 50.0% | 0.0% |
| tax form | identifier | 2 | 100.0% | 0.0% |
| tax form | name | 2 | 100.0% | 0.0% |

## Misses by kind (state:stage:evidence_support)

- uncertain:evidence_check:role_not_printed: 49
- uncertain:evidence_check:unsupported: 122

## Raw-versus-verified confusion matrix (keyed fields only)

Total keyed fields: 32 (28 populated-expected, 4 null-expected); reconciles exactly with the four cells plus omitted/ambiguous: True.
Open (unscored) facts, reported separately: 165.
Excluded-from-main-cells note: omitted = no matching record at all (field never extracted); ambiguous = more than one record claimed this field name, so no single value can be judged correct or wrong without guessing which one the model meant. The 4 rates derived only from the main cells (verified_precision, verified_error_rate, false_acceptance_rate, error_interception_rate) are therefore conditional on classifiable extraction outputs only -- they do not represent omitted or ambiguous fields, which are real extraction failures counted in excluded_from_main_cells, not folded into these rates' denominators and not implied to be covered by them.

| Cell | Count |
| --- | ---: |
| correct_and_verified | 3 |
| correct_and_not_verified | 18 |
| incorrect_and_verified | 0 |
| incorrect_and_not_verified | 11 |
| omitted | 0 |
| ambiguous | 0 |

- Raw accuracy: 65.62% ((correct_and_verified + correct_and_not_verified) / total_keyed_fields -- includes omitted and ambiguous fields as failures; this is the only one of the 8 rates computed over every keyed field, not just the classifiable ones.)
- Verified precision: 100.0% (correct_and_verified / (correct_and_verified + incorrect_and_verified) -- of fields this run actually verified; conditional on verified+classifiable fields existing, null if none were verified.)
- Verified error rate: 0.0% (incorrect_and_verified / (correct_and_verified + incorrect_and_verified) -- same denominator as verified_precision.)
- False acceptance rate: 0.0% (incorrect_and_verified / (incorrect_and_verified + incorrect_and_not_verified) -- of classifiable incorrect fields only; null if there were none.)
- Error interception rate: 100.0% (incorrect_and_not_verified / (incorrect_and_verified + incorrect_and_not_verified) -- same denominator as false_acceptance_rate.)
- Correct-output withholding rate: 85.71% (correct_and_not_verified / (correct_and_verified + correct_and_not_verified) -- of classifiable correct fields only.)
- Verification coverage: 9.38% ((correct_and_verified + incorrect_and_verified) / total_keyed_fields.)
- Correct verified yield: 9.38% (ceiling given null-expected fields: 87.5%; correct_and_verified / total_keyed_fields -- see correct_verified_yield_ceiling; a null-expected field can never contribute to the numerator.)

## Cost (hosted token-rate reference estimate, not confirmed billed cost)

- Total: $0.02750295
- Per verified fact, including open: $0.00105781 (n=26)
- Per keyed verified field: $0.00916765 (n=3)
- Per correct keyed verified field: $0.00916765 (n=3)
- A call with call_status.complete == False contributes no usage data and so no cost to this estimate for that call -- it is excluded, not free. 2 of 6 pages here had at least one incomplete call.
- Latency: typical 14.725s, worst 22.662s, range [6.528, 22.662], count 6
