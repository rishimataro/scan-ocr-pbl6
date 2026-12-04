# Đối chiếu đặc tả và hiện trạng — audit 2026-11-26

Phạm vi: kiểm tra và lập kế hoạch; không triển khai, sửa contracts, huấn luyện, cài dependency hoặc thay đổi Google Drive. Root audit bổ sung tiny synthetic CPU smoke có kiểm hash/restricted load; không chạy training hay benchmark real-page. Báo cáo này ghi nhận evidence tĩnh và kiểm tra nhẹ. `PARTIAL` là có mã liên quan nhưng chưa đủ AC; `MISSING` là không tìm thấy trong ứng dụng hiện hành đã kiểm; `CONTRADICTS` là hành vi hiện tại trái contract; `UNVERIFIED` là chưa có phép đo phù hợp. Không quy đổi các nhãn thành phần trăm hoàn thành.

## 1. Nguồn chính thức và phạm vi đọc

- Đọc toàn bộ `docs/requirements/PRODUCT_SPECIFICATION.md`: 15 chương và phụ lục A/B/C; 18 FR,14 NFR,6 RQ,12 stage,27 WBS task,23 test ID.
- Đọc `docs/requirements/AGENTS.md`, `README.md`, ba config, tám contracts. Đối chiếu bằng nội dung 13 extracts `docs/{PRD,SRS,SDD,AI_SPEC,DATASET_SPEC,EXPERIMENT_SPEC,API_SPEC,DATABASE_SPEC,IMPLEMENTATION_PLAN,TASKS,TEST_PLAN,DEPLOYMENT,REFERENCES}.md` với master: nội dung cùng chương trùng, khác duy nhất relative image paths; TASKS chỉ trích WBS/risk/RTM. Không phát hiện drift nghiệp vụ giữa các extract.
- Đọc 13 DOT source trong `docs/requirements/diagrams/`: context,container,component,sequence,activity,dfd,deployment,erd,ir,job,pipeline,ui,workspace. PNG tương ứng tồn tại; chưa kiểm thị giác từng PNG. DOCX `Intelligent_Document_Digitization_Product_Specification.docx` tồn tại; không cần parse/render độc lập vì Markdown đầy đủ, chưa khẳng định DOCX byte-equivalent.
- Alias `Intelligent_Document_Digitization_Product_Specification.md` và `Document_Digitization_AI_Coding_Agent_Handoff.zip`: **MISSING trong inventory repository đã tìm**. Master Markdown và thư mục handoff đã unpack có đủ nội dung chính; không tạo bản giả để lấp alias.
- `.specify` metadata/templates/constitution/workflow và actual Spec Kit skills đọc để xác định readiness; xem `SPEC_KIT_ADOPTION_PLAN.md`.
- Mã ứng dụng đối chiếu: `src/demo_app.py`, `src/demo_page.html`, `src/ocr_pipeline.py`, `src/layout_doc.py`, `src/deployed_vietocr.py`, `src/restore_model.py`, `src/vietocr_scan_eval.py`; thêm evidence từ code audit trong cùng phiên. Các notebook/model/dataset/Drive có báo cáo chuyên trách; không suy từ một file rằng mọi module đều hoàn thiện.

Thứ tự nguồn sự thật: yêu cầu hiện tại của người dùng xác định boundary; PRODUCT_SPECIFICATION/SRS/AC/contracts định nghĩa hành vi mong muốn; code/config/metadata/log thực xác định hiện trạng và kiến trúc model; run artifacts có protocol xác định kết quả; AGENTS/constitution đã ratify xác định quy tắc phát triển. `.specify/memory/constitution.md` hiện là template, không phải chính sách đã ratify. Nếu hai nguồn mâu thuẫn, giữ cả hai và ghi conflict, không ghi đè âm thầm.

## 2. Kiến trúc đề xuất và hiện thực

`PRODUCT_SPECIFICATION.md:396–457` chọn **Proposed** modular Python backend/FastAPI + React/TypeScript/Vite + PostgreSQL/SQLAlchemy/Alembic + Celery/Redis/outbox + local artifact store + CPU export worker/LibreOffice. Paddle DB/PP-DocLayout và TATR là ứng viên bổ sung độc lập, không thay VietOCR. DVC/MLflow local tùy chọn; không yêu cầu K8s/microservices. Phiên bản pin sau compatibility smoke. `AGENTS.md:7` nói mọi design parameter PROPOSED cho đến validation.

Hiện thực là FastAPI demo + vanilla HTML/JS; PyTorch/OpenCV/VietOCR, geometric/layout/table heuristics và native DOCX baseline có thật. Không có evidence Flutter/Dart hoặc React build trong application scope. Vì vậy không thực hiện migration frontend trong audit; quyết định tái sử dụng/di chuyển UI cần ADR theo effort, camera/editor/table/overlay và testability. Không lấy pipeline thiết kế hoặc diagram làm bằng chứng DB/queue/export PDF đã tồn tại.

## 3. Traceability toàn bộ SRS

Nguồn dòng bên dưới là `docs/requirements/docs/SRS.md`; số dòng chỉ vào AC/NFR, không chỉ tiêu đề. Task là **đề xuất phân bổ từ WBS**, không phải completion claim. Tên TC giữ nguyên từ TEST_PLAN. FR có mapping trong RTM gốc nhưng NFR chưa được liệt kê từng ID ở CSV; bảng này bổ sung audit coverage, không sửa CSV.

### 3.1. Chức năng FR01–FR18

| ID / AC source | Điều kiện nghiệm thu chính | TC | WBS liên quan | Trạng thái | Evidence / gap |
|---|---|---|---|---|---|
| FR01 SRS:15 | Hai owner cô lập; revoke session | TC-S02 | T017,T026 | MISSING | Không auth/session/owner dependency tại các route `src/demo_app.py:86–242`; mặc định loopback `:248` chỉ giảm bề mặt mạng. |
| FR02 SRS:28 | Create/list/get/update đúng owner; không revision giả | TC-U01 | T017,T018 | MISSING | Không document repository/lifecycle/UUID bền vững; chỉ JOBS trong RAM `src/demo_app.py:169–178`. |
| FR03 SRS:41 | Ảnh/PDF hợp lệ; reject magic/pixel bomb; rollback | TC-S01,TC-U01 | T017,T018 | PARTIAL | Nhận raw image body, kiểm 25 MiB sau read và cv2 decode `src/demo_app.py:112–120,153–156`; chưa PDF/multipart/page limit/decoded pixel guard/rollback. |
| FR04 SRS:54 | Capture/retake; denied permission fallback; không tự gửi ảnh | TC-UI02 | T018,T021 | MISSING | UI file/drop/paste `src/demo_page.html:177–193`; không getUserMedia/capture browser. Firmware/capture ảnh ESP32 không đồng nghĩa camera workflow này. |
| FR05 SRS:67 | Reorder 3 trang; roundtrip transform ≤1 px; snapshot bất biến | TC-G01,TC-U01 | T011,T018,T021 | PARTIAL | Có geometric/dewarp lựa chọn `src/demo_app.py:130–150`; chưa page collection/reorder/corner editing/snapshot/transform provenance. |
| FR06 SRS:80 | Blur flag theo config; clean bypass; report hash | TC-AI03 | T011 | MISSING | Manual method selector `src/demo_app.py:130–150`; dewarp_auto là định tuyến hình học, chưa QualityReport hoặc adaptive enhancement. |
| FR07 SRS:93 | Idempotency/crash retry; cancel không sinh revision cuối | TC-J01,TC-J02 | T014,T019 | CONTRADICTS | Inference trong request handler `src/demo_app.py:153–166,211–242`; JOBS tối đa 8 phiên RAM `:169–178`, không queue/outbox/SSE/cancel. |
| FR08 SRS:106 | M4 strict/finite; fallback ghi lại; không mock ngầm | TC-G01,TC-AI03 | T006,T011,T014 | PARTIAL | Có NAFNet/load state_dict/tiled inference `src/restore_model.py:61–96,136–141,166–208`; hash M4d kiểm `src/demo_app.py:63–70`. Root tiny synthetic smoke strict/hash/finite đã pass; chưa real-page/policy/provenance/OOM contract thống nhất. |
| FR09 SRS:119 | Original SHA giữ nguyên; zoom sync/overlay đúng | TC-UI01 | T011,T022 | PARTIAL | UI compare trước/sau `src/demo_page.html:286–305`, OCR raw compare `src/demo_app.py:235–242`; thiếu artifact hash và inverse canonical overlay. |
| FR10 SRS:132 | Bounds fixture; F1 validation; đếm missed lines | TC-AI04,TC-G01 | T008,T014 | PARTIAL | Có detector cổ điển `src/ocr_pipeline.py:99–197`; chưa DB standalone contract, polygon/confidence/id transform, matched F1 gate. |
| FR11 SRS:145 | Strict load/NFC; CER e2e độc lập <0,10 được đo | TC-AI01,TC-AI02 | T007,T010,T025 | PARTIAL | Giữ VietOCR, hash và strict=True `src/deployed_vietocr.py:17–45`; OCR bucket `:47–65`. Có metric crop, chưa chứng minh P3 full page trước review; score normalization khác đặc tả `src/vietocr_scan_eval.py:178–229`. |
| FR12 SRS:158 | Two-column order; IDs duy nhất; AP/coverage báo cáo | TC-IR01,TC-AI04 | T009,T013,T025 | PARTIAL | Layout/rule/order đáng kể `src/layout_doc.py:357–460`; PP model assets chưa có theo code audit; dòng sort gần row-major `src/ocr_pipeline.py:196`; thiếu IR order graph/no-drop invariant. |
| FR13 SRS:171 | 2×3 merged grid native; reject overlap; GriTS | TC-T01,TC-X01 | T009,T012,T013,T022 | PARTIAL | Có ruled grid `src/layout_doc.py:99–119,385–405`; chưa spans/validated TableGrid/edit replacement; structure tokens worker không được dùng hoàn chỉnh. Không gọi đây là table recognition hoàn chỉnh. |
| FR14 SRS:184 | Schema/semantics pass; bbox-text sync; failed page hiện rõ | TC-IR01,TC-UI01 | T012,T013,T020,T022 | PARTIAL | Có overlay dòng/layout preview `src/demo_page.html:236–263`; output {box,text} `src/ocr_pipeline.py:323`, chưa DocumentIR revision/provenance. Design schema không được nối vào demo. |
| FR15 SRS:197 | Sửa dấu giữ raw/score; conflict 2 tab; export cũ bất biến | TC-E01,TC-T01 | T020,T022 | MISSING | OCR read-only/copy `src/demo_page.html:239–273`; không patch ops/ETag/base revision/correction audit. |
| FR16 SRS:210 | OOXML paragraphs/spans native; PDF searchable | TC-X01,TC-X02 | T015,T016,T020 | PARTIAL | DOCX native thực có `src/layout_doc.py:473–616`, endpoint `src/demo_app.py:201–208`; chưa PDF/preview sandbox, merged spans, revision pin/diagnostics/OOXML acceptance test. |
| FR17 SRS:223 | Delete revoke/purge ≤24h; profile pin không đổi | TC-S03,TC-J02 | T017,T019,T020,T023,T026 | MISSING | RAM eviction `src/demo_app.py:169–178` không phải retention/tombstone; method map hằng `:31–37` không phải audited immutable profile registry. |
| FR18 SRS:236 | Fixture reproducible; fail split leakage; kết quả chỉ run thật | TC-AI01,TC-AI02,TC-D01 | T001,T003,T004,T005,T025 | PARTIAL | Có evaluation/data tooling và reports nghiên cứu; chưa unified EvaluationRun/dataset-rights/frozen P3 gate/dashboard. B0–B6 template không phải số liệu thực. |

### 3.2. Phi chức năng NFR01–NFR14

| ID / source | Ngưỡng / kiểm chứng bắt buộc | TC | WBS đề xuất | Trạng thái | Evidence / gap |
|---|---|---|---|---|---|
| NFR01 SRS:242 | P3 micro CER <0,10; count missed; CI | TC-AI01 | T004,T005,T025 | UNVERIFIED | Metric crop/normalization hiện tại chưa tương đương P3; không được suy accuracy từ PSNR/SSIM hoặc fine-tune validation. |
| NFR02 SRS:243 | GPU p95≤30s, CPU≤120s, ≤8MP; ≥30 trang warm/cold | TC-P01 | T014,T026 | UNVERIFIED | Chỉ tiny synthetic CPU smoke; chưa real-page≥30 benchmark. UI thông báo/README tốc độ không chứng minh p95 trên protocol. |
| NFR03 SRS:244 | 5 metadata users, 5 phút, p95≤500ms, errors<1% | TC-P02 | T017,T019,T026 | UNVERIFIED | Chưa metadata backend bền vững; chưa Locust/k6 load gate. |
| NFR04 SRS:245 | 25MiB/file,40pages/doc,25MP/page sau decode | TC-S01 | T017,T018,T026 | PARTIAL | 25MiB check có, body read toàn bộ trước kiểm, chưa decoded pixels/PDF/pages limit `src/demo_app.py:112–120,156,220`. |
| NFR05 SRS:246 | Durable retry/crash, progress monotonic, cancel | TC-J02 | T014,T019,T026 | CONTRADICTS | JOBS RAM 8 phiên; không persisted stages/state machine/outbox `src/demo_app.py:169–178`. |
| NFR06 SRS:247 | Owner isolation, URL TTL, TLS remote, no secrets | TC-S02 | T017,T026 | MISSING | Loopback default có; không auth/CSRF/owner/rate limit ở demo routes. Chưa xác minh secret scan toàn bộ lịch sử. |
| NFR07 SRS:248 | Local-first;30day retention;purge24h | TC-S03 | T017,T023,T026 | PARTIAL | Local processing có, chưa durable owner artifacts/retention/delete/backup rotation. RAM eviction không thay policy. |
| NFR08 SRS:249 | Pin/schema/adapters/lint/types; core coverage≥80% | TC-C01 | T002,T012,T026,T027 | PARTIAL | Có tests và một số adapter; audit run root 30 selected=29pass/1fail notebook-source sync, thêm smartdoc3pass; coverage package absent, chưa đo 80%. |
| NFR09 SRS:250 | Backup DB daily; restore/release;RPO24h/RTO4h | TC-O01 | T026,T027 | MISSING | Chưa DB/object manifest backup/restore runbook thực thi; design SQL là proposed. |
| NFR10 SRS:251 | 1280 workspace/mobile capture-review; keyboard/WCAG AA | TC-UI02 | T021,T022,T026 | PARTIAL | Có CSS responsive `src/demo_page.html:24,66,80`; chưa accessible workspace/capture/browser compatibility test. |
| NFR11 SRS:252 | Model/dataset/config hashes,seed/env/hardware,versioned GT | TC-AI02,TC-D01 | T001,T003,T005,T025 | PARTIAL | VietOCR checksum/strict; manifests một số pipeline có. Không có full unified run lock/scorer contract và independent P3 reproducibility evidence. |
| NFR12 SRS:253 | Native DOCX + selectable PDF;font fallback diagnostics | TC-X01,TC-X02 | T015,T016 | PARTIAL | DOCX native có; chưa PDF/Word-LO compatibility/OOXML span gate/font fallback report. |
| NFR13 SRS:254 | Config concurrency,backpressure,CPU/GPU;no request inference | TC-P02 | T014,T019,T026 | CONTRADICTS | Direct inference trong request `src/demo_app.py:153–166,211–242`; không bounded queue/quota/worker budget. |
| NFR14 SRS:255 | Raw/source/coords giữ nguyên; corrections đúng revision | TC-IR01,TC-E01 | T012,T020,T022 | PARTIAL | Ảnh và line lưu tạm; chưa immutable artifact hashes/revision events/canonical transform chain. |

### 3.3. Câu hỏi nghiên cứu RQ01–RQ06

Nguồn: `PRODUCT_SPECIFICATION.md:8–15,861–949`; RTM máy đọc `contracts/traceability.csv:2–7`.

| RQ | Experiment | FR | WBS | Kiểm chứng và hiện trạng |
|---|---|---|---|---|
| RQ01 | E01,P1/P2/P3 | FR06,FR08,FR09 | T006,T011,T025 | So M4/raw cùng ROI/VietOCR; ΔCER+paired PSNR/SSIM,CI source-doc. Có restoration reports; chưa P3 aligned benchmark chứng minh giả thuyết. |
| RQ02 | E02,E05 | FR07,FR08 | T011,T014,T025 | Adaptive vs raw/OpenCV/always-M4; CER/latency/regret trên val frozen. Chưa calibrated enhancement policy; dewarp_auto không đủ. |
| RQ03 | E03 factorial2×2 | FR10,FR11 | T007,T008,T010,T025 | Pretrained/custom cùng arch/crops với raw/M4; CER/WER/lỗi dấu. Có custom VietOCR, chưa đầy đủ comparable protocol artifacts. |
| RQ04 | E04 | FR08,FR10,FR12 | T006,T008,T009,T025 | Raw/M4 cùng page GT; detector F1/layout AP/missed chars/Spearman. Chưa matched detection/layout benchmark full page. |
| RQ05 | E06 | FR12–FR16 | T012,T013,T015,T022 | Ablate layout/order/table trên cùng OCR; order coverage/GriTS/editability/CER. Native DOCX baseline hiện có cần bảo toàn, chưa đủ semantic/GT gates. |
| RQ06 | E07 | FR07,FR08,FR11 | T014,T019,T026 | Full/tiled,fp32/AMP,batch1/bucket cùng hardware; CER tolerance+p95/VRAM. Có tiling/buckets, chưa parity/latency study theo locked protocol. |

### 3.4. Traceability hợp đồng và pipeline

RTM gốc có 11 dòng, nhóm Product capture/review/export-history/security/reproducibility (`traceability.csv:8–12`) và sáu RQ. FR01–18 được bao phủ nếu expand range FR02–05 và FR12–16; không có cột NFR ID độc lập. Các shorthand `TC-AI03/AI01`, `TC-E01` có thể khiến parser naïve bỏ sót test; khi chuẩn hóa tương lai phải giữ crosswalk rõ từng TC. `tasks.csv` có 27 task, dependency có range Unicode và token `API contract`, không phải DAG machine-ready thuần task ID. Chưa có `specs/*/{spec,plan,tasks}.md`, WBS table không được xem là task list Spec Kit đã sinh.

| Contract / stage | FR/NFR chính | Acceptance chưa có runtime gate |
|---|---|---|
| ST01 ingest; OpenAPI Upload/PageOrder/Prepare | FR02–05,NFR04 | bounded PDF/magic/pixels/EXIF/reorder/snapshot; chưa có document lifecycle |
| ST02–05; profile.proposed.yaml; ModelManifest | FR06/08/09,NFR02/11 | quality calibration, canonical geometry, shared ROI candidate selection, recorded fallback |
| ST06–08; detector/layout/VietOCR adapters | FR10–12,NFR01/11 | independent DB detector, model-specific inverse resize/pad, class map, matched crops, accents |
| ST09–10; IR table/elements/order | FR12–14,NFR14 | topology+spans, orphan retention, parent DAG, unique IDs, same-page references |
| ST11; document_ir.schema.json + SQL revisions | FR07/14/15,NFR05/14 | semantic validator, immutable revision/hash, owner scope, commit/cancel race |
| ST12; RevisionPatch/ExportCreate + SQL export_files | FR15–17,NFR12 | ETag ops/concurrency, native spans/PDF/preview, revision pin, revoke/purge |
| REST/SSE/auth/outbox schemas | FR01/02/07/17,NFR03/05/06/13 | 38 runtime routes drift checks, session+CSRF, outbox delivery/lease/backpressure |
| EvalCreate/Metric; dataset/model registry | FR18,NFR01/08/11 | frozen P1/P2/P3 runs, rights, matched full-page GT, no tuning on test |

`document_ir.schema.json` dùng Draft2020-12, canonical pixels, raw/corrected riêng, line/cell/element geometry, homography pair. Example chứa `SYNTHETIC_FIXTURE_NOT_MODEL_OUTPUT`, heading sửa dấu và bảng 2×3 gộp. `api_examples.json` có36 entries gồm IR; 35 component examples. Đây là fixtures thiết kế, không inference/endpoint đang chạy. OpenAPI parse được3.1.0,32 paths,38 operations,38 component schemas. SQL có21 CREATE TABLE,BEGIN/COMMIT; không thực thi trên DB audit.

## 4. Conflict Register và contract defects

| ID / severity | Bằng chứng hai phía | Ảnh hưởng / hướng xử lý đề xuất |
|---|---|---|
| C01 HIGH — scope priority | PRD MoSCoW `PRODUCT_SPECIFICATION.md:78–81`: multiuser auth/two-column/merged editing Should; SRS FR01/12/13 Must `SRS:5,148,161` | Chốt scope theo MVP-A/MVP-B/v1, giữ owner field từ đầu; không tự giảm hoặc tăng scope |
| C02 HIGH — metric normalization | Spec `PRODUCT_SPECIFICATION.md:887–906` NFC+whitespace/BOM, giữ case/dấu; code `src/vietocr_scan_eval.py:178–190,212–253` tone-placement equivalence, không cùng whitespace policy, target giảm CER10% | Historical crop score không đồng nhất CER<0,10 P3. Giữ metric lịch sử nguyên vẹn, tạo scorer/version protocol mới sau phê duyệt; báo song song không rewrite lịch sử |
| C03 HIGH — trained architecture vs handoff unknown | Spec `:528–554` ghi actual architecture Unknown tại thời điểm biên soạn; hiện source/checkpoint/config assets có evidence trong audit model | Cập nhật manifest đề xuất từ evidence thực, không xem Unknown trong handoff là phủ nhận code; không đoán M4 là width64/SR |
| C04 MEDIUM — IDs | SRS:3 quy định UUID; IR schema:10–21 và example dùng p1/e1/raw-demo strings; RevisionPatch page_id generic string vs pages routes UUID | Quyết định public resource UUID và local IR IDs hay UUID toàn bộ; document mapping và update contract đồng bộ sau review |
| C05 HIGH — eval CSV lỗi cột | `configs/eval_runs.template.csv:1–8`: header23 cols, mọi row22 | NOT_EVALUATED đang rơi vào p95_seconds, status rỗng, notes thiếu. Parser có thể nhận status như số đo. Ghi task sửa template/negative CSV test trong implementation, chưa sửa audit |
| C06 HIGH — export schema vs SQL | OpenAPI ExportCreate `:5176–5207` cho docx+pdf_kind=image hoặc pdf+null; SQL `schema.sql:30` chỉ docx/null hoặc pdf/non-null | Bổ sung discriminated/conditional schema và application validation trước enqueue; contract negative cases; chưa migrate DB |
| C07 HIGH — Metric null reason | OpenAPI Metric `:5396–5430` cho value=null,reason=null và không ci ordering; SQL `schema.sql:34` không cho thiếu reason khi null/ci_low>ci_high | Đồng bộ API schema+semantic validation+DB test; không giả N/A thành0 |
| C08 HIGH — IR semantic validation thiếu | Spec `PRODUCT_SPECIFICATION.md:680` cấm cycle, out-of-bound polygons, cell ngoài table, failed page thiếu warnings; validator `:15–45` chưa kiểm đủ | In-memory negative probes đã được ACCEPT cả4 trường hợp; bổ sung full semantic gate/negative tests tương lai. Đây là defect validator thiết kế, không chứng minh live API đang có exploit |
| C09 MEDIUM — broad schema/DTO | OpenAPI ProfileCreate.config `:5250–5261` là object không field constraints; IR schema exact const1.0.0 nhưng prose cho minor additive compatibility | Model/profile validation và supported schema-version policy cần typed contract thật; generic object không chứng minh profile đã valid |
| C10 HIGH — current HTTP vs design | Demo /api/enhance,/api/ocr,/api/docx; design /api/v1 documents/jobs/revisions và deferred inference | Cần adapter/API version migration theo vertical slice; giữ demo làm baseline; không rename route phá client ngay |
| C11 MEDIUM — Spec Kit workflow mismatch | Người dùng mô tả converge trước implement nếu cần; actual converge SKILL:69–70 yêu cầu implement đã chạy; default workflow cuối implement tự động | Chỉ recommend adoption; convergence sau implementation được cho phép; không chạy bundled full cycle trong audit |
| C12 MEDIUM — resource budget | Spec `PRODUCT_SPECIFICATION.md:455,996` gợi ý GPU8–12GB/lab và12–16tuần nhóm2–4; người dùng ưu tiên Colab Free, GPU không đảm bảo | Lập lịch theo gate/effort và checkpoint/resume, không hứa GPU/T4/runtime; không lấy12–16tuần làm cam kết một người |
| C13 MEDIUM — duplicated test docs | TEST_PLAN.md và DEPLOYMENT.md cùng toàn bộ Chapter14 extract | Không sai nghiệp vụ hiện tại; tránh hai bản cập nhật rời, quản trị bằng canonical chapter references khi triển khai |

Không tự phân xử C01/C04/C11 bằng sửa specification. Quyết định cần xác nhận tập trung vào frontend path, identity mapping, release scope, metric protocol, model references/rights, DB/queue topology và budget.

## 5. Kiểm tra thực thi và giới hạn

1. Đọc `contracts/validate_contracts.py` trước chạy: chỉ đọc JSON/YAML local; không API/SQL/model/network, registry external `$ref` được gắn local. Chạy `.venv/Scripts/python.exe -B docs/requirements/contracts/validate_contracts.py` **BLOCKED** tại line4 `ModuleNotFoundError: jsonschema`. Không cài package. Lệnh `python` bare còn không có PATH; dùng interpreter .venv đã xác minh. Không báo PASS35 examples.
2. Dùng .venv Python/PyYAML đọc YAML/JSON/CSV không ghi: **PASS cấu trúc parse**, số lượng nêu ở§3.4; tasks CSV8/8 cols và27 row,RTM6/6 cols và11 row; eval CSV **FAIL23/22 cols**. Parse không tương đương OpenAPI conformance hay JSON Schema validation.
3. Trích riêng AST function `validate_semantics` và chạy trên deepcopy fixture trong RAM: bốn invalid probes self-parent cycle/outside polygon/cell outside table/failed no warnings đều không bị reject. Không thực thi top-level import jsonschema, không inference trong phép semantic probe và không sửa files.
4. Không chạy SQL DDL vì script có CREATE/ALTER/COMMIT và cần disposable DB migration harness chưa hiện hữu. Chưa PostgreSQL upgrade/downgrade hoặc request/response contract test against FastAPI thực.
5. Root audit xác minh30 selected tests:29pass/1fail (`test_uploaded_notebook_contains_compilable_current_sources`, notebook và builder khác); smartdoc3pass; AST76pass; imports7pass; CPU không CUDA. Không chạy hai training test modules, không training, không đo coverage. Xem audit tổng cho lệnh/kết quả gốc. Những số này không chứng minh mọi TC của TEST_PLAN đã pass.

6. Root bổ sung tiny synthetic CPU smoke: NAFNet selected hash kiểm và `weights_only=True`, strict state_dict all keys matched, 6.816.611 params, input32×64/output same shape uint8 finite, 0,281s; VietOCR deployed adapter hash kiểm/restricted strict load, 37.650.217 params, ảnh trắng128×32 trả một string, 9,076s. Đây là compatibility smoke, không OCR accuracy/real-page/P3/E2E/GPU parity. ASGI checks6pass: root/options/classic enhance hợp lệ200; invalid image400/unknown method400/unknown sample404. Không nâng các FR/NFR lên COMPLETE.

Các lệnh kiểm chứng tương lai sau scope/dependency approval: official validator trên interpreter pinned; OpenAPI3.1 validator và generated-client diff; disposable PostgreSQL migration upgrade/downgrade + cross-owner FKs; invalid IR/property tests; exporter OOXML native spans + PDF Unicode extraction; P1/P2/P3 benchmark locked. Mỗi phép kiểm phải có dependency/fixture/artifact thật; không dùng API examples như runtime evidence.

## 6. Ưu tiên đóng gap

P0 trước implementation: xử lý quyết định C01/C02/C04, hoàn thành asset/model/data-rights manifests, ghi protocol/holdout; khóa nguồn canonical, environment CPU/Colab compatibility và dependencies thiếu. P1 vertical slice: IR/scorer semantic tests + strict adapters được bảo toàn + canonical geometry/detector + page→IR→native DOCX; fixture rõ nhãn và real smoke tách biệt. P2 product: bounded ingest, owner/document persistence, durable job/outbox/cancel, revision edits/export API. P3 UI và layout/table fidelity + independent scientific evaluation + security/performance/restore gates. Không bắt đầu UI migration hay train thêm trước khi xác định bottleneck bằng validation.

Không có FR/NFR nào được gán COMPLETE chỉ từ source inspection; AC đặc tả còn cần integration/scientific/security evidence. Đây là kết luận về gate nghiệm thu, không phủ nhận các module nghiên cứu và DOCX/demo có thật cần giữ nguyên.
