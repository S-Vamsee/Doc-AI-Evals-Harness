# Day 4 — printed labels, two-value checks, provider recording

Date: 2026-11-24 to 2026-11-29.

What was built:

- **Printed-label support check.** A fact is verified only when its quote also contains the
  owner-approved label printed for that field ("Total due", "Invoice no."). A right value
  quoted from the wrong line ("Subtotal", "Paid by card 380.00") stays uncertain.
- **Quotes that span lines.** A label printed on the line above its value ("Full Name*" then
  "Jane Jacobs") is found only when the lines are printed one after another, word for word.
  One fix in passing: a quote that wraps onto two lines used to look like two places on the
  page and was marked "occurs in multiple places".
- **Role words for sentences with two values.** "increased from 250.00 USD to 400.00 USD"
  holds the old and the new value under one label. The value must now come within three
  words after its role word: "from" for the old value, "to" for the new one.
- **Table cells by row and column.** For a value in a table, code checks the cell is on
  the same line as its row label and that its column header is the nearest header above it.
  "Net income 6,561 2,304" under columns 2024 and 2023: 6,561 is accepted for 2024, 2,304
  is not.
- **Which company served each call.** OpenRouter names the company that answered; each
  reply, result and the connection check now record it.

Files changed: `src/policy.py`, `src/printed_labels.py`, `src/model_config.py`,
`src/core_pipeline.py`, `src/model_check.py`, `run_eval.py`, `data/printed_labels.json`, tests
`test_day4_trick_cases.py`, `test_multiline_quotes.py`, `test_role_and_table_checks.py`,
`test_model_config.py`, `test_day2_invoice_replay.py`.

Decisions made, and who made them (the owner, in review):

- Fields with no printed label (shop names, letterhead names, some dates) are always
  uncertain. The answer key still scores them.
- A label printed on the line above its value counts.
- The label list for the 15 development text PDFs was checked line by line against the
  page text and approved. Scanned documents are approved separately on Day 6.
- The two old/new contract values, the new acceptance window, and the 2024 gross profit and
  net income get the role-word and table checks instead of being left uncertain.

How each check was tested: every check has a case it must accept and wrong-but-plausible
cases it must reject. Each check was then switched off to confirm the tests fail without it
(label check off: 6 failures; role words off: 4; column off: 2; row off: 3).

What it does not do yet: labels are per document, so they do not carry over to new documents;
a per-field word list is the planned next step. (Notice tables were added later the same day;
see below.)

## Addition, 29 Nov: five more kinds of evidence

Every verified fact now records which evidence proved it (`evidence_kind`):

| Kind | What code checks | Strength |
| --- | --- | --- |
| label | the owner-approved label is in the quote | strong |
| label_above | the line directly above the quote is a heading that starts with the label and prints no number | strong |
| role_word | label in the quote, and the value comes right after its role word ("from", "to") | strong |
| table_cell | the value's cell is on its row label's line and under its column header; optional order within a shared cell | strong |
| image_label | Tesseract reads the label in the page image directly above the value, starting at its left edge | strong, depends on OCR |
| letterhead | the value is the whole name on the page's first line that is not only document-type words, in the top fifth | weaker: position, not a word |
| only_date | the page prints exactly one date, and it is the value | weaker: position, not a word |

Also fixed: a one-line quote copied with the page text's wide gaps ("Larkfield Stationers <gap>
TAX INVOICE") is found, as long as no other printed words sit in the gaps. List answers are
supported when every item is printed in the quote in order.

Safeguards, each shown to matter by switching it off: letterhead ignores document-type lines
and names printed lower down (a customer); the label above must be a heading, so "TOTAL 380.00"
cannot lend its label to "Paid by card 380.00"; a table value must be the smallest run of
words, so "08:00 - 16:00" cannot stand in for "16:00"; a cell runs from its header's left
edge, so "2026" in the date column is not counted as the first time.

## Correction, 30 Nov (Day 5)

The "label" kind listed above was too weak: a planted sentence containing the label could
verify a wrong value. A label must now start its line or column, its value must come directly
after it, and the same label must not give another value on the page. See
`docs/test/day-05-bad-input.md`. The saved runs stay at 67 of 79 verified, none wrong.
