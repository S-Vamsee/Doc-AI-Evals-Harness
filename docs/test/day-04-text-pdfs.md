# Day 4 test — three live runs with printed labels switched on

Date: 2026-11-29. Environment: live-dev. Model: `deepseek/deepseek-v4-flash-0731` on
OpenRouter, temperature 0, reasoning off, providers not pinned. 15 development text PDFs,
79 answer-key fields. Provider-reported cost: $0.0089, $0.0086 and $0.0085.

## Four scores per run

| | Run 1 | Run 2 | Run 3 |
| --- | --- | --- | --- |
| Value correct | 77 / 79 | 77 / 79 | 77 / 79 |
| Quote found on the page (of 74 answers that are not "not printed") | 72 / 74 | 72 / 74 | 72 / 74 |
| Quote supports the value (of those found) | 48 / 72 | 48 / 72 | 48 / 72 |
| Verified | 48 / 79 | 48 / 79 | 48 / 79 |
| **Verified but wrong** | **0** | **0** | **0** |

The three runs gave the same answers on every field, although the calls were served by
seven different companies (Cohere, DeepInfra, Nebius, Venice, Wafer, DigitalOcean,
Mancer 2), changing from call to call.

## A false success found and fixed

On the first pass, all three runs verified `receipt_002.order_number = "NV-10482"`. The page and
the key say `#NV-10482`, and the key marks the prefix as part of the identifier. The quote
`Order #NV-10482` held the label and the characters, so the check accepted it.

Fix: an identifier is supported only when it is the whole printed identifier; only spaces,
brackets, quote marks or sentence punctuation may surround it. The saved replies of all three
runs were re-checked offline with the fix (no new model calls): the field is now uncertain,
and no answer is verified while wrong. The scores above are after the fix.

## Where the 79 fields went (each run)

- 48 verified, all correct. This includes the five fields given the new checks: the old and
  new expense caps and the new acceptance window (role words), and 2024 gross profit and net
  income (row and column).
- 5 correct "not on the page" answers: nothing to verify.
- 2 wrong values, both left uncertain: the order number above, and `w2_001.tax_year = 2026`,
  which the model inferred rather than read.
- 24 correct but not verified:
  - 13 have no printed label (owner rule: always uncertain);
  - 5 are W-2 boxes whose labels are in the page image, not its text;
  - 4 are notice-table cells under a column header (not yet covered by the table check);
  - 2 are list fields on `form_library_001`, whose quotes left out the label "Membership
    type" / "Interests" and printed the options with wide spacing.

Of the 51 answers the label checks can judge, 48 correct answers were verified, 1 wrong
answer was caught, and 2 correct answers were missed (the two lists).

## Incomplete page

Run 3 marked `w2_001` incomplete: the open-facts reply used a fact kind, "address", that the
schema does not allow, so those two facts were rejected. The keyed answers were unaffected
and still scored. Counted as a failure, not dropped.

## Not yet covered

The table check has only been tried on one statement layout (two year columns). Notice tables
are next. Labels are per document and do not carry over to new documents.

## After the five new kinds of evidence (same saved replies, re-checked offline)

| | Run 1 | Run 2 | Run 3 |
| --- | --- | --- | --- |
| Value correct | 77 / 79 | 77 / 79 | 77 / 79 |
| Verified | 67 / 79 | 67 / 79 | 67 / 79 |
| Verified but wrong | 0 | 0 | 0 |

Verified by kind, each run: label 43, letterhead 7, table cell 5, image label 5, role word 3,
label above 2, only date 2.

Still not verified (correctly): the filing's company name (on the ninth line of a cover page),
the library form's title (second line, not the letterhead), the notice's issuer (second line)
and date (the page prints three dates), and the notice's first affected area (a column-header
field with no row label to its left).

## Fresh live run with all Day 4 rules (29 Nov)

One new live run, not a re-check: 77 of 79 correct, all 74 answered quotes found on the page,
67 verified, 0 verified but wrong, no incomplete pages. Evidence kinds and the 5 correct but
unverified fields were the same as in the offline re-check. Served by Wafer, Nebius, Cohere
and Venice. Provider-reported cost: $0.0106.

## Corrections (29 Nov)

- The 67 of 79 was first reported before the owner had approved 21 field settings
  (letterhead, only date, image label and the notice table). The owner approved all 21,
  unchanged, on 2026-11-29. They are listed in `data/printed_labels.json`.
- The evidence rules were built on the same 15 documents they are scored on, so every figure
  here is a development figure. Only documents never used for building can test them.
- The image-label check crashed on a computer without Tesseract, and the GitHub test run
  failed. A missing OCR program now leaves the fact uncertain.
