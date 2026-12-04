# Đối chiếu kiến trúc và phương án chuyển tiếp

Ngày audit: 26/11/2026, Asia/Saigon. Phạm vi: phân tích và đề xuất; không thay đổi source, framework, API, database hoặc IR. Mọi ADR dưới đây có trạng thái **Proposed**, chủ đề tài là người quyết định; chưa có phê duyệt triển khai.

## Cơ sở quyết định

Nguồn yêu cầu là [PRODUCT_SPECIFICATION](../requirements/PRODUCT_SPECIFICATION.md), [SDD](../requirements/docs/SDD.md), [SRS](../requirements/docs/SRS.md) và contracts đi kèm. Nguồn hiện trạng là mã nguồn và các kiểm tra được ghi trong [PROJECT_AUDIT](PROJECT_AUDIT.md). Một dòng “chọn MVP” trong SDD chưa chứng minh công nghệ đó đã chạy trong repository; [AGENTS đặc tả](../requirements/AGENTS.md) ghi mọi design parameter còn Proposed.

Các tài sản bắt buộc bảo toàn: checkpoint/config/vocab VietOCR, NAFNet M4 gốc và bản DocLayNet, dữ liệu/nhãn, notebook và kết quả nghiên cứu. Không đổi tên đề tài. Không sử dụng OCR thương mại để thay recognition. Text detection, recognition, layout, table structure và reconstruction là năm trách nhiệm riêng.

| Kịch bản ưu tiên | Yêu cầu đo được | Hiện trạng | Bằng chứng nghiệm thu dự kiến |
|---|---|---|---|
| Bảo toàn nghiên cứu | Checkpoint gốc không bị ghi đè; inference dùng SHA/config/vocab đúng | Hai checkpoint local đã qua strict CPU smoke nhỏ | Manifest có hash, lineage và strict load; kiểm thử mismatch |
| Đúng OCR tiếng Việt | NFR01: micro CER <0,10 toàn trang, trước review, test độc lập | Crop test tốt nhất được lưu vẫn CER 0,120805; E2E chưa có | Khóa GT và tính cả missed regions/pages, CI theo nguồn |
| Sửa mà không mất raw | FR14–16: correction tạo revision; export pin revision | JOBS RAM, không có revision domain | Hai tab cùng base phải conflict; hash raw không đổi |
| Xử lý dài có thể phục hồi | FR07/NFR05: crash/retry không trùng IR/artifact | Inference trong request; mất JOBS khi restart | Kill worker ở các điểm commit/ACK; retry idempotent |
| Tài nguyên hữu hạn | CPU local + Colab Free; không giả định GPU luôn có | Local CPU; các notebook có GPU assumptions | Profiling theo phần cứng thực, batch/tile có cấu hình |
| Nhập liệu an toàn | FR03/NFR04: byte/page/pixel limits trước xử lý nặng | Giới hạn byte sau khi đọc body, chưa giới hạn decoded pixels | Negative upload/PDF bomb tests, bounded workers |

## AS-IS: kiến trúc thực tế

`src/demo_app.py` là một ứng dụng FastAPI phục vụ `src/demo_page.html` (HTML/CSS/JavaScript thuần). HTTP upload dùng raw image bytes; xử lý đồng bộ trong handler; `JOBS` giữ tối đa tám phiên trong RAM. `src/paths.py` quản lý đường dẫn local. Không thấy application database, durable queue, revision persistence hoặc service auth. Chi tiết module và điểm lỗi: PROJECT_AUDIT.

Luồng chính: ảnh → OpenCV/UVDoc tùy chọn → OpenCV hoặc NAFNet → heuristic line detector → VietOCR → line dict → heuristic/optional Paddle layout → native DOCX. DOCX có mã nguồn thực, nhưng runtime hiện thiếu `python-docx`; không được xem là export đã kiểm chứng. `report_docx.py` phục vụ báo cáo nghiên cứu, không đồng nghĩa renderer tài liệu người dùng.

Các phép thử đã chạy: ASGI routes cho trang demo/options/classic enhance/error paths; NAFNet/VietOCR strict CPU smoke trên ảnh tổng hợp nhỏ. Chưa chạy OCR HTTP trọn luồng, page reconstruction, UVDoc/Paddle hoặc kiểm thử Word/PDF.

### Context AS-IS — C4 level 1

Độc giả: người bảo trì cần biết hệ thống hiện trao đổi với ai. Không biểu diễn container trong view này.

```mermaid
flowchart LR
  U[Người dùng demo] -->|Tải ảnh và xem kết quả| S[Hệ thống demo số hóa hiện tại]
  R[Người nghiên cứu] -->|Chạy notebook và đọc báo cáo| S
  S -->|Đọc artifact local đã chuẩn bị| A[Kho dữ liệu và mô hình local]
  R -->|Chạy phiên notebook và lưu artifact| C[Google Colab và Drive]
```

Drive là môi trường nghiên cứu; không có bằng chứng ứng dụng đang mount Drive hoặc tự tải dataset khi xử lý upload.

### Container AS-IS — C4 level 2

```mermaid
flowchart LR
  B[Browser: HTML và JavaScript] -->|HTTP raw bytes và JSON| API
  subgraph L[Máy local]
    API[FastAPI: demo_app.py] -->|Gọi Python trong process| AI[PyTorch và OpenCV inference]
    API -->|Giữ kết quả tạm| RAM[(JOBS RAM: tối đa 8 phiên)]
    AI -->|Đọc weights| FS[(Filesystem: models và data)]
    API -.->|Tùy chọn; runtime đang thiếu| PP[Paddle subprocess]
  end
```

AI ở đây là nhóm thư viện cùng process, **không phải** inference service đã triển khai. Nét đứt thể hiện đường tùy chọn bị chặn do thiếu môi trường/artifact.

### Component AS-IS — C4 level 3 trong backend demo

```mermaid
flowchart LR
  H[HTTP handlers] --> G[dewarp.py: geometry]
  G --> E[enhance.py và restore_model.py]
  E --> D[ocr_pipeline.py: detect_lines]
  D --> V[deployed_vietocr.py: recognition]
  V --> J[JOBS: ảnh và line dictionaries]
  J --> L[layout_doc.py: blocks và thứ tự]
  L --> X[layout_doc.build_docx]
  L -.-> P[layout_worker.py: optional Paddle]
```

Các line/block dataclass hiện tại chưa đáp ứng Document IR v1, canonical transform provenance, correction history hoặc schema/semantic validation. `code/` là một implementation song song với demo cũ và table experiments; chưa có bằng chứng đây là entrypoint chính. Không xóa hoặc hợp nhất trong audit.

## Technology Stack Alignment Analysis

| Thành phần | Thực tế | Thiết kế | Disposition và tradeoff |
|---|---|---|---|
| Frontend | Vanilla HTML/CSS/JS | React/TypeScript/Vite | **KEEP** demo; **NEW** workspace sau ADR. Giữ demo giảm regression; React tăng chi phí build/state nhưng phục vụ revision/table editor. Không có Flutter/Dart app để di chuyển |
| Backend | Python/FastAPI | FastAPI/Pydantic + domain modules | **EXTEND**; giữ CV integration. Không có căn cứ chuyển Spring/Java |
| AI | PyTorch NAFNet/VietOCR | Giữ hai model + adapters | **KEEP/EXTEND** strict loading, manifest, errors; không huấn luyện lại mặc định |
| Geometry | OpenCV + UVDoc source | Canonical page + transform provenance | **EXTEND**; OpenCV tái sử dụng, UVDoc bị thiếu weights local |
| Text detection | Threshold/projection/deskew | DB detector | **KEEP** baseline; **NEW** DB candidate sau validation/license gate; thêm dependency có chi phí |
| Layout | Heuristic + optional PaddleX | PP-DocLayout đề xuất | **EXTEND**; benchmark trước khi chọn. Không tự thêm YOLO chỉ vì có skill |
| Table | Ruled-grid và SLANet token path chưa giữ spans | Grid + TATR fallback đề xuất | **EXTEND/NEW** topology/merged-cell logic và GT; TATR chưa được phê duyệt |
| Metadata | RAM JOBS | PostgreSQL/SQLAlchemy/Alembic | **NEW** nếu chấp thuận target; SQLite chỉ là phương án single-user cần đánh giá lại constraints, không tự thay SQL |
| Async | Không có queue | Celery/Redis + outbox | **NEW**; durability cần state DB, queue không phải source of truth. Tăng vận hành nhưng tách inference khỏi web |
| Storage | Local paths | Local atomic object abstraction | **EXTEND**; S3-compatible chỉ khi cần và được duyệt; Drive không làm upload store sản phẩm |
| Export | python-docx code, package thiếu | Native DOCX + sandbox PDF | **EXTEND** existing renderer; **NEW** PDF/converter diagnostics |
| MLOps | JSON/CSV/logs/notebooks | Manifest/registry, MLflow/DVC optional | **EXTEND** các artifact nhỏ trước; không cần server tracking trả phí |
| Deployment | Local script, no Compose/CI | Compose CPU/GPU + CI | **NEW**, sau dependency compatibility; không đóng đinh version chưa smoke |

React không được đánh giá như một migration Flutter: tìm kiếm manifest/source không phát hiện Flutter, Dart hoặc JVM app. Demo có giá trị để tiếp tục so sánh model, nhưng thiếu camera, workspace, editor/revision. Chỉ tái sử dụng behavior, CSS/JS thích hợp và API adapter đã kiểm chứng; không gán tỷ lệ tái sử dụng tùy ý.

## TO-BE: đề xuất bám thiết kế

Kiến trúc ứng viên phù hợp nhất là modular backend với API và worker process tách biệt; domain logic vẫn một codebase. Chưa có nhu cầu được đo để chia microservices. React là ứng viên cho workspace mới; quyết định giữ demo và xây workspace song song cần chủ đề tài xác nhận. Contracts được giữ nguyên trong audit; các mâu thuẫn chuyển vào Conflict Register.

### Container mục tiêu — C4 level 2, toàn bộ Proposed

```mermaid
flowchart LR
  B[Browser: workspace đề xuất] -->|Same-origin REST và SSE| A[FastAPI]
  A -->|Owner, documents, revisions, jobs| DB[(PostgreSQL)]
  A -->|Nguồn và download có quyền| O[(Local artifact volume)]
  DB -->|Outbox sau commit| Q[Dispatcher và broker]
  Q -->|job_id, không đưa ảnh vào message| W[AI worker: CPU hoặc GPU]
  Q --> X[CPU export worker]
  W -->|Artifact hash và stage state| O
  W --> DB
  X --> DB
  X --> O
  X -.->|Timeout và sandbox| PDF[LibreOffice PDF converter]
```

### AI pipeline mục tiêu — flow view, không phải C4

```mermaid
flowchart TD
  I[Source immutable] --> P[Decode bounded và prepare]
  P --> G[Canonical geometry và transforms]
  G --> Q[Quality features]
  Q --> C[Raw, OpenCV, NAFNet candidates]
  C --> S[Chọn theo policy đã calibrate trên validation]
  S --> D[Text detector: polygons]
  S --> L[Layout detector: regions]
  D --> R[VietOCR: raw và NFC text]
  L --> T[Table topology: rows, columns, spans]
  R --> F[Fusion, reading order, giữ orphan lines]
  T --> F
  F --> V[JSON Schema và semantic validation]
  V --> IR[Document IR revision immutable]
  IR --> E[Editable DOCX và PDF rõ loại]
```

Probe confidence hiện chưa được calibrated; không được dùng confidence hoặc PSNR thay cho true CER. Table adapter chỉ nhận dạng topology; nội dung cell vẫn do VietOCR. Nếu không đủ tài nguyên cho layout/table learned model, ghi rõ degraded/partial mode theo contract thay vì giả kết quả.

### Deployment và trust boundaries — Proposed

```mermaid
flowchart LR
  User[Browser local hoặc HTTPS client] --> Proxy[Same-origin ingress]
  subgraph Host[Máy triển khai sản phẩm]
    Proxy --> API[API CPU process]
    API --> Meta[(DB metadata)]
    API --> Art[(Private artifact volume)]
    API --> Broker[Broker và dispatcher]
    Broker --> AI[AI worker profile CPU hoặc GPU]
    Broker --> Export[CPU export sandbox]
    AI --> Art
    Export --> Art
  end
  subgraph Research[Research boundary riêng]
    Colab[Colab Free runtime tạm thời] --> Drive[(Drive: research artifacts)]
  end
  Drive -.->|Promotion thủ công có hash và quyền sử dụng| Art
```

Không mở public worker/broker/object volume. Training Colab không là worker sản phẩm luôn bật; không coi shared Drive ID là filesystem mount path. Deployment GPU optional, CPU demo là fallback có latency đo riêng.

### Data Flow Diagram — Proposed

```mermaid
flowchart LR
  Upload[Owner upload] --> Check[Magic, bytes, pages, pixels, quyền]
  Check --> Raw[(Source immutable)]
  Raw --> Snapshot[Job input snapshot và model/profile hashes]
  Snapshot --> Stage[Stage attempts]
  Stage --> Derived[(Derived artifacts + transforms)]
  Derived --> Candidate[Candidate IR]
  Candidate --> Review[Owner correction operations và If-Match]
  Review --> Revisions[(Immutable revisions + audit)]
  Revisions --> Export[Export pin revision]
  Export --> Download[Authorized immutable download]
  Raw --> Purge[Lifecycle purge theo quyền và retention]
```

Mỗi mũi tên vượt trust boundary phải validate owner và artifact scope. Không ghi raw OCR/image vào structured logs. Delete/purge là lifecycle có kiểm chứng, không chỉ xóa metadata.

### ERD tóm lược — Proposed, không thay schema

```mermaid
erDiagram
  USERS ||--o{ DOCUMENTS : owns
  USERS ||--o{ SESSIONS : authenticates
  DOCUMENTS ||--o{ SOURCE_FILES : contains
  SOURCE_FILES ||--o{ DOCUMENT_PAGES : yields
  DOCUMENTS ||--o{ ARTIFACTS : scopes
  DOCUMENTS ||--o{ PROCESSING_JOBS : schedules
  PROCESSING_JOBS ||--o{ PROCESSING_STAGES : attempts
  PROCESSING_JOBS ||--o{ JOB_EVENTS : emits
  PROCESSING_JOBS ||--o{ OUTBOX : dispatches
  DOCUMENTS ||--o{ DOCUMENT_REVISIONS : versions
  DOCUMENT_REVISIONS ||--o{ USER_CORRECTIONS : records
  DOCUMENT_REVISIONS ||--o{ EXPORT_FILES : renders
  AI_MODELS ||--o{ MODEL_VERSIONS : versions
  DATASET_VERSIONS ||--o{ EVALUATION_RUNS : evaluates
  EVALUATION_RUNS ||--o{ EVALUATION_METRICS : records
```

Đây là bản rút gọn để định hướng reader; foreign keys chính xác, compound owner scope, active-job uniqueness và deferred constraints nằm tại [schema.sql](../requirements/contracts/schema.sql). Chưa thực thi migration/PostgreSQL; ERD không là bằng chứng DB tồn tại. Processing profile và model refs được pin trong job spec; không suy ra relationship FK mới từ sơ đồ.

## Transition Architecture và trách nhiệm

1. **Giữ baseline:** demo + checkpoint/version cũ tiếp tục dùng để đối chiếu; đóng gói inventory/hash, dependency evidence và known failures. Không đổi loader/source trong audit.
2. **Slice CLI trước:** reuse geometry/enhance/detect/recognize; adapter trả typed results; tạo IR đúng schema + semantic rules. Bổ sung minimal native DOCX verification. Chạy một trang thật có quyền làm smoke trước khi kéo UI vào critical path.
3. **Persist rồi async:** API domain + local artifact store + metadata migrations; job/outbox/worker; old demo giữ route cũ riêng trong giai đoạn coexistence, không âm thầm đổi response envelope.
4. **Workspace:** capture/upload, bbox + raw/corrected fields, revision/ETag, table spans và export pin. Chỉ cutover khi behavior và negative tests đủ.
5. **Research/release:** khóa benchmark, đo full-page, tải thực, privacy/purge/restore; test đã mở không được dùng để tune lại.

Owner đề xuất theo vai trò, chưa gán người: ML owner chịu model manifests và parity; CV owner chịu transforms/detection/layout; backend owner chịu documents/jobs/revisions/storage; frontend owner chịu capture/editor; QA chịu negative/E2E; chủ đề tài duyệt architecture, scope và quyền dữ liệu. Một người có thể đảm nhiệm nhiều vai trò.

## Proposed Architecture Decision Records

Các ID `AUDIT-ADR-*` là mã đề xuất trong báo cáo, tránh chiếm/đổi ADR-001 đã ghi trong SDD. Không tạo decision log mới hoặc ghi Accepted.

| ID / title | Context và problem | Alternatives | Proposed decision / rationale | Consequences, risks, validation |
|---|---|---|---|---|
| AUDIT-ADR-01: Kế thừa AI adapters | M4d và inherited Stage3 chạy được tiny CPU smoke; loader NAFNet cũ dùng unrestricted pickle | Giữ nguyên mọi loader; replace models; strict adapter | Giữ checkpoint/arch/vocab, thêm manifest và restricted strict load trong phase được duyệt | Giữ nghiên cứu, cần version/env locks; fixture + real-page smoke + mismatch tests; owner ML; status Proposed |
| AUDIT-ADR-02: Tách worker khỏi API | Async handlers đang chạy CV/AI đồng bộ; JOBS không bền | Tất cả cùng process; modular worker; microservices | Modular backend, worker process + DB/outbox theo SDD | Tăng ops/dependencies; cần crash/redelivery/lease/cancel tests, 20 queued jobs NFR13; owner backend; Proposed |
| AUDIT-ADR-03: Giữ demo, tạo workspace theo contract | UI hiện vanilla, thiếu revision/camera/editor; React chỉ thiết kế | Mở rộng vanilla; React workspace song song; Flutter mới | React workspace ứng viên, bảo toàn demo làm research baseline | Tốn UI build/testing; chuyển framework chưa được duyệt; spike capture/IME/bbox/table và two-tab conflict trước quyết định; owner frontend/chủ đề tài; Proposed |
| AUDIT-ADR-04: Phân biệt baseline và learned detection/layout/table | Heuristic có code nhưng không đủ poly/multicolumn/spans | Chỉ heuristic; DB + PP-layout + grid/TATR; YOLO | Giữ heuristic baseline; thử DB/layout và grid trên val; chỉ TATR khi error analysis cần | Package/license/RAM thêm; model task không chồng recognition; F1/AP/order/GriTS + runtime và quyền weights; owner CV; Proposed |
| AUDIT-ADR-05: IR làm nguồn revision/export | Line/block dictionaries chưa có canonical provenance | Export trực tiếp; versioned IR; rewrite toàn bộ | Reuse renderer, thêm mapping/validation vào schema đã đặc tả sau resolve conflicts | Semantic validator đang có lỗ hổng contract; cần bounds/cycles/spans/failed-page fixtures, raw hash/ETag/export immutability; owner backend/CV; Proposed |
| AUDIT-ADR-06: Research-only model promotion có điều kiện | LPIPS target M4d không đạt, Stage4 không cải thiện, quyền dataset chưa rõ | Cứ dùng mới nhất; chọn trên test; validation + rights gate | Chọn trên val, ghi failed targets, đóng băng independent confirmation test; Colab Free ưu tiên | Không bảo đảm CER goal; không tự promote candidate/retune test; điều kiện phát hành phụ thuộc license + benchmark; owner research/chủ đề tài; Proposed |

Các bất đồng cụ thể: [Conflict Register](SPECIFICATION_GAP_ANALYSIS.md). Không lựa chọn âm thầm giữa PRD Should và SRS Must, string/UUID IDs, API/SQL export-null semantics hoặc profile placeholders.

## Runtime/failure contract cần chứng minh

DB là authority job/revision, Redis chỉ broker. Commit job + outbox atomic; acknowledgement chỉ sau persist theo protocol. Redelivery dùng stage key và trạng thái lease, không tạo duplicate revision. Nếu blob đã ghi mà DB chưa commit, orphan cleanup có TTL và owner scope. Cancel hợp tác giữa stage, không xuất final revision mới; partial giữ đủ failed page/warnings. Retry tạo attempt/job mới đúng contract, không sửa revision người dùng đã review. Export timeout giữ DOCX và ghi PDF failure rõ loại. Profile/version pin không thay khi admin active model khác.

Đây là specification/validation plan, chưa phải behavior đã chạy. Cutover cần TC-J01/J02/IR01/E01/X01/S02; thiếu kết quả là gate chưa đạt, không phải pass.

## Kiểm chứng sơ đồ và giới hạn

Đã đối chiếu nhãn AS-IS với source và TO-BE với SDD/contracts, giữ riêng C4 context/container/component và flow/ER views; bản diễn giải bằng văn bản/bảng ở cạnh từng view là fallback tiếp cận. Dùng Mermaid flowchart/erDiagram tiêu chuẩn. **Chưa render bằng Mermaid CLI/browser và chưa có visual review ở viewport cụ thể**; không tuyên bố syntax renderer hay khả năng tiếp cận đã được xác minh. DOT/PNG và sequence.mmd sẵn có trong `docs/requirements/diagrams/` được giữ nguyên; các view mới giúp phân biệt AS-IS/Proposed, không thay thế chúng.
