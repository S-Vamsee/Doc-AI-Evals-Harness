# Day 6 test — scanned pages get a second, independent reading

Date: 2026-12-01. Environment: offline / local models only. No OpenRouter calls were made and
nothing was spent; Qwen (vision) and Tesseract both run on this machine for free. Tests:
`tests/test_day6_scans.py`, `tests/test_scan_evidence.py`.

## What changed

Rule 4 in `AGENTS.md` says a value checked only against the same model's own transcription
stays uncertain; it becomes verified only when an independent reading agrees. The checker for
this (`verify_scan_record`) already existed but was never called: every scanned fact was
unconditionally marked uncertain. It is now wired into the live pipeline:

1. For a scanned page, Tesseract reads the actual rendered page image, independently of Qwen.
2. A fact is **verified** only when the quote appears in both the vision transcription and the
   Tesseract words, at the same place on the page, and the value is supported by the quote.
3. If Tesseract cannot run (missing program or language data), every scanned fact on that page
   stays uncertain with a named reason, and a warning is recorded; the run does not crash.
4. The box of a verified scan fact is computed from Tesseract's own word boxes, never trusted
   from the model's claimed box.

New evidence kind: `independent_ocr`.

## Tests

8 new tests, all passing: both readings agree → verified; the vision reading invents a value
Tesseract does not see → uncertain; a null or inferred fact is never verified; the manifest and
result record which independent reader was used; Tesseract missing → named uncertain reason and
a warning, run stays complete; a model cannot smuggle in a box.

Each new safeguard was switched off once to confirm its test catches the regression:

- Turning off the Tesseract-unavailable branch: caught by the first run of the new test, which
  then showed the test itself was too loose (it accepted the generic "no independent reading"
  message as if it were the specific "Tesseract is not installed" message, because both
  happen to contain the word "tesseract"). The test was tightened to require the exact wording,
  and then correctly failed when the branch was removed.
- Turning off the single-match requirement in `verify_scan_record` itself: 3 existing tests in
  `test_scan_evidence.py` and 1 new test failed, as expected.

Full suite: 346 passed, 1 known gap (unchanged from Day 5).

## Real run on the 5 development scans

Not a live-model run: each document's real answer-key values were sent back as a made-up reply,
with a quote written the way a model would plausibly phrase it (the printed line containing the
label and the value, copied from the actual Qwen transcription). This tests the **evidence
check** against the real pages and the real two readers — not the paid model, which is reserved
for the single run after Day 10.

| | Count |
| --- | --- |
| Fields | 24 |
| Correct (by construction) | 24 |
| Verified | 11 |
| Verified but wrong | **0** |

By field, not verified, and why:

| Field | Reason |
| --- | --- |
| `vendor_name`, `issuer_name`, `organization_name` | No relation word in the quote: printed names carry no label at all. Scans have no approved-label list yet (see Known gaps). |
| `reference_number` | Same: "Ref: BHS/MC/2026/118" shares no word with `reference_number`. |
| `block_a_water_off_date/start/end` | Table row quote shares no word with any of the three relation names. |
| `signer_name` | Signature line carries no label. |
| `effective_date` | The sentence giving the new charge and its date never uses the word "date". |
| `agreement_date` | "25th day of September 2026" is not matched by any of the date patterns the value-support check tries (ordinal "day of" phrasing is not one of them). This is a pre-existing gap in `value_supported_by_quote`, not specific to scans. |
| `monthly_licence_fee`, `days_open`, `printed_book_loans` | Tesseract's OCR of the real page did not return one matching contiguous span for the quote at the claimed place (likely tokenisation of a number next to punctuation). |

An early version of this test used the bare value as its own quote; that produced 2
verified-but-wrong fields, traced to the probe script itself (a raw number has no currency
marker, so it failed the answer key's marker check even though the number was right) — not a
pipeline bug. Fixed in the probe, not in the pipeline.

## Timing

Tesseract alone, per page, on this machine: 0.93–1.14 seconds, 196–235 words. Free and local;
no cost to report.

## Known gaps

- **Scans have no approved printed-label list.** Text PDFs get the strong Day 4/5 label check
  (a label must start its line, the value must come right after it, it must not give another
  value elsewhere). Scans still use the older, weaker lexical role-word check: a relation word
  must simply appear somewhere in the quote. That is why names, references, and table rows stay
  uncertain even when correct. Extending the stronger label check to scans is the next scan task,
  and needs your approval of a label list the way the 15 text PDFs got one.
- The ordinal date gap ("25th day of" instead of "25 September") is general, not scan-specific,
  and is left open rather than patched quickly.
- No live model has read any scanned page yet. That is reserved for the single run after Day 10.
