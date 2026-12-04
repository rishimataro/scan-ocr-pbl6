# Lộ trình triển khai sau audit

Ngày: 26/11/2026. **Proposed — chưa được phê duyệt triển khai.** Báo cáo này không cho phép thay source, contract, schema, checkpoint, dataset hoặc Drive. Giữ tên đề tài và hai tài sản VietOCR/NAFNet M4.

## Cách lập kế hoạch

Roadmap kế thừa mã nguồn, adapter, notebooks và kết quả hiện có; không copy nguyên T001–T027 thành công việc mới. [Gap analysis](SPECIFICATION_GAP_ANALYSIS.md) là căn cứ requirement; [Architecture alignment](ARCHITECTURE_ALIGNMENT.md) là căn cứ ranh giới; [AI](AI_MODEL_AUDIT.md) và [Dataset audit](DATASET_AUDIT.md) định nghĩa tài sản/giới hạn.

Ước lượng là **ngày công kỹ thuật**, không là ngày lịch, không là GPU-hours và chưa biết số người thực hiện. Range phản ánh mức chưa rõ dependency/GT, chưa đo velocity. Training wait/runtime của Colab Free không xác định và không cộng như thời gian chắc chắn. Không đưa tỷ lệ phần trăm hoàn thành vì chưa có trọng số requirement được duyệt; một model smoke không đồng nghĩa hoàn thành module sản phẩm.

Phân vai: local CPU làm code/contracts/data audit/GT review/test; Colab Free chỉ cho compute đã duyệt; Drive lưu research blobs/checkpoints/logs; Git lưu code/config/schema/protocol/manifests nhỏ và báo cáo. Không đưa dataset/weights vào Git. Việc có thể song song chỉ khởi động khi cùng dùng một contract/version đã thống nhất, không sửa cùng artifact tùy ý.

## Gate hiện tại

G0 audit documents đã được tạo; hai model qua tiny synthetic CPU strict smoke, sáu ASGI classic/error checks; 32/33 safe unittest pass. **G0 của đặc tả chưa hoàn tất cho production**: test notebook drift fail, dependency lock/real-page checkpoint smoke/license/source provenance còn thiếu, validator bị chặn bởi jsonschema, semantic negative probes cho thấy thiếu checks. Không gán task T001/T002 “Done” chỉ vì audit xong. Integration/E2E, coverage80%, independent CER<0,10 chưa xác minh.

## Phases và Definition of Done

### Phase 0 — Chốt audit và phạm vi phát triển (1–2 ngày công review sau báo cáo)

- **Mục tiêu/phạm vi:** chủ đề tài review 10 báo cáo, quyết định conflicts/ADR và scope acceptance; không sửa code trong phase audit hiện tại.
- **Reuse:** docs/requirements, contracts, .specify và tài sản local/Drive đã inventory. **Missing:** quyết định owner/priorities/contract dispositions; full metadata một số run Drive.
- **Dependencies:** báo cáo này và Conflict Register. **Research:** xác nhận historical test exposure và quyền dataset/checkpoint. **Technical:** chọn canonical source giữa src/code/notebook bundles trên bằng chứng, không xóa nhánh cũ. **Training:** không.
- **Testing:** review reproduction commands, model hashes và safe-test failure. **Skills:** software-architecture, adr-authoring, verification-before-completion.
- **Deliverables:** quyết định được ghi có scope/authority; backlog giữ T IDs và residual work. **AC/DoD:** mỗi conflict có người quyết định hoặc blocker rõ; không Accepted ADR giả; có yêu cầu triển khai tiếp theo. **Risks:** hiểu nhầm “audit hoàn tất” là “sản phẩm ready”.

### Phase 1 — Environment, manifests và independent benchmark foundation (10–18 ngày công)

- **Mục tiêu/phạm vi:** có baseline tái tạo được và protocol GT/metric đáng tin trước tối ưu. T001 residual, T002–T005; FR18/NFR01/08/11, RQ01–06.
- **Reuse:** .venv smoke evidence, config/metrics/hash sidecars, N2 packaging/group tests, scan evaluation normalization/bootstrap. **Missing:** dependency locks CPU/GPU, rights ledger, source-level duplicate graph, full-page GT, valid eval CSV/contract negatives.
- **Dependencies:** Phase0; rights cần trước dùng dữ liệu mới. **Research:** khóa normalization NFC/micro CER, failure denominator, page/source grouping và adjudication. **Technical:** kiểm dependency completeness, notebook embedded-code drift, typed manifests và contract validation gaps sau duyệt.
- **Training:** không bắt buộc. **Testing:** import/strict load, corrupted/mismatch fixtures, duplicate cross-split, CSV/schema/OpenAPI/SQL negatives; không sửa test để che lỗi. **Skills:** deep-learning-pytorch, computer-vision-opencv, secure-software-engineering, test-master/verification.
- **Deliverables:** locks và compatibility table, model/dataset manifest, licensed GT pilot + frozen split protocol, evaluator fixtures. **AC/DoD:** không overlap group/derived variant; failure counted; semantic negatives bị reject; environment blockers ghi rõ; notebook test pass sau fix được review. Full GT có thể tiếp tục annotation song song các phase sau. **Risk:** thiếu provenance/book rights làm chậm foundation.

### Phase 2 — Xác minh và chuẩn hóa integration hai model hiện có (4–7 ngày công)

- **Mục tiêu/phạm vi:** reuse thực sự M4/M4d và inherited Stage3 qua contracts; T006/T007, phần T010; FR08/11, NFR11/14.
- **Reuse:** restore_model, DeployedVietOCR, hashes, width buckets và checkpoint inference có sẵn. **Missing:** uniform manifests/errors/confidence semantics, real-page smoke, CPU/GPU parity/tile profile.
- **Dependencies:** Phase1 locks/rights/manifests. **Research:** phân tách lỗi detection vs recognition; M4d OCR regression/DocLayNet test chỉ sau candidate lock; test đã mở không tune. **Technical:** restricted strict loading, shape/range/error contracts và inference preprocessing pin.
- **Training:** chỉ conditional theo val error analysis; mặc định chưa train. **Testing:** one licensed page/crop, no-download guarantee, SHA/vocab mismatch, empty/long line, finite outputs, parity có tolerance. **Skills:** deep-learning-pytorch, computer-vision-opencv, verification-before-completion.
- **Deliverables:** adapters verified trong exact environment, model cards, genuine smoke logs và limitations. **AC/DoD:** raw/preprocess/decode không đổi vô tình, no silent fallback/weight replacement; archived Stage4 vẫn giữ. **Risks:** upstream/library drift; inherited model bị gắn nhãn sai.

### Phase 3 — Geometry, quality và adaptive pipeline (6–10 ngày công)

- **Mục tiêu/phạm vi:** canonical page/transform provenance, quality reasons và raw/OpenCV/M4 selection; T011, một phần T014; FR05/06/08/09, RQ01/02.
- **Reuse:** OpenCV quad/deskew, enhance_1a, restoration inference; optional UVDoc source. **Missing:** canonical mapping persisted, quality report và calibrated policy, transparent fallback/OOM semantics.
- **Dependencies:** Phase2 và validation pilot Phase1; final adaptive calibration còn phụ thuộc detector ở Phase4. **Research:** val paired CER + preservation, clean bypass, policy ablation; không tune trên test đã xem. **Technical:** geometry/quality stages, candidates and decision record, bounded profile.
- **Training:** không mặc định; UVDoc weights acquisition/rights cần gate riêng. **Testing:** transform roundtrip≤1px, invalid quads, dark/blur/blank/clean, OOM/timeout fallback strict vs interactive. **Skills:** computer-vision-opencv, codebase-design, verification.
- **Deliverables:** deterministic geometry fixtures + candidate provenance, policy val report. **AC/DoD:** không dùng PSNR/confidence làm true CER; candidate selection có reason; không silently drop failed page. **Risks:** nét/dấu bị mất, global pooling làm tile khác full page.

### Phase 4 — Text detection và layout (7–12 ngày công)

- **Mục tiêu/phạm vi:** polygon lines, layout classes và reading-order evidence; T008/T009 phần layout; FR10/12, RQ03/04.
- **Reuse:** heuristic line detector/layout baseline, Paddle subprocess pattern. **Missing:** model/runtime/weights/license pins, class mapping, line/layout annotations, unmatched/orphan retention.
- **Dependencies:** Phase1 manifests/rights + Phase2 recognition; geometry contract Phase3. **Research:** DB/layout candidates trên validation, F1/AP/order coverage + latency và small accents; benchmark heuristic trước chọn. **Technical:** adapters tách recognition, inverse-resize/pad transforms và region association.
- **Training:** thử pretrained có quyền trước; fine-tune layout/detection chỉ nếu error evidence và budget đủ; không tự thêm YOLO. **Testing:** two-column, rotated/tiny text, figure-only/blank, overlapping regions, missing model explicit. **Skills:** computer-vision-opencv, deep-learning-pytorch, codebase-design.
- **Deliverables:** pinned detector/layout adapter, task-specific evaluation report. **AC/DoD:** line polygons valid canonical coords, orphan lines không mất, failed/unsupported states rõ; thresholds chọn val. **Risks:** Paddle/PyTorch conflict, domain shift Vietnamese.

### Phase 5 — Table structure, IR và fusion (7–12 ngày công)

- **Mục tiêu/phạm vi:** complete IR semantics, reading order graph, cell spans, immutable raw; T009 table, T012/T013; FR12–15, RQ05.
- **Reuse:** ruled-grid heuristic, Block/Row structures, official IR schema/example. **Missing:** robust merged/blank/borderless topology, parent cycle/bounds checks, full mapping+provenance.
- **Dependencies:** contract conflict dispositions Phase1; detector/layout Phase4. IR schema/fixtures có thể bắt đầu song song Phase2–4; fusion cần stage contracts ổn định. **Research:** GriTS/order/editability fixture + Vietnamese tables. **Technical:** semantic validator, line-to-cell assignment, no fake spans, graph cycle/error handling.
- **Training:** không cho IR; TATR fallback chỉ candidate sau evaluation và rights. **Testing:** JSON Schema + semantic negative, 2×3 merged table, overlaps/gaps/outside-parent, orphan text and failed page warnings. **Skills:** codebase-design, api-design-and-evolution (khi contract review), computer-vision-opencv, test-master.
- **Deliverables:** validated IR mapper/validator and table topology. **AC/DoD:** no duplicate/drop IDs/lines, raw preserved; semantic negative probes hiện đang lọt phải fail; fixtures đúng schema đã duyệt. **Risks:** contracts hợp lệ hình thức nhưng sai meaning.

### Phase 6 — Document reconstruction và export (6–10 ngày công)

- **Mục tiêu/phạm vi:** native DOCX và PDF phân loại rõ; T015/T016; FR16, NFR12, RQ05.
- **Reuse:** layout_doc.build_docx native text/tables/figures. **Missing:** revision-based renderer, merged cells mapping, figures-only page fix, PDF sandbox, fonts/diagnostics.
- **Dependencies:** Phase5 IR; dependencies được pin Phase1. **Research:** fidelity/read order/table/editability rubric, so sánh với baseline thay vì chỉ screenshot. **Technical:** IR→native paragraphs/headings/tables/spans/figures, PDF converter/timeouts.
- **Training:** không. **Testing:** inspect OOXML w:p/w:tbl/gridSpan/vMerge, open Word/LibreOffice, selectable PDF text, fonts/overflow, converter fail giữ DOCX. **Skills:** docx/pdf theo tác vụ, computer-vision-opencv, verification.
- **Deliverables:** exports và diagnostics từ revision fixtures. **AC/DoD:** không whole-page image masquerading as editable doc; image PDF label explicit; older export immutable. **Risks:** font rights, conversion fidelity/security.

### Phase 7 — Backend domain, storage và durable jobs (12–20 ngày công)

- **Mục tiêu/phạm vi:** T014 residual, T017–T020; FR01–03/05/07/14–17, NFR04–09/13/14.
- **Reuse:** FastAPI app knowledge, inference stages, OpenAPI/SQL mẫu sau resolve conflicts. **Missing:** DB/migrations/auth/owner checks, storage quotas/retention, jobs/outbox/leases/SSE, revisions/ETag/export jobs.
- **Dependencies:** Phase0 architecture approval, Phase1 locks/contracts, Phase5 IR; orchestrator hoàn thiện sau Phase3–5. Auth/storage skeleton có thể song song CV khi contracts chốt. **Research:** latency and recovery evidence, không train. **Technical:** bounded ingest/PDF, authoritative metadata, idempotent async stages, revision clone/pin, purge.
- **Training:** không. **Testing:** real DB/storage/broker integration, cross-owner/CSRF, wrong magic/pixels/limits, rollback, duplicate delivery, crash-after-commit, cancel/partial, two-tab conflict. **Skills:** fastapi-expert, secure-software-engineering, data-architect/sql-pro theo scope, verification.
- **Deliverables:** contract-conformant API + worker CLI, migration/restore evidence. **AC/DoD:** web request không chạy model, no duplicate revision, old corrections không bị overwritten, protected downloads revoked on delete. **Risks:** async races/resource saturation; legacy demo phải giữ scope local.

### Phase 8 — Frontend workspace và acquisition (10–17 ngày công)

- **Mục tiêu/phạm vi:** T021–T023; FR02–05/09/14–18, NFR10/14.
- **Reuse:** demo interaction/SVG/before-after behavior, no React implementation reuse claim. **Missing:** camera/file scanner import, multi-page prepare, typed client, revision/IME editor, table inspector, conflict/partial UI/history.
- **Dependencies:** React ADR và API/IR contract stable; API test fixtures phải visibly test-only. Live flow Phase7. **Research:** UX evaluation người dùng thực và editing effort. **Technical:** capture permission/fallback, canonical overlays, raw vs corrected/review status, ETag draft recovery.
- **Training:** không. **Testing:** Playwright critical flow + mobile permission-denied, stream stop, keyboard focus, Vietnamese IME/accents, zoom/bbox alignment, old export revision. **Skills:** secure-software-engineering, test-master; không Flutter/Dart skills vì không có app đó.
- **Deliverables:** usable workspace + traceable review UI. **AC/DoD:** live model output trong actual demo, no fake progress/charts, two-tab conflicts visible; no secret/PII telemetry. **Risks:** UI migration expands scope, box coordinate drift.

### Phase 9 — System integration và recovery (5–8 ngày công)

- **Mục tiêu/phạm vi:** T024; upload→job→real OCR→IR→review→DOCX/PDF, missing resource/partial/cancel/retry.
- **Reuse:** all previous stages/tests, original demo baseline. **Missing:** exercised full story và trace/correlation. **Dependencies:** Phase6–8 plus licensed real sample.
- **Research:** identify failure contribution per stage; **Technical:** integrate contracts without replacing snapshots; **Training:** không.
- **Testing:** real checkpoint smoke, E2E multi-page and negative paths, broker redelivery, export timeout, owner isolation, coverage core≥80% đo thật. **Skills:** test-master, fastapi-expert, verification.
- **Deliverables:** integration report with run/hash/environment and raw artifacts. **AC/DoD:** fixture CI pass và actual-model live flow pass được phân biệt; no unresolved high-severity integration defects. **Risks:** unit test green không chứng minh live models.

### Phase 10 — Scientific experiments và optimization (6–12 ngày công phân tích; compute/chờ riêng)

- **Mục tiêu/phạm vi:** T010 conditional/T025; RQ01–06, FR18/NFR01/02/11.
- **Reuse:** historical image metrics/ablation/seeds as exploratory evidence, metric scripts and locked baseline. **Missing:** independent full-page confirmation set, failure strata + CIs, detection/layout/table + E2E latency rubric.
- **Dependencies:** frozen data Phase1 + integrated pipeline Phase9. Validation profiling có thể làm sớm; confirmation test chỉ sau lock. **Research:** applicable E01–E09/B0–B6, paired enhancement impact on CER/WER, missed-region denominator, device/domain/long-line strata, cluster bootstrap by source.
- **Technical:** output provenance, strict evaluation no silent fallback, batch/tile/precision ablations validation-only. **Training:** tối đa experiment nhỏ có bằng chứng cần, ưu tiên Free; early-stop/resume/safe promotion. Không retune trên frozen test.
- **Testing:** evaluator fixtures, known edit distances, empty/missing predictions count, no train/test overlap, CPU/GPU parity. **Skills:** deep-learning-pytorch, computer-vision-opencv, verification.
- **Deliverables:** scientific results, confidence intervals, negative findings, model cards/reproducible runs. **AC/DoD:** báo actual CER; nếu≥0,10 ghi chưa đạt mục tiêu, không đổi metric/loại hard cases. **Risks:** non-independent sources và limited annotations; test already exposed cần new holdout.

### Phase 11 — Security, performance, deployment và handoff (7–12 ngày công)

- **Mục tiêu/phạm vi:** T026/T027; NFR02–10/12/13, release gate.
- **Reuse:** compatibility matrix, local app, templates/deployment design. **Missing:** pinned container images/Compose/CI, resource quotas, privacy/backup restore/SBOM/ops evidence.
- **Dependencies:** Phase9; scientific/rights conclusions Phase10 trước claim/release. **Research:** report limits và operational monitoring signals, no auto retrain. **Technical:** CPU/GPU profiles, private volumes/models read-only, converter no-network sandbox, retention/purge, restore, rollback.
- **Training:** không. **Testing:** 30+ licensed pages warm/cold p50/p95, 5 metadata users,20 queued jobs, security negatives, backup+object+tombstone restore, dependency/secrets/license checks. **Skills:** devops-engineer, secure-software-engineering, monitoring-expert và verification (đọc trước execution).
- **Deliverables:** runnable local release, deployment/runbook, privacy/known limits, test evidence. **AC/DoD:** no unresolved critical/high security release risk; measured NFR targets được so rõ Proposed vs observed; no commercial distribution without rights; user explicitly authorizes release. **Risks:** GPU portability/font/license/operational complexity.

## Feature breakdown và liên kết requirement/task

| Feature đề xuất | Task hiện có tái dùng | FR/NFR và nghiên cứu | Dependency / nơi thực hiện |
|---|---|---|---|
| F01 Asset manifests + compatibility + contract validation foundation | T001 residual,T002 | FR18,NFR08/11; enables all RQ | Phase0; local CPU, no training |
| F02 Source-disjoint dataset + GT + metrics | T003–005 | FR18,NFR01/11; RQ01–06 | F01; local annotation/CPU, blobs Drive |
| F03 Existing M4/VietOCR adapters | T006/007 | FR08/11,NFR11; RQ01/03 | F01; local CPU, optional Colab parity |
| F04 Geometry/quality/policy | T011 | FR05/06/08/09; RQ01/02 | F02/03; policy final needs F05 |
| F05 Detector/layout adapters | T008/009 part | FR10/12; RQ03/04 | F02/03 + canonical geometry |
| F06 Table/IR/order | T009 part,T012/013 | FR12–15,NFR14; RQ05 | IR start F01; fusion needs F05 |
| F07 Reconstruction/export | T015/016 | FR16,NFR12; RQ05 | F06; CPU |
| F08 Backend/jobs/storage | T014,T017–020 | FR01–03/05/07/14–17,NFR04–09/13/14; RQ06 | Contract+IR; durable integration needs F03–06 |
| F09 Capture/workspace | T021–023 | FR04/09/14–18,NFR10 | F08/06, frontend ADR |
| F10 Integration | T024 | All applicable FR,NFR08; enables RQ eval | F07–09 |
| F11 Scientific confirmation | T010 conditional,T025 | FR18,NFR01/02/11; RQ01–06 | F02 + F10; val before locked test |
| F12 Operations/release | T026/027 | NFR02–10/12/13 | F10/11 + rights; local first |

Không khai báo tất cả feature là `specs/*` ngay trong audit. Reuse requirement IDs và contracts, mỗi feature sau này chỉ thêm scope/AC/plan/tasks riêng. T010 không chạy chỉ để tick một task; kết luận “chưa cần train” có cơ sở là kết quả hợp lệ.

## Thứ tự, song song và ước lượng

Critical path: approve scope → F01 → dataset/metric pilot → F03 → F04/F05 → F06 → F07/F08 → F09 → F10 → F11/F12. Full GT annotation chạy song song từ F02, nhưng final independent test phải khóa trước selection/confirmation. IR validation bắt đầu ngay sau contract resolution, trước model adapter completion. Backend foundation và CV chỉ song song khi contract/coordinate versions ổn định. PDF/export chạy CPU, không chiếm GPU training slot.

Tổng các phase1–11 là **80–138 ngày công** (10+4+6+7+7+6+12+10+5+6+7 đến 18+7+10+12+12+10+20+17+8+12+12), cộng phase0 review1–2 thành **81–140**. Không là cam kết lịch; chưa tính tăng scope, làm lại rights/GT hoặc chờ Colab. Tái ước lượng sau F01/F02 pilot và một vertical slice. Không cộng effort task mẫu vào tổng lần nữa; các ranges này đã giảm phần code/model hiện có, vẫn giữ chi phí verification/integration thực tế.

## Feature đầu tiên đề xuất: F01

Một slice có thể review trong **4–7 ngày công** thuộc Phase1: (a) manifest hai deployed checkpoints/config/vocab và baseline originals; (b) dependency completeness/locks từ environment đã smoke; (c) giải quyết notebook source drift và contract-negative gaps theo conflict approval; (d) strict real licensed sample smoke + model mismatch tests. Không train, không đổi kiến trúc model, không sửa frozen test; outputs gồm manifest, compatibility evidence, test log và proposed changes reviewed. Người dùng cần duyệt kiến trúc/roadmap và giao yêu cầu triển khai trước khi bắt đầu. Sau F01, F02 GT/benchmark là ưu tiên nghiên cứu kế tiếp, không xây UI lớn hoặc train thêm ngay.
