# VietOCR artifacts downloaded 2026-11-25

Source run: https://drive.google.com/drive/folders/1sZEyB6-Qmgiyu4LWwN32fjbFww3hywsa

The run selected epoch 0: `best_vietocr.pth` is the inherited Stage 3 checkpoint, not a successful new Stage 4 epoch. Expected SHA-256: `69f688e2194996fc0408ebc57d9d3510ffd1ab17035909602f25824c805c736b`.

The original Stage 4 configuration and evaluation outputs are archived unchanged. `config_stage3_inference.yml` was fetched from the source Stage 3 run to preserve the deployment preprocessing that performed better. The latest trained epoch is archived separately as `checkpoints/epoch_002.pth`; it was not selected by validation.

Full ESP32 test (951 crops, 317 logical lines):

| Configuration | CER |
| --- | ---: |
| Stage 3 width 768, decode 128 | 0.120805 |
| Stage 3 width 768, decode 160 | 0.122148 |
| Stage 4 width 1408, decode 160 | 0.241163 |

These are saved full-crop evaluation results; the existing application also detects and splits lines, so its end-to-end accuracy is not established by these figures.
