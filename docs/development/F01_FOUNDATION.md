# F01 — Asset, environment and validation foundation

User authorization26/11/2026: implement F01 from approved architecture/roadmap, preserve existing checkpoints/data, no training. [Spec](../../specs/001-f01-research-foundation/spec.md), [plan](../superpowers/plans/2026-11-26-f01-research-foundation.md), [tasks](../../specs/001-f01-research-foundation/tasks.md). Audit reports remain historical preimplementation evidence and are not rewritten to hide previous failures.

## What changed

- `configs/research_assets.json` pins measured checkpoint/config/evidence SHA-256 and sizes for originalM4, selected DocLayNet M4, deployed inherited Stage3 VietOCR and archived nonselected epoch002. It records architecture, preprocessing, vocabulary and parent lineage. Rights remain UNKNOWN/research-only; manifest integrity does not establish distribution rights or model accuracy.
- `src/research_assets.py` verifies local identity/config/vocab/lineage and path containment without deserializing checkpoints, running CUDA, downloading or writing model/data files. Its manifest is a trusted local reference, not a signature; unauthorized changes to both manifest and artifacts are outside hash-only detection.
- `restore_model.load_model` now uses restricted `weights_only=True` with explicit architecture/width validation and strict state loading; CPU deserialization avoids device allocation before checks. No unrestricted fallback or architecture change. Old resumable training states containing unsupported objects may be rejected by this inference loader; this feature does not alter training/resume code or run it.
- Design validator is import-safe and uses explicit errors under `python -O`. It rejects audited IR parent cycles, invalid/nonfinite/escaping geometry, cell/container mistakes and failed-page missing warnings; grid/order/transform checks remain. ExportCreate and Metric conditions align with existing SQL; CI order is checked only when both bounds are numeric, preserving SQL half-null semantics. No SQL migration or public route/ID-policy change.
- Evaluation CSV now preserves23 fields per row with `NOT_EVALUATED` in status. Historical metrics and scorers remain unchanged.
- Generic `PBL6_Colab_VietOCR_Scan.ipynb` now matches its existing canonical combined S0/S1 builder. Previous file was a duplicate of the named S0 artifact. Original bytes remain at ignored `outputs/f01/notebook-before/PBL6_Colab_VietOCR_Scan.ipynb`; SHA `d14ddd614e39d74ee94f6cab9b7836384f1399263a5a4cfc7bdf6d5398f2cfbf`. Regenerated SHA `7e6c9d2578f948f67ba32b656bb0e5920e3ae036a3a1e55c5d54b403a6e33085`. Neither version has executed cells/output; named S0/S1 and result notebooks are retained. No notebook cells were executed.

## Commands

Run from repository root in PowerShell, using the existing interpreter:

```powershell
.venv/Scripts/python.exe -B src/research_assets.py --verify
.venv/Scripts/python.exe -B src/f01_environment.py --lock requirements/locks/windows-cpu-py312.observed.txt
.venv/Scripts/python.exe -B docs/requirements/contracts/validate_contracts.py
.venv/Scripts/python.exe -B scripts/verify_f01.py
```

The combined command checks environment, assets, IR/API examples, notebook parity and the explicit nontraining test allowlist. It exits1 if any implemented check fails. It never discovers/runs `test_train_restore_checkpoints` or `test_vietocr_scan_train`. Those modules contain optimizer/training fixture steps and remain deliberately excluded. Do not replace the allowlist with broad test discovery while the no-training boundary applies.

`--no-tests` checks only foundation commands and notebook parity. `--smoke` explicitly adds tiny synthetic CPU inference through trusted canonical artifacts; it runs only after foundation checks pass and independently rechecks the canonical manifest. No model/accuracy claim is made by metadata-only verification.

```powershell
.venv/Scripts/python.exe -B scripts/verify_f01.py --smoke --report outputs/f01/verification-new.json
```

Reports are exclusive-created inside `outputs/f01/`; an existing target or path into data/models is rejected. JSON stdout records exit codes, scoped PASS/FAIL/BLOCKED/NOT_EXECUTED results and command output. No OCR prediction text from model smoke is stored. The process may take several minutes because schema-negative tests and artifact hashes are exercised repeatedly, but does not train.

## Environment records and limits

Observed system: CPython3.12.14, Windows AMD64, torch2.15.0+cpu, torchvision0.29.2, NumPy2.5.5, OpenCV5.1.0.95, VietOCR0.3.13, Pillow10.2.0, PyYAML6.0.4, FastAPI0.163.1, Uvicorn0.54.0. Existing ML packages were not upgraded. F01 added jsonschema4.25.1 and coverage7.10.6 with their missing small dependencies; `requirements/f01.txt` is that overlay, not a full application environment.

`requirements/locks/windows-cpu-py312.observed.txt` is an exact96-distribution installed snapshot; `f01_environment.py --lock` detects missing/version-drift without installing anything. `windows-cpu-py312.candidate.txt` records the71-distribution dependency closure of F01 direct requirements. **Neither file has been tested by rebuilding a clean environment**, and the candidate is diagnostic rather than a qualified installation lock. Do not install these blindly or infer GPU/Colab compatibility from CPU results. CPU-specific Torch wheel availability/source must be resolved and hash-locked in a fresh-environment exercise.

OpenCV limitation: current environment has both `opencv-python` and `opencv-python-headless`. Installed `albumentations1.4.2` requires headless, while `imgaug0.4.0` requires normal OpenCV through VietOCR's declared augmentation dependencies. `pip check` is consistent but both distributions share cv2 files. F01 records this warning and preserves the ML environment; qualifying a clean inference-only versus training dependency profile is still pending. Merely deleting one pin or uninstalling one provider would misrepresent dependency completeness. No GPU lock was fabricated.

## Acceptance evidence and unresolved gates

RED→GREEN evidence is captured per task: existing generic notebook equality failed before regeneration; manifest/loader tests failed before verifier/restricted loading; IR/API/CSV negative cases failed before repair; environment and combined-CLI tests failed before those entrypoints existed. Valid fixtures are independent of model accuracy. Unit tests use temporary synthetic artifacts; corrupt-checkpoint tests do not modify actual weights.

Generated execution evidence belongs under ignored `outputs/f01/` (logs, coverage, combined JSON and preservation comparison). Tests must separately record new-core coverage versus the unmeasured full application. No product upload→review→export E2E or PostgreSQL migration has been verified by this feature. SQLite probes of extracted CHECK expressions only establish narrow expression agreement, not PostgreSQL behavior.

The combined report intentionally has separate gates:

| Gate | Meaning |
|---|---|
| Foundation checks | Actual implemented local commands/tests; exit status reflects these checks |
| Synthetic CPU model smoke | Only when `--smoke`; checkpoint/config/tensor compatibility, no accuracy or latency-page benchmark |
| Licensed real-page smoke | BLOCKED: no independently verified licensed real-page fixture selected; no existing test page reused for tuning |
| GPU/Colab parity | NOT_EXECUTED: no CUDA available in this environment |
| Clean installation | NOT_EXECUTED: observed snapshot/closure are not a rebuilt lock |
| CER goal/full benchmark | Out of F01; no claim of CER<0.10 |

Thus a successful foundation exit0 does **not** mean every research/release gate passed. Full real-page/rights, fresh-install portability and GPU verification remain visible follow-up work, not silent substitutions with synthetic evidence.

Before modifications, root captured metadata for10,088 protected files,114 source hashes and four deployed/archived checkpoint hashes in `outputs/f01/before.json`. Final comparison must account for every change under models/checkpoints/data/dataset and verify checkpoint hashes again. Original dataset manifests/configs/labels, source PDF grouping and metric histories are unchanged. Git status has pre-existing user modifications; no automatic stage/commit/push/reset is part of F01.

Remaining policy decisions outside F01: C01 priorities, C02 scorer/version, C04 ID mapping, C09 broad profile/version rules and C10 product API migration. Do not expand these decisions from narrow C05–C08 consistency repairs. `.specify` scaffold/constitution are not reinitialized; scoped feature artifacts link existing master requirements without duplicating the product specification.

## Final local verification —26/11/2026

| Check | Observed result |
|---|---|
| Selected nontraining unittest run |95/95 PASS; `outputs/f01/safe-tests-final.txt` |
| SmartDoc workflow unittest run |3/3 PASS; total98/98, not full unrestricted discovery |
| Manifest CLI |3 profiles + archived epoch002 verified; checkpoint_deserialized=false |
| Normal/optimized contract CLI |Valid IR,35 API component examples,38 operations PASS; explicit errors remain active with `-O` |
| CSV |Header23, all7 rows23; status remains NOT_EVALUATED |
| Combined foundation CLI |Exit0; environment/assets/contracts/notebook PASS, separate conditional gates retained |
| Synthetic CPU smokes |OriginalM4 + selectedM4: strict load, raw tensor shape/finiteness and uint8 output PASS; inherited Stage3: one string, no text logged |
| Scoped branch-inclusive coverage |88% combined for research_assets.py, f01_environment.py, verify_f01.py and validate_contracts.py; not repository-wide coverage |
| Python syntax/package consistency |AST10 changed Python files PASS; pip check reports no broken requirements |
| Protection |10,088 protected file metadata entries unchanged, no new protected files;4 checkpoint SHA-256 unchanged |
| Independent review |Accepted P2 corrections: ordered-vocab pin, no grid-slot expansion, raw tensor finite check and degenerate-polygon rejection; no remaining material findings |

Coverage data: `outputs/f01/.coverage-core-final` plus `.coverage-runner`, combined at `.coverage-combined` and `coverage.json`. Per-module branch-inclusive coverage: contracts98%, assets87%, runner80%, environment79%; scoped combined88%. Loader-specific strict/corrupt/incompatible tests are in the asset suite; coverage does not claim the full legacy restore_model.py is80% covered.

The combined smoke artifact is `outputs/f01/verification-smoke.json`; final metadata/contract command evidence is `outputs/f01/verification-final.json`. Preservation evidence is `outputs/f01/preservation.json`. Observed modifications to pre-existing content are limited to restoration loader, canonical generic notebook, its parity test, contract validator, ExportCreate/Metric schema constraints and evaluation CSV. New manifests/tools/tests/spec/docs/requirement snapshots are additional F01 files. All original audit reports, business source outside that list, dataset/model assets and training code retain their baseline hashes/metadata. No training/optimizer step, benchmark tuning, external write or Git history action occurred.
