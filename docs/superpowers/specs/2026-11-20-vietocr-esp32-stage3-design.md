# VietOCR ESP32 Stage 3 Design

## Intent

Continue fine-tuning from the best V17 Stage 2 checkpoint on the existing ESP32 line dataset. Keep the established Colab and Google Drive workflow so dataset snapshots, checkpoints, logs and evaluation artifacts survive runtime resets.

## Approved approach

The user selected Colab + Google Drive. A local packaging notebook validates and archives the E: drive dataset; the user uploads that archive to Drive. A Colab training notebook reads the fixed Drive archive and Stage 2 checkpoint. A separate evaluation notebook compares Stage 2 and Stage 3 after training.

## Data and split rules

- Source dataset: data/n2_ocr_lines.
- Three paired image variants: esp_1a, esp_raw and scan. Each variant has matching text for every line ID.
- Existing page-disjoint split: 986 train, 185 validation and 317 test logical lines; use all three image variants (2,958/555/951 image crops respectively).
- Train only on train annotations. Use validation for baseline and checkpoint selection. Do not read test annotations in the training notebook; evaluate them only after training.
- Preserve label_check.json and disclose that the audit measured 1.36% CER against reviewed text, so labels are not assumed perfect.

## Model and storage

- Source checkpoint: Drive run trained_vietocr/v17_stage2/v17_ft_from_viebookread_e10_v1, using best_vietocr.pth and config_inference.yml. Validate run metadata and checkpoint hash; strict-load weights with no fallback.
- Dataset archive: Drive data_snapshots/esp32_n2_ocr_lines_v1.zip.
- Stage 3 output: trained_vietocr/esp32_stage3/esp32_n2_from_v17_v1.
- Save epoch weights and a resumable latest state (model, optimizer, scheduler and RNG) to Drive after each completed epoch. Reuse the same run ID to resume.
- Select best checkpoint by aggregate validation CER and also report metrics per image variant.
- Evaluate Stage 2 vs Stage 3 on all held-out ESP32 test variants and the saved V17 validation pack to check domain retention.

## Goals and limits

- Make training reproducible, auditable and resumable.
- Report CER, WER, character accuracy derived as 1-CER, exact-line accuracy, coverage and per-variant metrics.
- Do not claim the user’s >90% goal from validation alone; held-out test metrics are measured against the dataset labels and should be manually audited.
- Do not modify the source dataset, its split, model vocabulary or existing Stage 2 artifacts.

## Review risks

- Colab cannot read the Windows E: path directly; the local archive must be uploaded to the exact Drive path.
- Missing or mismatched Stage 2 checkpoint, archive hash or dataset split must stop the notebook with a clear error.
- The 317 test logical lines have three correlated image variants; report both 951 crop evaluations and 317 unique lines.
- Small training data and label noise can overfit; use conservative learning rate, validation early stopping and an untouched test split.
