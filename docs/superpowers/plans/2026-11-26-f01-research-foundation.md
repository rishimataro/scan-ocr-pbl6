# F01 Research Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Make existing model artifacts, environment, design contracts and generated notebook verifiable without training or changing research data.

**Architecture:** Keep current Python/FastAPI/model architecture. Add a local read-only asset manifest/verifier and explicit nontraining verification commands; repair only audited validation and notebook parity defects. Existing audit reports remain historical evidence.

**Tech Stack:** Python 3.12 local CPU, unittest, PyYAML, PyTorch/VietOCR, JSON Schema; no new application service.

**Spec:** [F01 scope](../../audit/IMPLEMENTATION_ROADMAP.md), [gap/conflicts](../../audit/SPECIFICATION_GAP_ANALYSIS.md), [model audit](../../audit/AI_MODEL_AUDIT.md), [feature specification](../../../specs/001-f01-research-foundation/spec.md).

## Global Constraints

- User approved architecture/roadmap and F01 implementation on26/11/2026; no further implementation gate applies to this bounded feature.
- No training, optimizer steps, benchmark tuning, external writes, checkpoint/data mutations, Git reset/commit/push or stack/model architecture changes.
- Preserve all existing user modifications. Work in place because audited source/assets are uncommitted; save protected metadata and relevant SHA baseline before edits.
- Keep historical scores/normalization and independent test membership unchanged. Unknown rights/provenance stay explicit; do not infer commercial authorization.
- Narrow C05–C08 contract repairs align existing SRS/SQL; do not redesign IDs, profiles, API routes or SQL schema.
- Exact environment snapshot is observed, not a fresh-install portability guarantee. GPU/Colab validation remains unexecuted.
- Do not execute notebook cells or training test modules; use explicit nontraining test selection and measure changed core coverage separately.

## Review Focus

- Mismatched/missing/traversing model paths must fail before deserialization or download.
- Config/vocab/architecture mismatch must fail even when artifact bytes match an edited manifest.
- JSON-valid but semantically invalid IR/API data must fail, including cycles, geometry, spans, nulls and nonfinite metrics.
- Notebook sync must preserve research results/previous bytes and leave S0/S1 artifacts unchanged.
- Verification logs must distinguish real model smoke from accuracy/rights/GPU claims and exclude document text or credentials.

## Task1 — Asset manifest and restricted loading

**Files:** create `configs/research_assets.json`, `src/research_assets.py`, `tests/test_research_assets.py`; minimally modify `src/restore_model.py:load_model`.
**Interface:** manifest profiles carry actual checkpoint/config SHA,size, architecture/preprocessing/vocab/lineage/rights; CLI `python src/research_assets.py --manifest configs/research_assets.json --verify` returns JSON and nonzero on failure. No training or checkpoint write path.

- [x] Write behavior tests for missing/hash/path/config/vocab mismatches and restricted loader compatibility; observe RED.
- [x] Implement read-only path/hash/config verification and `weights_only=True` strict model loading, preserving current signatures and trusted artifact behavior.
- [x] Run tests GREEN, then verify actual manifest/checkpoints and tiny CPU inference without accuracy claims.

## Task2 — Contract-negative repairs

**Files:** modify `docs/requirements/contracts/validate_contracts.py`, ExportCreate/Metric only in `openapi.yaml`, `configs/eval_runs.template.csv`; create `tests/test_f01_contracts.py`.
**Interface:** import-safe `validate_semantics(ir)` and explicit CLI main; example fixtures stay valid. SRS and SQL remain semantic authority for audited C05–C08 defects.

- [x] Add valid and negative IR/API/CSV tests; demonstrate failures against audited implementation.
- [x] Implement explicit validation errors, parent cycles/geometry/table containment/failed-page warnings, conditional export/metric rules and correctly aligned23-column CSV.
- [x] Run unittest plus actual contract CLI; confirm valid IR,35 component examples and38 operations without DB/runtime claims.

## Task3 — Notebook packaging parity

**Files:** `notebooks/PBL6_Colab_VietOCR_Scan.ipynb`, notebook parity tests; change builder only if needed.
**Interface:** canonical generic notebook matches `builder.build()` and embedded current modules; S0/S1 named snapshots remain independent.

- [x] Reproduce existing parity failure; retain safety/archive tests.
- [x] Preserve old notebook bytes+SHA under ignored `outputs/f01/notebook-before/` before regeneration; never execute cells.
- [x] Regenerate only canonical generic artifact, verify source packaging and all notebook tests GREEN.

## Task4 — Environment and combined verification

**Files:** create `src/f01_environment.py`, `scripts/verify_f01.py`, related tests, `requirements/f01.txt`, observed CPU snapshot and `docs/development/F01_FOUNDATION.md`; create scoped feature spec/tasks.
**Interface:** environment inspection reports exact versions/missing requirements/duplicates and validates an explicit lock; combined CLI selects only nontraining tests and returns an evidence JSON status. Artifact verification precedes optional explicit smoke.

- [x] Write failing tests for missing packages, lock/version mismatch, incomplete manifest/verification failure and safe runner selection.
- [x] Add minimal environment inspection/runner; install only necessary small validation/test dependencies when permitted; never upgrade ML stack to satisfy a lock.
- [x] Record observed transitive snapshot and CPU compatibility results; mark fresh-install/GPU/real licensed sample gates honestly.
- [x] Run combined validation, changed-core coverage, safe regression tests and real-checkpoint tiny CPU smokes; compare protected metadata and4 checkpoint hashes against baseline.
- [x] Independent code/security review, address material findings, update feature task/evidence ledger. No automatic commit.

## Decisions and deferred work

Worktree creation would omit untracked research inputs unless copied; no checkout/stash/history mutation is used. Existing audit test failure is the notebook defect explicitly in F01 scope, not a reason to stop again. Current metrics and model family are unchanged. F02 dataset/GT, complete IR product implementation, API/DB/jobs/UI and GPU training are excluded.

Licensed real-page smoke is conditional: use only a sample with verifiable permission and suitable provenance; otherwise record BLOCKED and supply clearly labeled synthetic runtime evidence. A blocked optional resource gate cannot be reported as passed.

## Execution record

Implemented task1–4 with98/98 selected nontraining tests and88% scoped branch-inclusive coverage. Actual CPU tiny smoke used originalM4, selectedM4 and inheritedStage3 with restricted loading. Licensed real-page, fresh-install and GPU gates remain BLOCKED/NOT_EXECUTED as recorded in docs/development/F01_FOUNDATION.md. No checkpoint/data/training/source-history mutation; narrow loader/contracts/notebook repairs only. Independent review findings were corrected and rechecked. No automatic commit.
