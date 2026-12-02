# Day 5 test: pinned providers (in progress)

Date: 2026-11-29. Four endpoints pinned with fallback off: Cohere (fp8), Nebius (fp8),
Wafer (nvfp4), Relace (fp4). Planned: 10 rounds each on the 15 development text PDFs.

**Not a finished study.** OpenRouter credit ran out during round 3 (error 402), and most later
calls were refused. Only rounds 1 and 2 (8 runs) are complete for all four providers.

| Rounds 1-2 | Cohere | Nebius | Wafer | Relace |
| --- | --- | --- | --- | --- |
| Value correct | 154/158 | 154/158 | 154/158 | 154/158 |
| Verified | 134/158 | 134/158 | 134/158 | 134/158 |
| Verified but wrong | 0 | 0 | 0 | 0 |
| Incomplete pages | 0 | 0 | 2 | 4 |

Counted by distinct field, because repeats gave identical answers and are not new evidence:
0 of 67 verified fields wrong (95% range 0-5.4%); 2 of 7 unverified fields wrong
(8.2-64.1%). The ranges do not overlap, but only 7 fields were unverified and the
rules were built on these documents, so this is a hint, not a result. No value changed between
runs or providers.

Wafer's incomplete pages came from a fact kind the schema does not allow; Relace's from replies
that were not readable JSON. Two rounds are too few to link either to compression.

Fixed here: refused calls were first counted as wrong answers and are now reported apart;
retries were not saved in results and now are (runs before this fix have none saved); the
analysis now counts distinct fields. The owner approved the pending label settings on 2026-11-29.
Before the rerun: OpenRouter credit.

## Update, 30 Nov

Rounds 3 to 10 are not being rerun. The owner decided on one live run after Day 10. With the
Day 5 rules, the saved Wafer pages that failed on the fact kind "address" are complete. Relace's
unreadable replies still fail, as they should.
