# Kế hoạch Colab fine-tune NAFNet M4 trên DocLayNet

> **For agentic workers:** Dùng `superpowers:executing-plans` hoặc `superpowers:subagent-driven-development` khi người dùng yêu cầu triển khai. Giữ test DocLayNet và test OCR ngoài vòng chọn checkpoint.

**Goal:** Tạo workflow Drive/Colab tái lập để fine-tune NAFNet M4 trên cặp ảnh DocLayNet LR/HR và đánh giá độc lập.

**Architecture:** Đóng gói checkpoint M4, source cần thiết và dataset thành các artifact riêng trên Drive. Notebook prepare chuẩn hóa cấu trúc dữ liệu vào Colab; notebook train strict-load M4 và ghi run state/checkpoint về Drive; notebook eval chỉ mở test sau khi checkpoint được khóa.

**Tech Stack:** Python, PyTorch, OpenCV, NAFNet, Google Colab, Google Drive, Jupyter.

**Spec:** `docs/superpowers/specs/2026-11-20-doclaynet-m4-colab-design.md`

## Global Constraints

- Checkpoint khởi đầu: `models/retrain/m4_nafnet_all/best.pt` (NAFNet width 32); không thay bằng checkpoint ngẫu nhiên.
- Dataset hiện có 1.000 train / 200 val / 200 test LR/HR pairs, 2.800 PNG, khoảng 1.017 GB.
- Giữ nguyên split và tên bản gốc. Staging chỉ copy/symlink theo cấu trúc `train|val|test/{inp,gt}`; LR ánh xạ `inp`, HR ánh xạ `gt`.
- Train dùng Train Set; chọn checkpoint trên Val Set; Test Set chỉ chạy một lần sau khi khóa config.
- DocLayNet không có transcription trong folder hiện tại; không báo cáo CER từ dataset này.
- Checksum, config, seed, hyperparameters, log, last/best checkpoint phải lưu ở Drive; không ghi đè checkpoint gốc.

## Review Focus

- LR/HR basename hoặc kích thước sai — notebook 00 dừng trước khi copy/train.
- Checkpoint sai kiến trúc — notebook 01 strict-load và assert `nafnet/width=32`.
- Lộ test vào train/selection — notebook 00 chỉ in metadata test; notebook 01 không truyền test path vào trainer.
- Runtime Colab bị ngắt — notebook 01 ghi `last.pt` và resume state định kỳ, validate run signature trước khi resume.
- CER bị suy diễn từ DocLayNet — notebook 02 chỉ báo cáo metric ảnh; OCR regression là notebook riêng với transcript.

---

### Task 1: Đóng gói artifacts và validate dataset trên Colab

**Files:**
- Create: `notebooks/nafnet_m4_doclaynet/00_Prepare_DocLayNet_for_Colab.ipynb`
- Create: `notebooks/nafnet_m4_doclaynet/README.md`
- Drive: `NAFNet_M4_DocLayNet_Finetune/model/`, `source/`, `dataset/`, `plan/`

**Consumes:** checkpoint `best.pt`, `config.json`, source archive, 11 binary dataset shards, SHA-256 manifest.

**Produces:** `/content/doclaynet_nafnet/{train,val,test}/{inp,gt}` and preflight report.

- [ ] Authenticate to Drive API by folder ID; list/download artifacts and verify per-shard SHA-256 before concatenating the dataset archive.
- [ ] Verify expected pair totals: Train 1000, Val 200, Test 200; require exact HR/LR basename sets.
- [ ] Decode every pair and verify dimensions/channels. Stop on mismatch; do not silently resize.
- [ ] Stage LR as `inp`, HR as `gt` without changing Drive source files; keep Test staging separate from trainer inputs.
- [ ] Save manifest with archive/checkpoint checksums, split counts, dimensions, file sizes and tool versions.

### Task 2: Stage DocLayNet for the existing paired-data loader

**Files:**
- Create: `notebooks/nafnet_m4_doclaynet/00_Prepare_DocLayNet_for_Colab.ipynb`
- Reuse: `src/train_restore.py::load_pairs`

**Interfaces:**
- Consumes: root containing `Train Set/{LR,HR}`, `Val Set/{LR,HR}`, `Test Set/{LR,HR}` or canonical staged directories.
- Produces: pairs `(input_lr, target_hr)` with exact matching IDs and matching dimensions.

- [ ] Verify every LR/HR basename and image dimension before staging; fail on missing or mismatched pairs.
- [ ] Stage LR as `inp`, HR as `gt` in canonical train/val/test folders without editing source images.
- [ ] Pass only the staged dataset root to the trainer; it loads train and validation only.

### Task 3: Fine-tune from M4 with durable Colab checkpointing

**Files:**
- Create: `notebooks/nafnet_m4_doclaynet/01_Finetune_NAFNet_M4_DocLayNet.ipynb`
- Reuse: `src/train_restore.py` without changing the project source.

**Consumes:** Task 1 staging and M4 checkpoint.

**Produces:** Drive run directory with config, `last.pt`, best validation checkpoint, run signature, logs and validation metrics.

- [ ] Strict-load `best.pt`; assert NAFNet width 32 and 6.816M parameters; initialize a fresh optimizer/scheduler.
- [ ] Screen learning rates `1e-5` and `3e-5`; use batch 16, crop 192, 2,000 steps, warmup 100, validation every 250 steps.
- [ ] Start with existing paired loss `L1 + 0.2 × (1 − SSIM)`, `--synth 0`; run separate edge/OCR-feature ablations only after baseline pair training is stable.
- [ ] Keep 3 fixed seeds for the selected configuration; use validation PSNR/SSIM/LPIPS for model selection because this dataset has no OCR labels.
- [ ] Synchronize `last.pt`, `best.pt`, config and logs to Drive every 250 steps; check run-config signature before resume.

### Task 4: Evaluate locked checkpoint on DocLayNet Test

**Files:**
- Create: `notebooks/nafnet_m4_doclaynet/02_Evaluate_NAFNet_M4_DocLayNet.ipynb`
- Create: `reports/results/nafnet_m4_doclaynet/final_summary.csv`
- Create: `reports/results/nafnet_m4_doclaynet/per_image.jsonl`

**Consumes:** frozen M4 and fine-tuned checkpoint; Test Set only after checkpoint/config lock.

**Produces:** per-image and aggregate PSNR/SSIM/LPIPS, delta vs LR/M4, paired bootstrap by image, JSON and CSV reports.

- [ ] Use same preprocessing, color space, clamp and metric implementation for both checkpoints.
- [ ] Report mean and paired delta on all 200 test pairs; do not tune after viewing results.
- [ ] Compare against design targets: PSNR +0.2 dB, SSIM no worse than −0.002, LPIPS at least 5% lower.
- [ ] Mark result inconclusive if confidence intervals include no change; do not claim OCR improvement from these metrics.

### Task 5: Optional Vietnamese OCR regression notebook

**Files:**
- Create: `notebooks/nafnet_m4_doclaynet/03_Evaluate_Vietnamese_OCR_Regression.ipynb`

**Consumes:** M4/candidate checkpoints and a page-disjoint ESP32 dataset with Vietnamese ground-truth transcripts.

**Produces:** CER with diacritics, CER stripped, WER and exact-line accuracy under fixed VietOCR.

- [ ] Keep OCR weights, line boxes, NFC normalization and metric code fixed.
- [ ] Report page-level paired CER and manually audit changed diacritics.
- [ ] Keep all OCR transcript data out of DocLayNet training; if no valid held-out OCR set is available, omit OCR claims.

## Drive Upload Manifest

- `model/nafnet_m4_best.pt` and `model/config.json`.
- `source/nafnet_m4_source.zip` containing the selected training/evaluation sources and `requirements.txt`.
- `dataset/DocLayNet_HR_LR.zip.part00` through `DocLayNet_HR_LR.zip.part10`: 90 MiB binary chunks of one verified ZIP; notebook 00 concatenates these bytes before extraction.
- `plan/` design, notebook plan, README and checksums.

