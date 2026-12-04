# CHƯƠNG 15. KẾ HOẠCH TRIỂN KHAI VÀ BÀN GIAO AI CODING AGENT
## 15.1. Roadmap, dependency và milestone gates
Dự kiến 12–16 tuần cho nhóm nhỏ 2–4 người nếu đã có checkpoint dùng được và quyền GPU; effort bên dưới là person-days ước tính, không phải lịch cam kết. Nếu chỉ một người hoặc GPU hạn chế, ưu tiên research slice + MVP-B, giảm high-fidelity advanced và model fine-tune bổ sung. Các giai đoạn có thể chồng nhau theo dependencies.
| Phase | Tuần dự kiến | Deliverable và gate |
| P0 audit | 1 | G0: manifest/checkpoint strict load, source rights, baseline fixture; block real model claims if missing |
| P1 data benchmark | 1–3 | G1: group split, independent test locked, GT protocol, baseline evaluator |
| P2 AI models | 2–5 | G2: adapters M4/VietOCR/detector/layout, validation comparison, optional tune |
| P3 pipeline | 3–6 | G3: CLI page→IR with provenance, raw fallback, multi-page partial |
| P4 IR/layout | 3–6 | G4: schema/semantic validators, order graph, table grid |
| P5 reconstruction | 5–7 | G5: native DOCX/table + PDF preview fixture, fidelity metrics |
| P6 backend | 4–8 | G6: API/DB/outbox/jobs/revisions/storage/auth integration |
| P7 frontend | 5–9 | G7: workspace using contract fixtures then real API, correction/conflict |
| P8 integration | 8–10 | G8: E2E upload→review→export, multi-page and failure cases |
| P9 experiments | 9–12 | G9: frozen validation configs, independent test, CI/ablation/analysis |
| P10 QA/deploy/report | 11–16 | G10: security/load/backup, release with known limits, report + handoff |
Critical path P0→P1→P2→P3/P4→P5→P8→P9→P10; backend skeleton and frontend mock can parallel after IR/API contract, but demo using fixtures must label “fixture”. Independent real test locked at G1 and not opened until G9. If G0 blocked, deliver mock contracts, data QA and no model claims; no replacing models without ADR. Weekly demo one vertical slice, risk review and updated actual effort.
## 15.2. Work Breakdown Structure (ước tính effort theo person-days)
| Task / epic | Priority | Dependencies | Deliverable | Acceptance | Effort | Implementation note |
| --- | --- | --- | --- | --- | --- | --- |
| T001 P0 Audit tài sản | P0 | None | Inventory hashes + audit report; strict load current checkpoint | G0, TC-AI02; no overwrite | 3–5 | Request source/config/weights and licenses |
| T002 P0 Environment compatibility | P0 | T001 | CPU/GPU dependency locks; smoke env | Import/load passes or blocker documented | 2–3 | Separate Paddle/PyTorch if needed |
| T003 P1 Dataset manifest/split | P0 | T001 | Versioned data manifest, group graph, duplicate report | TC-D01, no test group overlap | 4–6 | Rights and source audit |
| T004 P1 Independent GT & annotation | P0 | T003 | Protocol, real test lock, paired synth, adjudication | G1, counts and hash locked | 8–15 | Do not tune test |
| T005 P1 Metric runner | P0 | T003,T004 | CER/WER, F1/AP, order/table report, CI scripts | TC-AI01 fixture + failure counted | 4–6 | Normalize NFC, cluster bootstrap |
| T006 P2 NAFNet adapter | P0 | T001,T002 | M4 load, raw/traditional/tiled inference | TC-AI02/03, strict no fake | 3–5 | Determine M4 shape/scale |
| T007 P2 VietOCR adapter | P0 | T001,T002 | Checkpoint/vocab strict load, batch crops/score | TC-AI02, real smoke | 3–5 | No silent vocab migration |
| T008 P2 Detection adapter | P0 | T002,T003 | DB line polygons, crop and inverse transform | TC-G01/AI04 | 3–5 | Benchmark on val |
| T009 P2 Layout and table adapters | P1 | T002,T003 | PP-DocLayout + grid/TATR fallback | TC-T01, AP/GriTS val | 5–8 | License pin, class mapping |
| T010 P2 Fine-tune experiments | P1 | T004–T009 | Val baseline/ablation, model cards, no test tune | G2, reproducible runs | 5–12 | Only train based on error decomposition |
| T011 P3 Geometry/quality/policy | P0 | T006,T007,T008 | ST02–05 implementation and probe selection | TC-G01/AI03 | 4–6 | Calibrate on val |
| T012 P4 IR schema and semantic validation | P0 | T001 | Pydantic model + schema/validator, fixtures | TC-IR01/T01 | 3–5 | Contract first |
| T013 P4 Fusion/reading order | P0 | T008,T009,T012 | Assign line/regions, graph order, tables and warnings | TC-IR01, E06 | 4–7 | No dropped orphans |
| T014 P3 Orchestrator CLI | P0 | T006–T013 | Page→IR CLI, strict/fallback, provenance | G3, multi-page/partial | 4–6 | Run real checkpoint |
| T015 P5 DOCX renderer | P0 | T012,T013 | Native text/table/figure/sections | TC-X01 | 4–6 | No page screenshot |
| T016 P5 PDF/preview | P1 | T015 | Sandbox converter, searchable/image distinct | TC-X02 | 3–4 | Pin fonts and timeout |
| T017 P6 DB/storage/auth | P0 | T012 | Alembic schema, storage abstraction, session/owner checks | TC-S01/S02/C01 | 5–8 | Scope each resource |
| T018 P6 Upload/preparation API | P0 | T017,T011 | Create, upload, capture, order/corners/quality | TC-U01/G01 | 4–6 | Bounds + parser safety |
| T019 P6 Jobs/outbox/SSE | P0 | T014,T017 | Queue worker state/retry/cancel/events | TC-J01/J02 | 5–7 | Idempotent stages |
| T020 P6 Revision and export API | P0 | T015,T016,T017,T019 | Patch immutable revision, ETag, export jobs | TC-E01/X01/X02 | 4–6 | No overwrite corrections |
| T021 P7 Frontend upload/capture | P0 | T018,API contract | React routes, file/camera/prepare | TC-U01/UI02 | 4–6 | Fixture labels until API ready |
| T022 P7 Workspace/editor/table | P0 | T012,T020 | Canvas overlay, revision, low-confidence, table editor | TC-UI01/E01/T01 | 6–10 | IME, conflict recovery |
| T023 P7 History/export/research UI | P1 | T019,T020,T005 | History, preview, job progress, eval view | TC-UI01, no fake charts | 4–6 | Scoped research route |
| T024 P8 E2E integration | P0 | T014–T023 | Actual model demo upload→export, partial/retry | G8, Playwright real smoke | 4–6 | Separate CI fixtures from real run |
| T025 P9 Frozen independent eval | P0 | T004,T005,T010,T024 | B0–B6, E01–E09 applicable, report and CI | G9, actual CER and caveats | 5–9 | Do not retune test |
| T026 P10 Security/performance/ops | P0 | T024 | Threat tests, latency, quotas, backup restore | TC-S01–S03/P01/P02/O01 | 4–7 | Fix blockers prior release |
| T027 P10 Deployment/docs/release | P0 | T025,T026 | Compose CPU/GPU, pinned images, report and known limits | G10, all DoD, no claims without evidence | 3–5 | License gate before distribution |

## 15.3. Repository layout và workflow
```
repo/
  AGENTS.md  README.md  docs/  contracts/
  apps/web/src/{features,components,api,state}/
  apps/api/{routers,domain,services,db,schemas}/
  workers/{orchestrator,export_worker,ai_worker}/
  ai/{adapters,quality,geometry,detection,ocr,layout,table}/
  ai/{enhancement,registry,configs}/
  document/{ir,order,reconstruction,validation}/
  training/{nafnet,vietocr,detection,layout,table}/
  data_tools/{ingest,annotate,split,augment,validate}/
  evaluation/{metrics,runner,reports,fixtures}/
  tests/{unit,contract,integration,model,e2e,security}/
  infra/{compose,images,proxy,migrations}/
  scripts/  .github/workflows/  pyproject.toml
  model_store/  dataset_store/  artifacts/  # ignored
```
Monorepo for shared contracts and easy integration; actual checkpoint/data external or DVC private, `.gitignore` for `*.pth`, `*.pt`, `*.ckpt`, `.env`, user uploads, raw datasets/logs; Git LFS only if allowed and quota. Preserve original training notebooks and repo commit in `legacy/` read-only or external submodule/ref; don't move/delete before audit. Git branch task/FR-ID, pull requests small, Conventional Commits `feat(ocr): add strict checkpoint adapter`, `test(ir): reject invalid spans`; protected master/main based on repo existing, CI required, no force-push/reset unrelated history. ADR with problem/decision/evidence/alternatives. Python types, Pydantic validation, Ruff/format/mypy or pyright, TypeScript strict, ESLint, no hardcoded personal paths or hidden env fallback. Unit tests for algorithm, integration at boundaries, meaningful test names, comments explain why. Structured logs; no broad except swallowing errors. Config versioned, secret external, deterministic seeds, pin dependencies. API breaking changes explicit major. Document every command/reproduction, test result and known blocker.
## 15.4. AI Coding Agent handoff và Definition of Done
Agent must read AGENTS.md → PRD/SRS/SDD → contracts → AI_SPEC/DATASET/EXPERIMENT → TASKS → relevant code/tests. Begin audit: inventory files, configs, checkpoints, versions and logs; copy manifests/hashes, protect existing model, no changes before plan/diff. Run existing tests, report missing dependencies; never create invented results. Implement by smallest vertical slice: IR schema + metrics tests; adapter fixtures, strict real model load; CPU/GPU inference, detector; stage orchestrator; native export; API persistence; UI integration. Use explicit fixture labels, no fake endpoint success or hidden mocked output. Changes to core model, training data splits, CER normalization or test set require ADR and human review. Do not use test to optimize. Every task acceptance refers to test ID, artifact or reproducible command; no claim completed unless actually run. If blocked, state missing file/license/hardware, provide next action and maintain previous behavior.
DoD: code compiles/lints/types, unit/integration tests pass, OpenAPI/IR/SQL consistency checked, migration tested, logs/errors safe, user flow with real checkpoint passes where required, README command documented, no secrets/PII, license verified, model/data/config hash recorded, no fabricated metrics, reviewer verifies diff. For research tasks, frozen protocol and run artifacts required; for UI, loading/error/partial/keyboard states and no fake OCR; for export, OOXML native text/tables validated, preview warning. For AI adapter, strict checkpoint mapping and shape/range/coordinate round-trip; failed load blocks release. For release, primary OCR criterion evaluated on independent test and limitations explicit; if failed mark experimental. Agent should not invent framework/version availability: run compatibility smoke first, pin exact versions afterward.
## 15.5. Handoff file map
| File | Nội dung / cách sử dụng |
| AGENTS.md | Non-negotiables, audit gate, implementation order, DoD |
| README.md | Project overview, setup prerequisites, docs map, limitations |
| PRD.md / SRS.md / SDD.md | Vision/scope, detailed FR/NFR, UI/architecture diagrams |
| AI_SPEC.md / DATASET_SPEC.md | Existing model audit, adapter/training, data provenance/splits |
| EXPERIMENT_SPEC.md | Protocol, metrics, baselines, acceptance and empty results |
| API_SPEC.md / DATABASE_SPEC.md | Catalog, request/response, storage/DDL |
| IMPLEMENTATION_PLAN.md / TASKS.md | Phases, WBS, dependencies, estimated effort, risk |
| TEST_PLAN.md / DEPLOYMENT.md | Tests, threat controls, deployment, MLOps |
| contracts/ | JSON Schema/example, OpenAPI, SQL, model/job config samples, traceability CSV |
| diagrams/ | Mermaid or DOT source + PNG; reusable in repo/docs |
| configs/ | Proposed profiles and audit manifest template, not trained configs |
The handoff includes design-level contracts, not complete executable product. Implementation must validate SQL migration and API runtime with real dependencies, load checkpoint once supplied, and fill actual experiment results; no model/weights are embedded. Use the specification as initial source of truth, record change requests via ADR. Markdown versions allow agents to search by FR/ST/TC ID without parsing Word.
## 15.6. Risk Register
| ID / Rủi ro | Xác suất/ảnh hưởng | Phòng ngừa | Tín hiệu | Xử lý | Owner |
| --- | --- | --- | --- | --- | --- |
| RK01 OCR CER≥0,10 | Cao/Cao | Benchmark line vs e2e, train/val cleanup | Lỗi dấu/missed lines cao | Error decomposition, new val tune, fresh test | AI lead |
| RK02 Dataset thiếu đa dạng | Cao/Cao | Stratify source/device/font and paired real | Coverage matrix gaps | Collect licensed real + synth, narrow scope | Data lead |
| RK03 Data leakage / duplicate | Trung/Cao | Group split, pHash/text, lock test | Shared source hash | Invalidate contaminated run, re-split and rerun | Data lead |
| RK04 GPU/VRAM thiếu | Cao/Trung | Measure, tile, batch, local CPU profile | OOM or training slow | Reduced tiles/batch, lab GPU, defer training | ML engineer |
| RK05 Training unstable / bad checkpoint | Trung/Cao | Strict load, loss logs, seed, resume | NaN/validation plateau | Rollback original, LR tune val | ML engineer |
| RK06 Enhancement harms OCR | Cao/Cao | Raw candidate, OCR-aware guards, paired ablation | ΔCER positive, stroke loss | Bypass/fallback, fix loss/data | AI lead |
| RK07 VietOCR mất dấu/vocab mismatch | Cao/Cao | NFC and vocab hash, line crop margins | OOV/diacritic error | Correct config, retrain only if necessary | OCR lead |
| RK08 Layout/order sai | Trung/Cao | Domain annotation, graph constraints | Low AP/coverage/inversions | Text-only warning, review, fine-tune | AI lead |
| RK09 Table reconstruction invalid | Cao/Cao | Grid semantic checks, TATR fallback | Overlap or gap, low GriTS | Manual table edit, partial warning | Document lead |
| RK10 DOCX fidelity thấp | Cao/Trung | Native flow, font pin, preview and OOXML tests | Reflow/page mismatch | Editable fallback, scope disclosure | Document lead |
| RK11 Latency cao / backlog | Trung/Cao | GPU semaphore, profile, queue budget | p95 target fail, queue depth | Reduce optional stages, optimize after accuracy | Backend lead |
| RK12 Scope vượt nguồn lực | Cao/Cao | Milestone gates, vertical slice, MoSCoW | Phase slips, no real demo | Drop advanced fidelity/dewarp, prioritize core | PM |
| RK13 License / privacy | Cao/Cao | Rights manifest, local no cloud, security tests | VieBookRead terms unclear, unauthorized access | Block redistribution, replace restricted data only if legal, incident response | PM/security |
| RK14 Job duplicate / loss | Trung/Cao | Outbox, lease, idempotency, backup | Two revisions per job, stuck RUNNING | Retry recovery and cleanup, rollback deployment | Backend lead |
| RK15 Dependency conflict | Cao/Trung | G0 matrix, separate env, pinned locks | CUDA import fails | Process isolation / CPU fallback; no random upgrades | ML/DevOps |

## 15.7. Requirement Traceability Matrix
| Goal/RQ | Requirement | Module | Test | Metric/acceptance | Tasks |
| --- | --- | --- | --- | --- | --- |
| RQ01 | FR06,FR08,FR09 | ST02–05/M4 | TC-AI03/AI01 | E01 ΔCER/PSNR/SSIM | T006,T011,T025 |
| RQ02 | FR07,FR08 | Policy & orchestrator | TC-AI03/J02/P01 | E02/E05 CER, p95, regret | T011,T014,T025 |
| RQ03 | FR10,FR11 | Detector/VietOCR | TC-AI01/AI02/AI04 | E03 CER/WER, dấu | T007,T008,T010,T025 |
| RQ04 | FR08,FR10,FR12 | Enhancement/layout/detector | TC-AI04/AI03 | E04 F1,mAP,correlation | T006,T008,T009,T025 |
| RQ05 | FR12–FR16 | IR/order/table/export | TC-IR01/T01/X01/E01 | E06 order/GriTS/editability/CER | T012,T013,T015,T022 |
| RQ06 | FR07,FR08,FR11 | Worker/batch/cache | TC-P01/P02/J02 | E07 p95/VRAM/parity | T014,T019,T026 |
| Product capture | FR02–FR05 | Web, API, storage, geometry | TC-U01/G01/UI02/S01 | Successful ingest; no invalid artifacts | T017,T018,T021 |
| Product review | FR09,FR14,FR15 | Workspace/revisions | TC-UI01/E01/IR01 | User flow, immutable raw | T020,T022 |
| Export/history | FR16,FR17 | Export/storage/lifecycle | TC-X01/X02/S03 | Native fidelity, purge | T015,T016,T020,T023 |
| Security/NFR | FR01,FR17 | Auth, storage, retention | TC-S01/S02/S03/O01 | No high severity, RPO/RTO | T017,T026,T027 |
| Research reproducibility | FR18 | Registry/data/evaluation | TC-D01/AI02/C01 | Manifest lock, CI/metrics | T001,T003,T005,T025 |

## 15.8. Hội đồng phản biện kỹ thuật: kết luận tự rà soát
| Câu hỏi phản biện | Kết luận thiết kế / tồn tại | Gate |
| Có đóng góp khoa học hay chỉ tích hợp? | Hypotheses, paired baselines, ablation, adaptive policy; kết quả/novelty chưa chứng minh | G9 |
| Đã tận dụng hai model? | Bắt buộc NAFNet_M4 và VietOCR, strict audit; không dùng OCR cloud | G0/G2 |
| Dataset đủ? | Public + self data + independent real set proposed; số lượng/rights thực tế chưa biết | G1 |
| Có leakage? | Group/edition/pHash/text overlap, subset DocLayNet check, test lock | G1 |
| >90% rõ chưa? | Micro CER <0,10 e2e before correction, failure counted, NFC/CI | G9 |
| Bảo toàn dấu/nội dung? | Raw retained, OCR-aware constraints, guardrail and review; must validate | G2/G9 |
| Word editable? | Native text, table spans, image crops, no page screenshot; preview and OOXML tests | G5 |
| Kiến trúc quá phức tạp? | Modular backend + queue worker, local storage, optional MLOps, no K8s | G6/G10 |
| Hợp đồng nhất quán? | Canonical coordinates, IR validation, versioned API/DDL and traceability; runtime integration chưa thực thi | G3/G6 |
| AI agent đủ để bắt đầu? | WBS, DoD, contracts, audit manifest; blocked on checkpoint/source/log and exact environment | G0 |
Kết luận: thiết kế đủ để bắt đầu implementation và thực nghiệm có kiểm soát, không phải bằng chứng sản phẩm đã hoàn thành. Ưu tiên ngay: (1) audit model/assets/licenses; (2) lock test and benchmark; (3) vertical slice canonical→M4/raw→DB→VietOCR→IR→DOCX; (4) validate table/layout and adaptive policy; (5) UI and integration; (6) independent test/report. Chưa có kết quả model, code chạy, dữ liệu cục bộ hoặc GPU inventory nên các chỉ tiêu đều cần xác minh. Không nên dành phần lớn thời gian xây giao diện trước khi chứng minh accuracy, coordinate integrity và native export.
