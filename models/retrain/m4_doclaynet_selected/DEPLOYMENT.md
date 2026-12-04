# NAFNet M4 DocLayNet deployment

Source run: https://drive.google.com/drive/folders/1xqhwnfsOoDV8F5b6niOS4P-QXGe_MpbA

Selected checkpoint: `best.pt`, SHA-256 `f29d7f9174352330d2fab23b398250a5a6234048d94ddac5975e166eebc84efc`.

Validation selection (seed 33, LR 3e-5): PSNR 20.7573 dB, SSIM 0.8377, LPIPS 0.2946. Baseline M4: PSNR 18.6293 dB, SSIM 0.8061, LPIPS 0.2929. The selection target for LPIPS was not met. These figures are validation results, not end-to-end OCR metrics.

The local demo exposes this model as `m4d` and keeps the earlier `m4` for comparison. It verifies the checkpoint hash when loading.
