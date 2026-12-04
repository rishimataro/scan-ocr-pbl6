# F01 — Research asset provenance and reproducible validation foundation

Status: implementation authorized by user26/11/2026; no training. Source requirements: FR18/NFR08/NFR11; foundations of FR08/FR11/FR14, TC-AI02/TC-C01/TC-IR01; WBS T001 residual/T002 and narrow T012 contract defects.

1. Inventory originalM4, selected DocLayNet M4 and inherited Stage3 VietOCR using measured SHA/size/config/vocab and known parent lineage. Preserve binaries/data; missing or unknown provenance/rights is explicit.
2. Read-only verifier rejects missing/corrupted/traversing artifacts and incompatible config/vocab before model loading. Restoration inference loads restricted trusted state dicts strictly; no unsafe fallback or download.
3. Record exact CPU environment and dependency consistency, separating current snapshot from fresh-install/GPU validation. Add only small contract/test dependencies needed by F01; preserve ML versions.
4. Repair audited C05–C08: CSV column alignment, ExportCreate/Metric semantics consistent with existing SQL, IR parent cycles/polygon/cell bounds/failed-page warnings. Do not change SQL, public IDs, scoring protocol or domain API.
5. Regenerate canonical generic notebook from current source after preserving original bytes; no execution or changes to named S0/S1/research-result notebooks.
6. Provide a combined nontraining verification CLI, negative tests, actual restricted tiny model smoke and changed-core coverage. Actual data/weights untouched; logs avoid OCR content/secrets.

Acceptance: all selected safe tests and contract/manifest CLI checks pass; SHA/config/vocab mismatches fail; previous notebook drift repaired with old bytes preserved; before/after protected evidence matches. Coverage target≥80% for changed core, not a claim of repository-wide coverage. Real licensed sample/GPU portability require separate explicit evidence; if unavailable mark BLOCKED/NOT_EXECUTED rather than fabricate.

Out of scope: training/fine-tuning, independent metric normalization changes, dataset relabel/split changes, full API/database/queue/UI/export implementation, release/deployment and external writes.

Plan: [implementation plan](../../docs/superpowers/plans/2026-11-26-f01-research-foundation.md). Historical audit remains immutable evidence of pre-F01 state. `.specify` scaffold is preserved; this feature adds scoped artifacts without reinitializing governance.
