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

What it does not do yet: notice tables still use the older "column header" status and stay
uncertain; they have their own layout and need their own test. Labels are per document, so
they do not carry over to new documents; a per-field word list is the planned next step.
