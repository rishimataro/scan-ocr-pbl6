# AGENTS.md — Intelligent Document Digitization

## Mandatory rules
- Read PRODUCT_SPECIFICATION.md, docs/PRD.md, docs/SRS.md, docs/SDD.md, docs/AI_SPEC.md, docs/DATASET_SPEC.md, docs/EXPERIMENT_SPEC.md and contracts/ before modifying code.
- Preserve NAFNet_M4 and VietOCR existing assets. Inventory repo, config, checkpoint SHA, vocab and dataset rights, run tests and strict checkpoint smoke. Missing artifacts block real inference claims. Never guess M4 architecture.
- Do not replace VietOCR with cloud OCR or LLM. DB detector, layout and table are independent; table text still goes through VietOCR.
- All design parameters are PROPOSED until validation; no fabricated training logs, metrics, screenshots, fake endpoints or silent model stubs. Fixtures only in tests, visibly labeled.
- Keep raw images/text immutable; corrections create revisions. Canonical coordinates and transform provenance; JSON Schema plus semantic validation.
- Do not train/tune on independent test. Group split by source and duplicates. NFC, micro CER full page before user corrections, count missed pages.
- Native DOCX paragraphs and merged tables; no whole-page image masquerading as editable export.
- Local-first, owner authorization, no PII in logs, no external data transfer without consent. Audit dataset/model rights.

## Implementation order
Use docs/TASKS.md and contracts/tasks.csv. T001–T005 audit and benchmark; T006–T014 adapters/IR/pipeline; T015–T016 export; T017–T023 API/UI; T024–T027 integration, independent evaluation, security and release. Implement smallest vertical slice. Respect dependencies, register ADR for breaking changes.

## Workflow / Definition of Done
1. Inspect existing repo, run existing tests, plan limited diff; preserve checkpoint originals.
2. Implement types/contracts first; write unit, contract, integration and negative tests. Use exact pinned versions only after compatibility smoke.
3. Run actual tests; record commands/results and blockers. For model tasks attach manifest and real smoke output, not invented metrics.
4. PR with task/FR/TC refs; Conventional Commits, review, lint/types, migration, no secrets or raw PII.
5. Confirm acceptance, update docs and ADR. Never change frozen test, metric normalization, architecture or models without explicit review.

If missing weights/source/log, write UNKNOWN, use test-only fixture and stop real model deployment. No claim of >90% until locked independent test meets CER<0.10.
