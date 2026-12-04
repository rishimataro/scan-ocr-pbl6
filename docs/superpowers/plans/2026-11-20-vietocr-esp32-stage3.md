# VietOCR ESP32 Stage 3 Implementation Plan

> **For agentic workers:** use superpowers:executing-plans to implement this plan task-by-task. Do not modify the source dataset or the Stage 2 checkpoint.

**Goal:** Create a reproducible local-to-Colab workflow to fine-tune the V17 best checkpoint on ESP32 line crops and evaluate it on an untouched test split.

**Architecture:** A local package notebook validates split/variant consistency and writes a ZIP. A Colab training notebook requires that ZIP and the exact V17 Stage 2 best checkpoint, saves resume state and best weights to Drive, and uses only train/validation rows. A separate Colab evaluation notebook compares Stage 2 and Stage 3 on the three ESP32 test variants and V17 validation.

**Tech Stack:** Jupyter notebooks, Python, PyTorch/VietOCR 0.3.13, Google Colab, Google Drive.

**Spec:** docs/superpowers/specs/2026-11-20-vietocr-esp32-stage3-design.md

## Global Constraints

- Keep the source split page-disjoint: train 986, validation 185, test 317 logical lines.
- Train on all three paired variants; do not use test labels for training or checkpoint selection.
- Require the exact V17 Stage 2 checkpoint; strict-load it and do not fall back to default VietOCR weights.
- Save dataset archive, per-epoch weights, latest resumable state, logs and metrics on Drive.
- Treat dataset labels as lightly noisy and report evaluation coverage.

## Review Focus

- Missing dataset ZIP or unsafe archive member: reject before extraction.
- Different labels or IDs across paired image variants: stop packaging.
- Split overlap by logical line or page: stop packaging.
- Missing/wrong Stage 2 run metadata or checkpoint checksum: stop before model construction.
- OOV labels or incompatible model output vocabulary: report and fail/skip under an explicit small coverage threshold; never change the vocabulary.

---

### Task 1: Package the local ESP32 dataset

**Files:**
- Create: notebooks/vietocr_finetune_esp32_from_v17/00_Package_n2_ocr_lines.ipynb

**Produces:** data/n2_ocr_lines_v1_for_drive.zip with crops, labels, line metadata, summary, label audit and a SHA-256 manifest. Validate each variant’s annotation count and text, image presence, page-disjoint split, and row totals before writing the archive.

- [x] Create a local notebook that reads the fixed E: path and writes the archive without modifying source files.
- [x] Add an upload destination and exact artifact path to the notebook instructions.
- [x] Validate notebook JSON and code-cell syntax with the project Python interpreter.

### Task 2: Fine-tune Stage 3 on Colab

**Files:**
- Create: notebooks/vietocr_finetune_esp32_from_v17/01_VietOCR_finetune_ESP32_from_V17_Colab.ipynb

**Consumes:** archive from Task 1 and Stage 2 run trained_vietocr/v17_stage2/v17_ft_from_viebookread_e10_v1.

**Produces:** Drive run trained_vietocr/esp32_stage3/esp32_n2_from_v17_v1, including config, epoch weights, latest model/optimizer/scheduler/RNG state, logs, validation metrics/predictions and run metadata.

- [x] Verify archive manifest and all required source checkpoint artifacts.
- [x] Strict-load the Stage 2 best weights and preserve its vocabulary/architecture.
- [x] Train on the three train variants; evaluate baseline and each epoch on validation only.
- [x] Save resumable state after every completed epoch and reject a reused RUN_ID with a changed signature.
- [x] Save Stage 3 best inference config and V17 validation pack reference.
- [x] Validate notebook JSON and code-cell syntax with the project Python interpreter.

### Task 3: Evaluate the held-out ESP32 test set

**Files:**
- Create: notebooks/vietocr_finetune_esp32_from_v17/02_Evaluate_ESP32_V17_vs_Stage3_Colab.ipynb
- Create: notebooks/vietocr_finetune_esp32_from_v17/README.md

**Consumes:** Stage 2 and Stage 3 best checkpoints, the Drive dataset archive, and Stage 2 V17 validation pack.

**Produces:** per-variant and aggregate Stage 2/Stage 3 CER, WER, 1-CER, exact-line accuracy, coverage and prediction CSVs under the Stage 3 run.

- [x] Use only ESP32 test labels and the V17 validation pack for final comparisons.
- [x] Report 951 crop evaluations and 317 unique test lines separately.
- [x] Document the local packaging, Drive upload, Colab resume and evaluation order.
- [x] Validate both notebooks as JSON, parse Python cells, check stable artifact paths and ensure training code does not load test annotations.
