# Document AI Evals Harness

A Python framework for checking how reliable AI-generated document extractions actually are.

## Why I built this

While working with OCR and document extraction, I noticed that getting an AI model to extract information from a PDF wasn't necessarily the hardest part. The harder part was figuring out whether the extracted information was correct.

A model could return a well-structured response with the wrong value, and there wasn't always an obvious way to catch it, especially when working with documents that didn't have labelled answers.

That got me thinking:

- What if every extracted value had to carry evidence from the original document?
- Could code independently check that evidence instead of relying entirely on another AI model?
- How much could we verify without already knowing the correct answers?

I started building this harness to explore those questions and measure where this approach works and where it breaks.

## A simple example

Say we have an invoice containing:

| Field | Amount |
|---|---:|
| Subtotal | $1,000 |
| Tax | $80 |
| Total payable | $1,080 |

An AI model extracts the total payable as $1,000.

The amount exists in the document, but it's associated with the wrong field. Simply checking whether the number appears somewhere in the PDF isn't enough.

The harness checks the extracted value, its supporting quote and available source context before assigning a verification status.

It cannot reliably catch every contextual error yet. Understanding these limitations is part of the research.

## How it works

```mermaid
flowchart TD
    A[PDF Document] --> B[Text Extraction / Available OCR]
    B --> C[LLM Extraction]
    C --> D[Extracted Values + Source Evidence]
    D --> E[Code-Based Verification]
    E --> F[Verified]
    E --> G[Uncertain]
    E --> H[Failed]
    F --> I[Evaluation Report]
    G --> I
    H --> I
    J[Ground Truth - When Available] --> I
```

Instead of accepting everything the model returns, each extracted fact receives one of three statuses:

- **Verified:** The implemented verification checks passed.
- **Uncertain:** There isn't enough reliable evidence to accept the result.
- **Failed:** A validation or processing check failed.

When ground truth is available, the harness also measures whether those verification decisions were correct.

For unlabelled documents, it reports evidence and validation signals without claiming to know the actual extraction accuracy.

## What I've built so far

Phase 1 focuses on building and evaluating the verification framework itself.

- Structured document extraction with supporting quotes and page references.
- Deterministic evidence and value verification.
- Independent OCR cross-checks where available.
- Field-level failure reasons and missing-field detection.
- Basic document prompt-injection safeguards.
- Evaluation against human-validated answer keys.
- Separate development and held-back datasets.
- Dataset integrity checks using SHA-256 fingerprints.
- Reproducible evaluation reports from saved model responses.
- Token usage, estimated API cost and latency reporting.

## Phase 1 results

I ran two controlled evaluations using DeepSeek Flash without changing the extraction or verification configuration between them.

| Metric | Development | Held-back |
|---|---:|---:|
| Documents attempted | 20 | 7 |
| Expected fields | 103 | 44 |
| Fields scored | 103 | 32 |
| Correct extractions | 101 | 21 |
| Extraction accuracy | 98.06% | 65.62% |
| Correctly verified fields | 79 | 3 |
| Incorrectly verified fields | 0 | 0 |
| Estimated API cost | $0.0305 | $0.0275 |
| Run status | Complete | Incomplete |

**390 offline tests passed, with one known expected failure.**

The held-back run was incomplete because two scanned documents lacked OCR fallback support, and two exploratory extraction calls exceeded their output-token limits.

The results are based on the fields that could be scored. They are not a claim of universal accuracy or production readiness.

## What I learned

One of the more interesting findings was that extraction accuracy and verification coverage are two different things.

A model can extract the correct answer, but the verification layer might still be unable to establish enough evidence to accept it.

I also encountered problems within the evaluation framework itself. One reporting bug incorrectly mixed requested field extractions with exploratory extractions, causing correct answers to be classified as ambiguous.

I corrected the reporting logic, added regression tests and regenerated the reports from the original saved responses without making additional model calls.

Both versions of the reports are preserved in the repository.

## Tools used

Python · PyMuPDF · DeepSeek · Qwen3-VL · Ollama · Pytest · JSON · Git

## Getting started

Install dependencies:

```bash
pip install -r requirements.txt
```

Run the offline tests:

```bash
python scripts/environments.py offline -q
```

Run the development evaluation after configuring model credentials:

```bash
python scripts/environments.py live-dev -- --development
```

Live evaluations require API access and may incur charges.

## Evaluation reports

- [Development evaluation](results/dev_report_v2.json)
- [Held-back evaluation](results/hb_report_v2.json)
- [Original development report](results/dev_report.json)
- [Original held-back report](results/hb_report.json)

Private held-back documents, answer keys and raw live responses are excluded from the public repository.

## Current limitations

The framework still struggles with unfamiliar scanned documents, contextual field attribution, low verification coverage on unseen documents and certain prompt-injection patterns.

Evidence matching alone cannot establish factual correctness.

The current dataset is also too small to draw broad conclusions about generalization. Reported API costs are estimates rather than confirmed billing.

## Project status

**Phase 1 completed.**

The verification framework, controlled evaluations and results reconciliation are complete. This repository represents the research baseline, including the things that worked and the things that didn't.
