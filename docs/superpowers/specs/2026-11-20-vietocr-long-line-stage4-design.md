# VietOCR ESP32 Long-Line Stage 4 Design

## Goal

Continue from the best ESP32 Stage 3 checkpoint to improve recognition of long lines and reduce omitted/repeated characters, while preserving a reproducible Drive-backed run.

## Evidence

- Stage 3 filtered labels above 120 characters. The current dataset has 53/986 such train lines, 5/185 validation lines and 10/317 test lines. No current train/validation/test labels contain characters outside the inherited vocabulary.
- Stage 3 evaluated only 307/317 test lines because all ten lines above 120 were excluded.
- A representative line has 100 characters and a 911×29 crop. At 32 px image height it needs about 1005 px width, while Stage 3 caps the input at 768 px.
- The crop metadata marks that sample as train, with `match_score=0.636` and `n_segments=3`; it is not an independent test example.
- VietOCR's translator defaults to 128 decode steps. Stage 3 called it without an explicit longer limit. The model config has transformer `max_seq_length=1024`.

## Design

- Use the best checkpoint in `trained_vietocr/esp32_stage3/esp32_n2_from_v17_v1` as the exact source. Verify run metadata and SHA-256, strict-load its weights, and never fall back to default weights.
- Create a new run `trained_vietocr/esp32_stage4/esp32_n2_long_from_stage3_v1`; preserve Stage 3 artifacts.
- Train on all current train labels up to a safety ceiling of 160 characters. Fail on any OOV text instead of silently dropping it. Keep the inherited vocabulary; current dataset audit found zero OOV lines.
- Use image height 32, max width 1408 (covers current line crops, whose maximum native width at 32 px height is about 1376), decode length 160, batch 4, learning rate 5e-7, up to 6 epochs and patience 2.
- Report validation metrics on all rows and the long cohort (`text length >= 100`). Select by the mean of aggregate validation CER and long-cohort CER; report both separately because the current validation has only 39 unique long lines.
- Keep the test annotations unopened during Stage 4 training and checkpoint selection. After training, evaluate all 317 test lines / 951 images, without the Stage 3 120-character filter. Report per variant and length cohort.
- Compare Stage 3 at its original width/decode settings, Stage 3 with the longer decoder, and Stage 4 with its wider input and longer decoder. Also compare both stages on the saved V17 validation pack to measure retention.
- Store epoch weights, latest model/optimizer/scheduler/RNG state, logs, metrics, best weights/config and metadata on Drive. Keep a stable run signature and RUN_ID for resume.

## Limits

- The ESP32 labels are pseudo-ground truth. Some recognition omissions may also be annotation or crop-alignment errors.
- Stage 4 can improve examples represented in the current data, but its maximum label length is 140 characters. Longer production lines require additional correctly segmented training examples.
- The 39 long validation lines are more informative than the prior five `>120` examples, but still a limited sample; report uncertainty and manually inspect outputs.
