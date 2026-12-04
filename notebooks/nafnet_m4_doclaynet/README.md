# Colab notebooks: NAFNet M4 + DocLayNet

## Run order

1. Optional: open 00_Prepare_DocLayNet_for_Colab.ipynb for the full checksum and image-pair preflight. It uploads the report to Drive.
2. Open 01_Finetune_NAFNet_M4_DocLayNet.ipynb in one Colab GPU runtime. It restores missing model/source/dataset files from Drive, verifies their hashes, stages train/val/test data automatically, and decodes pages lazily to limit RAM use. You do not need to run notebook 00 in the same runtime or keep two runtimes active. If a run was interrupted after a checkpoint reached Drive, set RESUME_RUNS = True before rerunning its training cell.
3. Copy the selected `drive_file_id` from `validation_selection.json` into `02_Evaluate_NAFNet_M4_DocLayNet.ipynb`. Run it once after locking the candidate. It compares LR identity, the original M4 checkpoint, and the selected candidate on the 200 DocLayNet test pairs, then uploads paired metrics and bootstrap confidence intervals.
4. Optionally use `03_Evaluate_Vietnamese_OCR_Regression.ipynb` with the **same** candidate ID. It compares raw ESP32 line crops, M4-restored crops, and candidate-restored crops using one fixed VietOCR vgg_transformer checkpoint on 317 held-out labeled lines.

## Persisted outputs

- Notebook 00 uploads `preflight.json` to the project Drive folder.
- Notebook 01 restores missing model/source/data from Drive, writes or reuses preflight.json there as the preparation state, and synchronizes each run checkpoint, config, run signature, log and validation metrics into runs/<run-name>/. It also syncs the sweep CSV and final selection JSON. It removes the local runs/ working copy after upload; interrupted runs remain resumable from Drive.
- Notebook 02 uploads every file from its candidate-specific output folder into `test-evaluation/<candidate-label>/`, including the locked checkpoint copy and per-image/summary reports, then removes that local output folder.
- Notebook 03 stores the fixed `vgg_transformer.pth` checkpoint in Drive `model/`, uploads every report/checkpoint copy to `ocr-regression/<candidate-label>/`, then removes those local working copies.

Colab uses `/content` only as temporary staging and computation space because the trainer and evaluators need local files. Every output upload is checked against the byte size reported by Drive; if upload fails or the size differs, the cell stops before deleting the local copy. After successful upload, each notebook deletes its output working directory and local checkpoint/report copies. Input source and DocLayNet data can remain staged temporarily for the next notebook. Notebook 01 can rebuild missing staging from Drive after a runtime reset. Keeping one runtime for notebooks 01 and 02 avoids a second download; if it resets, run notebook 01 again to restore inputs before evaluating.

The OCR report shows historical reference gates from the M4_s0 evaluation: accent-sensitive CER ≤12.5% (11.0% stretch), accent-stripped CER ≤8.70%, and an accent-related CER gap ≤4.85 percentage points. Compare those historical figures directly only when the test labels, normalization, and VietOCR weight file match; the notebook's paired candidate-versus-M4 result uses one fixed recognizer in the current run.

## Training configuration

- Start from `model/nafnet_m4_best.pt`: NAFNet width 32, 6,816,611 parameters.
- Train on paired DocLayNet LR → HR; validation is used for checkpoint selection. DocLayNet Test is not passed to the trainer.
- Screen learning rates `1e-5` and `3e-5`; batch 8; crop 128 px; 2,000 steps per run; warmup 100; validation every 250 steps; workers 0 for Colab Free memory stability; loss `L1 + 0.2 × (1 − SSIM)`; `synth=0`.
- Run three fixed seeds at the selected learning rate. The selected seed is the highest validation PSNR. The report also states whether it meets the desired targets against M4: PSNR +0.2 dB, SSIM no worse than −0.002, LPIPS at least 5% lower. These are acceptance goals, not guaranteed outcomes.
- Set `RESUME_RUNS = True` before rerunning an interrupted training cell. Resume requires the same run name, data staging, checkpoint, source, and hyperparameters; otherwise start a new run.

## Limits and interpretation

DocLayNet has image pairs but no text transcripts. PSNR, SSIM, and LPIPS cannot establish OCR accuracy. Use the separate ESP32 OCR regression notebook for CER/WER; it does not participate in NAFNet training or checkpoint selection.

Notebook 00 needs about 3 GB of free Colab disk space to hold the shards, reconstructed archive, extracted images, and source bundle. The test evaluation uses complete pages; it intentionally does not tile NAFNet because global pooling can make tiled output differ.

## Drive package

Project folder: [NAFNet_M4_DocLayNet_Finetune](https://drive.google.com/drive/folders/1g8rqhnQ2FnEtvZ17xf1bcc4mWzEbdWVr)

Expected child folders: `model/`, `source/`, `dataset/`, `plan/`, `notebooks/`, and runtime-created `runs/`, `test-evaluation/`, `ocr-regression/`.

