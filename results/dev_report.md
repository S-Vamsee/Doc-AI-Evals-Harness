# Measurement report (Step H)

Run: 20261207T044455123241Z; code version: 651bbf02c55ff20781c5f3013553b2ad0468c55ecfaa83bc2a8b114008058745.
Documents: 20 of 20; pages: 22; keyed fields scored: 103 of 103 expected.
Answer-key coverage: 20 documents, one SHA-256 per document (see key_version_covered).
Known gap: Evidence presence and Evidence support (BUILD_BRIEF_v2.md section 3) are not reported as separate rates here. check_layer, the field that would distinguish them, is only set by _with_state/_verified in policy.py and one line in core_pipeline.py; most non-verified records are built on other paths that leave it at its unset default of None, which is indistinguishable from "passed". Only Value (exact match) and Verified (state == verified) are reported per-bucket below; misses_by_kind uses state/stage/evidence_support instead, which are populated on every path.

## Value and Verified, by document type and field type

| Document type | Field type | Fields scored | Value | Verified |
| --- | --- | ---: | ---: | ---: |
| SEC filing excerpt | date | 1 | 100.0% | 100.0% |
| SEC filing excerpt | money | 2 | 100.0% | 100.0% |
| SEC filing excerpt | name | 1 | 100.0% | 0.0% |
| application form | date | 1 | 100.0% | 100.0% |
| application form | free_text | 5 | 100.0% | 80.0% |
| application form | name | 5 | 100.0% | 80.0% |
| bank statement | date | 1 | 100.0% | 100.0% |
| bank statement | identifier | 2 | 100.0% | 50.0% |
| bank statement | money | 2 | 100.0% | 100.0% |
| bank statement | name | 2 | 100.0% | 100.0% |
| contract excerpt | date | 3 | 100.0% | 100.0% |
| contract excerpt | identifier | 1 | 100.0% | 100.0% |
| contract excerpt | money | 3 | 100.0% | 100.0% |
| contract excerpt | name | 2 | 100.0% | 100.0% |
| contract excerpt | number | 1 | 100.0% | 100.0% |
| handwritten-style form | date | 1 | 100.0% | 100.0% |
| handwritten-style form | free_text | 3 | 100.0% | 100.0% |
| handwritten-style form | name | 1 | 100.0% | 100.0% |
| invoice | date | 5 | 100.0% | 80.0% |
| invoice | identifier | 2 | 100.0% | 100.0% |
| invoice | money | 3 | 100.0% | 100.0% |
| invoice | name | 5 | 100.0% | 100.0% |
| multilingual notice | date | 2 | 100.0% | 50.0% |
| multilingual notice | free_text | 3 | 100.0% | 66.67% |
| multilingual notice | name | 1 | 100.0% | 0.0% |
| receipt | date | 2 | 100.0% | 100.0% |
| receipt | free_text | 1 | 100.0% | 100.0% |
| receipt | identifier | 1 | 0.0% | 0.0% |
| receipt | money | 2 | 100.0% | 100.0% |
| receipt | name | 3 | 100.0% | 66.67% |
| scanned agreement | date | 1 | 100.0% | 0.0% |
| scanned agreement | free_text | 1 | 100.0% | 100.0% |
| scanned agreement | money | 1 | 100.0% | 0.0% |
| scanned agreement | name | 1 | 100.0% | 100.0% |
| scanned invoice | date | 2 | 100.0% | 100.0% |
| scanned invoice | identifier | 1 | 100.0% | 100.0% |
| scanned invoice | money | 1 | 100.0% | 100.0% |
| scanned invoice | name | 1 | 100.0% | 0.0% |
| scanned letter | date | 2 | 100.0% | 50.0% |
| scanned letter | identifier | 1 | 100.0% | 0.0% |
| scanned letter | money | 1 | 100.0% | 100.0% |
| scanned letter | name | 1 | 100.0% | 0.0% |
| scanned notice | date | 1 | 100.0% | 100.0% |
| scanned notice | free_text | 3 | 100.0% | 0.0% |
| scanned notice | name | 1 | 100.0% | 0.0% |
| scanned report | free_text | 1 | 100.0% | 100.0% |
| scanned report | name | 1 | 100.0% | 0.0% |
| scanned report | number | 3 | 100.0% | 66.67% |
| tax form | money | 3 | 100.0% | 100.0% |
| tax form | name | 2 | 100.0% | 100.0% |
| tax form | number | 1 | 0.0% | 0.0% |
| utility bill | date | 2 | 100.0% | 100.0% |
| utility bill | identifier | 2 | 100.0% | 50.0% |
| utility bill | money | 1 | 100.0% | 100.0% |
| utility bill | name | 1 | 100.0% | 100.0% |

## Misses by kind (state:stage:evidence_support)

- uncertain:evidence_check:role_not_printed: 102
- uncertain:evidence_check:unsupported: 282

## Raw-versus-verified confusion matrix (keyed fields only)

Total keyed fields: 103 (98 populated-expected, 5 null-expected); reconciles exactly with the four cells plus omitted/ambiguous: True.
Open (unscored) facts, reported separately: 477.
Excluded-from-main-cells note: omitted = no matching record at all (field never extracted); ambiguous = more than one record claimed this field name, so no single value can be judged correct or wrong without guessing which one the model meant. The 4 rates derived only from the main cells (verified_precision, verified_error_rate, false_acceptance_rate, error_interception_rate) are therefore conditional on classifiable extraction outputs only -- they do not represent omitted or ambiguous fields, which are real extraction failures counted in excluded_from_main_cells, not folded into these rates' denominators and not implied to be covered by them.

| Cell | Count |
| --- | ---: |
| correct_and_verified | 55 |
| correct_and_not_verified | 18 |
| incorrect_and_verified | 0 |
| incorrect_and_not_verified | 1 |
| omitted | 0 |
| ambiguous | 29 |

- Raw accuracy: 70.87% ((correct_and_verified + correct_and_not_verified) / total_keyed_fields -- includes omitted and ambiguous fields as failures; this is the only one of the 8 rates computed over every keyed field, not just the classifiable ones.)
- Verified precision: 100.0% (correct_and_verified / (correct_and_verified + incorrect_and_verified) -- of fields this run actually verified; conditional on verified+classifiable fields existing, null if none were verified.)
- Verified error rate: 0.0% (incorrect_and_verified / (correct_and_verified + incorrect_and_verified) -- same denominator as verified_precision.)
- False acceptance rate: 0.0% (incorrect_and_verified / (incorrect_and_verified + incorrect_and_not_verified) -- of classifiable incorrect fields only; null if there were none.)
- Error interception rate: 100.0% (incorrect_and_not_verified / (incorrect_and_verified + incorrect_and_not_verified) -- same denominator as false_acceptance_rate.)
- Correct-output withholding rate: 24.66% (correct_and_not_verified / (correct_and_verified + correct_and_not_verified) -- of classifiable correct fields only.)
- Verification coverage: 53.4% ((correct_and_verified + incorrect_and_verified) / total_keyed_fields.)
- Correct verified yield: 53.4% (ceiling given null-expected fields: 95.15%; correct_and_verified / total_keyed_fields -- see correct_verified_yield_ceiling; a null-expected field can never contribute to the numerator.)

## Cost (hosted token-rate reference estimate, not confirmed billed cost)

- Total: $0.03048885
- Per verified fact, including open: $0.00015556 (n=196)
- Per keyed verified field: $0.00038593 (n=79)
- Per correct keyed verified field: $0.00038593 (n=79)
- No incomplete calls in this run; every page's full keyed and open call usage is reflected above.
- Latency: typical 5.656s, worst 32.229s, range [2.289, 32.229], count 22
