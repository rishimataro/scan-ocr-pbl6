# VietOCR ESP32 Long-Line Stage 4 Implementation Plan

> **For agentic workers:** use superpowers:executing-plans to implement this plan task-by-task. Do not modify Stage 3 checkpoints or the source dataset.

**Goal:** Create a separate resumable Colab run that continues from the best Stage 3 checkpoint and trains/evaluates long ESP32 text without dropping the longest labels.

**Architecture:** A Colab training notebook validates the Stage 3 checkpoint and existing Drive dataset snapshot, trains on all train labels with wider image inputs and a longer decoder, and saves resumable state to a new Drive run. A separate evaluation notebook compares Stage 3 decoder/preprocessing variants with Stage 4 on the untouched ESP32 test set and V17 validation pack.

**Tech Stack:** Jupyter notebooks, Python, PyTorch/VietOCR 0.3.13, Google Colab and Google Drive.

**Spec:** `docs/superpowers/specs/2026-11-20-vietocr-long-line-stage4-design.md`

## Global Constraints

- Source only from the verified Stage 3 best checkpoint; no pretrained fallback.
- Keep the inherited vocabulary and fail visibly if current dataset text is OOV.
- Include every train/validation/test label up to the safety limit of 160; current dataset maximum is 140.
- Use `image_max_width=1408` and `max_seq_length=160` consistently for Stage 4 train and validation.
- Never parse test annotations in the training notebook or use test metrics for checkpoint selection.
- Store Stage 4 artifacts under `trained_vietocr/esp32_stage4/esp32_n2_long_from_stage3_v1` on Drive.

## Review Focus

- Missing or mismatched Stage 3 metadata/hash must stop before model load.
- Any label beyond max length or outside vocab must be reported and stop, not silently filter.
- Resume signature must include source hash, dataset hash, width, decode length and hyperparameters.
- Test coverage must be exactly 951 crops across 317 logical lines; long samples must not be excluded.
- Compare both all-validation and long-validation CER because only 39 unique validation lines are at least 100 characters.

---

### Task 1: Long-line Stage 4 fine-tuning notebook

**Files:**
- Create: `notebooks/vietocr_finetune_esp32_from_v17/03_VietOCR_long_line_finetune_from_Stage3_Colab.ipynb`

- [x] Validate Stage 3 run ID/signature/checkpoint hash and dataset snapshot hash.
- [x] Use all 986 train and 185 validation lines, all three variants; keep test annotation unopened.
- [x] Set max label/decode length 160 and image max width 1408; assert zero OOV and zero dropped rows.
- [x] Save per-epoch weights and resumable model/optimizer/scheduler/RNG state to the new Stage 4 Drive run.
- [x] Select using `0.5 * aggregate_validation_CER + 0.5 * validation_CER_for_length_ge_100`; save both components.
- [x] Validate notebook JSON and statically inspect the training cell structure and data flow.

### Task 2: Full-length post-training evaluation

**Files:**
- Create: `notebooks/vietocr_finetune_esp32_from_v17/04_Evaluate_LongLine_Stage3_vs_Stage4_Colab.ipynb`
- Modify: `notebooks/vietocr_finetune_esp32_from_v17/README.md`

- [x] Compare Stage 3 at decode 128, Stage 3 at decode 160, and Stage 4 at width 1408/decode 160.
- [x] Evaluate all 317 ESP32 test lines / 951 crops with 100% label coverage; report variant and length groups.
- [x] Evaluate the saved V17 validation pack for cross-domain retention.
- [x] Save metrics and prediction CSVs under the Stage 4 Drive run and document the resume/evaluation order.
- [x] Validate notebook JSON, paths, expected coverage, and training/test isolation; local Python AST execution is unavailable in this environment.
