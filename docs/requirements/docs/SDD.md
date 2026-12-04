# CHƯƠNG 5. THIẾT KẾ UI/UX VÀ TRẢI NGHIỆM NGƯỜI DÙNG
## 5.1. Design system
Thiết kế giao diện ưu tiên đọc tài liệu, giảm phân tán. Nền #F8FAFC, surface #FFFFFF, chữ #172033, primary #1D4ED8, focus #2563EB, warning #9A3412, error #B91C1C, success #166534. Không dùng màu làm tín hiệu duy nhất; có icon và nhãn text. Font Inter hoặc system font hỗ trợ tiếng Việt, cỡ body 14–16px; heading 24/20/16px; line-height 1,5; grid 8px, radius 8px, border #CBD5E1. Contrast kiểm tra WCAG AA; focus ring 2px, hit target ≥44px mobile, keyboard accessible. Bounding box mặc định xanh dương; title tím, table teal, figure amber; low confidence nét đứt + nhãn “Cần kiểm tra”; selection rõ và không che chữ. Image canvas có zoom 25–400%, pan, fit page, fit width, overlay toggle, page navigator. Không dùng hình minh họa giả làm kết quả model.
## 5.2. Sitemap, user flow
![Sitemap và luồng người dùng](../diagrams/ui.png)

*Sơ đồ: Sitemap và luồng người dùng.*
Trang /documents là điểm vào; /documents/new cho capture/upload; /documents/:id/prepare để reorder, crop/rotate; /documents/:id/jobs/:jobId cho progress; /documents/:id/workspace?revision=...&page=... là nơi review; /documents/:id/export cho xuất; /settings cho profile; /research (scope R) và /admin/models (scope A). Topbar hiển thị tên tài liệu, trạng thái, breadcrumb, hành động Save/Export. Sidebar gồm danh sách trang và icon status. Không tự gửi yêu cầu xử lý ngay khi camera chụp; người dùng xem preview, xác nhận, rồi submit job.
## 5.3. Đặc tả màn hình
| Màn hình / route | Bố cục và component | Tương tác, API và states | Responsive / accessibility |
| --- | --- | --- | --- |
| Dashboard /documents | List cards/table, search title, status filter, create button, quota | GET /documents, create, open; loading skeleton, empty CTA, retry | Desktop table; mobile cards; show status text and last update |
| New Upload /documents/new | Drop zone, file list, scan hint, capture switch, size limit, preview | Create doc then multipart; per-file progress, remove pending, validation errors | Keyboard file input, mobile picker; no automatic upload until confirm |
| Capture /documents/new?capture=1 | Live view, capture/retake, camera selector, crop hint, permission banner | getUserMedia, stop tracks, confirm and upload; fallback file if denied | Mobile portrait, flash only browser capability; accessible labels |
| Prepare /documents/:id/prepare | Page rail, thumbnails, rotate/corners, drag reorder, quality warnings, profile selector | PATCH pages/order and prep, GET quality, create job; preserve unsaved draft | Canvas pointer/keyboard corner move; warn before leaving unsaved |
| Quality panel | Features summary, flags, recommended retake, original preview | QualityReport per page; cannot show estimated CER as actual; retry assessment after crop | Color plus text; uncertain state, manual override |
| Processing /documents/:id/jobs/:jobId | Stage timeline, per-page statuses, progress, cancel button | SSE event id, fallback polling, cancel/retry, open partial result; no fake spinner completion | Live region with limited announcements; retry individual failures |
| Before/After workspace tab | Synced zoom, compare slider, original/canonical/selected toggle, metadata | GET artifacts refs; align canonical; expired candidate message, fallback raw reason | Split desktop; swipe/toggle mobile; keyboard slider |
| Layout overlay workspace | Canvas, legend, bounding box toggles, class and order labels | IR bbox transform; selection sync; manual class/reorder ops; warning orphan | SVG hit areas, non-color labels, reset zoom |
| OCR editor workspace | Text blocks, line refs, raw/corrected, low-confidence filter, next/prev | PATCH revision with If-Match, autosave/manual save, conflict and draft reload | Plain text editor with Vietnamese IME, keyboard navigation |
| Table editor workspace | Grid, source crop, merge/split, cell text, row/col ops, warning | replace_table validated spans; preserve text; invalid grid error cell focus | Horizontal scroll; mobile modal; do not merge noncontiguous selection |
| Reconstruction preview | Rendered PDF pages, editable/high_fidelity toggle, warnings, compare source | Export preview CPU job pinned revision; stale badge after edit, refresh | Fit width, zoom, page count mismatch explicit |
| Export /documents/:id/export | Format, mode, searchable/image PDF, partial/unreviewed confirmation, button | POST exports → job status → download; errors allow retry, preserve DOCX | Do not preselect image PDF as searchable; accessible dialog |
| History /documents/:id/history | Revisions, jobs, exports, model versions, correction counts, archive/delete | GET revisions/jobs/exports; select immutable version; confirmation delete | Filter by type/date; no content in summary log |
| Settings /settings | Profile list, local storage quota, retention, privacy, admin model status | GET profiles; admin PATCH/activate only; config invalid show field errors | Show actual mode and offline; no secrets displayed |
| Research /research | Dataset/model versions, baseline matrix, run config, metrics/CI, charts, errors | POST evaluation scoped; results empty until completed; export JSON/CSV; no test tune | Wide tables; stratified filters; charts use measured data only |

## 5.4. Wireframe Document Workspace (desktop)
![Wireframe Workspace desktop (sơ đồ bố cục)](../diagrams/workspace.png)

*Sơ đồ: Wireframe Workspace desktop (sơ đồ bố cục).*
Bố cục ba vùng: rail trang 180–220px; vùng ảnh 45–55% không gian còn lại; inspector/editor 40–50%. Splitter kéo được, min panel 320px. Toolbar trên canvas gồm Original/Rectified/Selected, Compare slider, zoom, overlays và page status. Chọn bbox -> scroll editor tới element_id, highlight tương ứng; chọn paragraph -> focus polygon, không reset zoom; chọn text con highlight dòng được liên kết. Bbox từ IR canonical chuyển sang view bằng transform affine (scale + translate), không lưu tọa độ screen. Nếu original, áp H⁻¹ trước view; nếu warp phi tuyến chưa hỗ trợ, vô hiệu original overlay với giải thích.
Inspector có tabs Text, Layout, Table, Provenance. Text editor lưu plain text và style có whitelist; debounce local draft, submit patch explicit Save hoặc autosave 800ms nếu không có xung đột. Không gửi rich-text HTML tùy ý lên backend. Low-confidence list lọc và điều hướng Next/Previous; trạng thái reviewed do người dùng đánh dấu độc lập. Layout panel có reorder bằng drag và nút ↑/↓; cảnh báo chu trình/thiếu phần tử; Table panel grid với row/col labels, merge/split, thêm hàng/cột chỉ khi không phá topology, nội dung ô qua editor. Đối với bảng lỗi, hiển thị crop tham chiếu và dựng lại grid tay, đánh dấu chưa xác minh.
## 5.5. Component hierarchy và state
AppShell → DocumentNav → PageList, CanvasViewport (ImageLayer, PolygonOverlay, InteractionLayer), ReviewPanel (TextBlockEditor, LowConfidenceQueue, LayoutInspector, TableEditor, ProvenancePanel), JobProgressBanner, ExportDialog. Query cache server state (TanStack Query); local Zustand/React context giữ selection, zoom, draft patch, current page; không lưu ảnh nhạy cảm vào localStorage. API types generated từ OpenAPI, validation runtime Zod tương ứng; editor nhận IR, gửi PATCH ops; sau server response cập nhật revision/etag. Cancel in-flight request khi đổi page; stream SSE reconnect bằng event_id; fallback polling 2–5 s. URL giữ page/revision nhưng không chứa text OCR.
Responsive ≥1280px 3 panel; 768–1279px page rail thu gọn và inspector toggle; <768px capture/review một panel, tab Ảnh/Văn bản/Bảng, không ép canvas thu nhỏ. Trạng thái loading skeleton theo trang, empty CTA “Thêm ảnh”, success revision, partial banner với danh sách trang, error actionable gồm retry/crop/re-upload, offline banner không làm mất draft đang chỉnh, confirmation khi rời page chưa lưu. Preview Word render từ revision cụ thể (PDF preview) kèm cảnh báo reflow. Không yêu cầu frontend giả lập AI thành công.
## 5.6. Kịch bản kiểm thử UX và khả năng tiếp cận
U1: sinh viên upload 3 ảnh, đổi thứ tự, xác nhận trang mờ, xem Before/After, sửa một dấu, xuất DOCX; TC-UI01 ghi thao tác, lỗi, thời gian không tính inference. U2: nhân viên scan tài liệu có bảng gộp, sửa ô và đọc preview; TC-X01 kiểm tra native table. U3: job partial và retry page, revision không mất corrections. U4: người dùng keyboard Tab/Enter, zoom/overlay và reorder bằng phím; không trap focus; modal có Escape, aria-live báo progress với mức vừa phải. U5: hai tab chỉnh cùng base revision, tab thứ hai thấy conflict, cho reload hoặc sao chép draft để áp lại; không last-write-wins. U6: mobile camera permission denied hiển thị file input fallback. Không ghi telemetry nội dung ảnh/chữ; chỉ event loại, thời lượng và mã lỗi.

# CHƯƠNG 6. KIẾN TRÚC PHẦN MỀM TỔNG THỂ
## 6.1. Quyết định kiến trúc
| Phương án | Ưu | Nhược / điều kiện | Quyết định |
| Modular monolith | Dễ debug, transactional metadata, ít overhead | Worker không nên chạy trong API process | Chọn domain modules + worker riêng |
| Microservices đầy đủ | Scale từng service, team độc lập | Network, auth service, tracing, deployment phức tạp | Không chọn MVP; tách khi có đo bottleneck |
| SOA | Hợp đồng tái dùng, integration tốt | Quản trị dịch vụ, broker phức tạp | Áp dụng nguyên tắc contract, không ESB |
| AI inference service riêng | Tách dependencies, GPU isolation | RPC/serialize ảnh, vận hành thêm | Worker process/env riêng; optional internal RPC nếu xung đột |
| Event-driven | Queue, decouple long job | At-least-once, idempotency, eventual consistency | Chọn Celery + Redis broker, DB authoritative |
ADR-001: Python modular backend + React SPA, PostgreSQL metadata và local object storage abstraction, Celery/Redis xử lý nền. Một deployable API + worker AI (có CPU worker cho I/O/export), không phải microservices đầy đủ. Số module logic không đồng nghĩa số container. Worker có package inference tách dependency và model registry; nếu Paddle/PyTorch xung đột thì subprocess hoặc worker pool tách, giao tiếp artifact refs và JSON. Transactional outbox đảm bảo tạo job/dispatch nhất quán; Redis chỉ broker, không authoritative. UI và API cùng origin qua reverse proxy; không đưa object store public.
## 6.2. System context và containers
![C4 System Context](../diagrams/context.png)

*Sơ đồ: C4 System Context.*
![C4 Container Diagram](../diagrams/container.png)

*Sơ đồ: C4 Container Diagram.*
Context: User sử dụng browser/camera, Researcher sử dụng dashboard/CLI, Admin quản lý model. Nguồn model/dataset chỉ tải trong môi trường audit có phép, không gửi tài liệu sang dịch vụ bên ngoài. Containers: React static app, FastAPI, PostgreSQL, Redis broker, AI worker, export worker với LibreOffice sandbox, object storage local volume hoặc S3-compatible khi production. Worker không cần mở cổng public. Dịch vụ chỉ dùng file refs ngắn hạn hoặc internal mount có ACL; API kiểm tra quyền. MLflow/DVC tùy chọn nghiên cứu, không critical path inference.
## 6.3. Component responsibilities
![Module boundaries và phụ thuộc](../diagrams/component.png)

*Sơ đồ: Module boundaries và phụ thuộc.*
| Component | Trách nhiệm và boundary | Hợp đồng / lỗi |
| Web SPA | Capture, upload, state, review, preview; không chạy model thật | REST/SSE, ETag, generated types |
| API auth/documents | Scope, validation, metadata, revision, signed downloads | UUID, ProblemDetails, 401/403/404/422 |
| Orchestrator | Job snapshot, outbox, scheduler, stage DAG, retry/cancel | JobSpec, StageResult, idempotent persistence |
| Quality/geometry | EXIF orientation, metrics, crop/warp, map coordinate | PageImageRef, Transform, review flags |
| Enhancement adapters | Raw, OpenCV, NAFNet_M4; candidates/fallback | CandidateResult, model_ref, error OOM |
| Detection adapters | Line polygon, layout blocks; no recognition | Polygon[], LayoutRegion[] canonical |
| VietOCR adapter | Crop recognition, confidence, vocab, text normalization | RecognitionResult, model/version |
| Table adapter | Grid detection, spans, assignment of lines | TableGrid, topology validation |
| Fusion/IR | Reading order, text grouping, provenance, schema validator | DocumentIR v1, immutable revision |
| Export | Native Word generation, PDF conversion, diagnostics | ExportSpec, output ref, warnings |
| Research | Manifest, metric runner, reports, snapshots; no user corrections | EvaluationRun, immutable dataset split |
| Storage | Object get/put atomic, sha256, quotas, lifecycle | ArtifactRef, signed URL, checksum |
| Observability | Log structured metadata, metrics, traces and audit | correlation_id, duration, no OCR text |
## 6.4. Sequence, activity, data flow và deployment
![Sequence xử lý job và lưu revision](../diagrams/sequence.png)

*Sơ đồ: Sequence xử lý job và lưu revision.*
Job creation giao dịch: lock document → validate snapshot → insert job & outbox row → commit → dispatcher gửi message job_id → worker lock/lease, check terminal → lưu stage attempt/artifact → finalize candidate revision transaction. Broker delivery at least once; unique(stage_key), lease heartbeat và CAS state; duplicate delivery không tạo revision mới. Khi worker chết sau blob put trước DB commit, orphan cleanup theo TTL; khi crash sau commit trước ACK, stage key đã có nên tái sử dụng. Export job tách queue, không phụ thuộc GPU; cancel không rollback source/revision đã commit.
![Activity diagram: xử lý trang](../diagrams/activity.png)

*Sơ đồ: Activity diagram: xử lý trang.*
![Data flow: source, intermediate và output](../diagrams/dfd.png)

*Sơ đồ: Data flow: source, intermediate và output.*
![Deployment local / staging](../diagrams/deployment.png)

*Sơ đồ: Deployment local / staging.*
## 6.5. Tech stack thống nhất và tương thích
| Layer | Chọn MVP | Phương án khác / lý do | License/kiểm soát |
| Frontend | React + TypeScript + Vite, Tailwind, TanStack Query; SVG/canvas overlay; editor custom text/table | Next.js SSR không cần vì app private; TipTap tùy chọn | MIT phần lớn; audit packages lock |
| Backend | Python 3.11 ứng viên, FastAPI/Pydantic, SQLAlchemy, Alembic | Django admin mạnh nhưng ít cần; Spring Boot tăng JVM/Python integration | FastAPI MIT; pin phiên bản sau smoke test |
| DB | PostgreSQL, JSONB cho IR snapshot | SQLite phù hợp CLI đơn người; PostgreSQL cho concurrency/constraints | PostgreSQL license; migration Alembic |
| Queue | Celery + Redis, outbox | RQ đơn giản nhưng cần retry/cancel/queue routing; Kafka quá nặng | Celery BSD; Redis phiên bản/giấy phép phải audit, có thể Valkey BSD |
| Object storage | Filesystem adapter atomic với volume; S3-compatible tùy chọn | MinIO hoặc tương đương cần license/operations audit | Không lưu blob lớn trong DB |
| AI | PyTorch + OpenCV + VietOCR + NAFNet; Paddle detection/layout; TATR khi cần | ONNX/quantization sau benchmark parity | Model code/weights/data audit riêng |
| Export | python-docx, LibreOffice headless, OOXML; PDF renderer/poppler/PDFium | PyMuPDF tùy chọn cần kiểm tra AGPL/commercial; không dùng để tránh bất ngờ license | python-docx MIT; LibreOffice MPL/LGPL thành phần; font quyền nhúng |
| Research/MLOps | JSON/CSV manifests, DVC (remote), MLflow local tùy chọn | WandB cloud không mặc định; K8s không cần | Pin image digests; không log dữ liệu nhạy cảm |
| CI/deployment | Docker Compose, GitHub Actions, pytest, Playwright, Ruff, mypy/pyright, ESLint | K8s chỉ khi scale | SBOM, scan dependency, secrets |
Không đóng đinh phiên bản library/CUDA khi checkpoint chưa được kiểm tra. G0 tạo requirements lock CPU/GPU riêng, kiểm tra import, load checkpoint, inference một trang, parity CPU/GPU. Nếu checkpoint cần Python cũ, giữ môi trường inference riêng, API contract không đổi. Chọn cấu hình sau kiểm tra license và compatibility. Phần cứng mục tiêu đề xuất: laptop CPU 4–8 core/16 GB RAM để demo nhỏ; GPU NVIDIA 8–12 GB VRAM nếu có để inference và fine-tune nhỏ; training dài có thể dùng GPU trường/lab đã được cấp quyền. Không bảo đảm batch size trước đo peak VRAM.
## 6.6. Kiến trúc lỗi, observability và ADR
Mỗi stage sinh event có job_id, page_id, stage, attempt, elapsed_ms, model_ref, status, error_code; không chứa source name nếu nhạy cảm và không text OCR. GPU memory metrics, queue depth, p95 stage latency, retry/cancel rates, artifact size, model load failure. Health /healthz liveness không load model; /readyz checks DB/broker/storage và readiness worker qua heartbeat riêng. Mỗi thay đổi kiến trúc cần ADR gồm context, decision, alternatives, consequences, benchmark, reviewer. ADR-002: IR canonical pixel + transform; ADR-003: raw không bị sửa, corrections revision; ADR-004: recognition bắt buộc VietOCR; ADR-005: metrics độc lập và frozen test; ADR-006: high-fidelity không raster-only; ADR-007: xử lý local và no external OCR by default. Các ADR đều Proposed, kiểm tra lại ở G0/G2.


# CHƯƠNG 9. THIẾT KẾ PIPELINE XỬ LÝ TÀI LIỆU
## 9.1. DAG và định tuyến thích ứng
![Adaptive Document Processing Pipeline](../diagrams/pipeline.png)

*Sơ đồ: Adaptive Document Processing Pipeline.*
Pipeline xử lý theo trang, giữ thứ tự trang từ snapshot. Các page có thể song song I/O/CPU, GPU inference giới hạn semaphore. Quality assessment trước/sau geometry; candidate raw ở đây là ảnh canonical chưa enhancement, không nhất thiết byte gốc. Lưu original riêng. Layout và text detection chạy song song nếu GPU budget cho phép, nếu không tuần tự; OCR crops phụ thuộc text detection; table topology phụ thuộc layout, nhưng OCR trong cells có thể chạy theo batches độc lập. Fusion chỉ chạy khi các dependencies tối thiểu hoàn tất. Nếu detector layout lỗi, vẫn tạo text blocks từ dòng và đánh dấu layout unknown; nếu OCR core lỗi thì page không đạt, không export giả nội dung. Job gom revision qua transaction; partial có page status và warning.
## 9.2. Hợp đồng stage
| Stage ID | Input → output | Cấu hình, error và fallback | Logging / performance |
| ST01 ingest | upload/source_ref → decoded pages | validate magic, EXIF, PDF limits, reject invalid, raster at 200–300 DPI tùy size; original bất biến | pixel/dimensions, MIME, sha256, no contents |
| ST02 quality | decoded image → quality features, severity, flags | resize proxy for features, Laplacian normalized; low-light percentiles, saturation, contrast, noise, border, skew; uncertain → manual | quality vector, config hash |
| ST03 geometry | page+corner hint → canonical image, transforms | orient 0/90/180/270, homography; confidence low → manual/identity warn; noninvertible fail | H, source dims, crop area |
| ST04 enhancement | canonical → candidate images and provenance | raw always; OpenCV or M4 by policy, output checks; OOM → tiled/CPU/raw | model/version, tile, timing, output hash |
| ST05 select | candidates → selected artifact | OCR probes on same ROI, calibrated confidence/coverage/stroke guardrails; tie → raw | score components, decision reason |
| ST06 detect | selected → line polygons | DB standalone; low score/empty → raw or user review; blank page explicit | count, thresholds, model, timings |
| ST07 layout | selected → regions | PP-DocLayout; if failure, text-only provisional, warning | per-class counts, score/version |
| ST08 recognize | line crops → raw OCR results | VietOCR; batch widths, timeout; failed crop flagged, not silently discarded | token/crop counts, score aggregates |
| ST09 table | regions+line crops → topology/cell OCR | grid/TATR; invalid grid → review, preserve text; not invent missing cells | table count, topology status |
| ST10 fuse/order | regions, line results, tables → PageIR | assignment, graph/topo sort, unknown orphan handling; validation | unmatched, cycles resolved, warnings |
| ST11 persist | pages → revision | schema + semantic validate, page status, immutable sha; no overwrite | revision id, stage status |
| ST12 review/export | revision + ops → new revision/export | concurrency check, native Word; PDF converter sandbox; failure preserve DOCX | audit, diagnostics, file hash |
Stage keys = hash(job_id, page_id, stage, profile_hash, input_artifact_hashes, model_versions). attempt tracks retry, output stage ID stable; stage result includes elapsed_ms, started/finished_at, warning codes and error code. Check cancellation before each stage and batch; deadlines (proposed 120 s per page CPU, 300 s hard ceiling per page, tune with benchmark); no infinite retry. Transient network/IO retry up to 2 with exponential backoff; OOM one reduced-batch attempt; deterministic invalid input/model mismatch no retry. Store raw/canonical/selected artifacts always for user job, all variants for evaluation or research mode, temporary variants expire 24h unless consent/config. Logs contain hashes/metrics, not image pixels or OCR content.
## 9.3. Quality assessment và policy
Features: gray p05/p50/p95, fraction dark/bright clipped, local contrast percentile, normalized Laplacian variance (rescale proxy long edge ~1024), noise estimate MAD high-pass in flat regions, shadow from low-frequency illumination, skew angle/confidence, border quad coverage and aspect plausibility, text smallness estimate. Do not infer ground truth CER from no-reference metric. Train a small quality classifier/regressor only if labeled validation data sufficient; MVP rules with thresholds fitted on validation (not hardcoded arbitrary camera-specific variance). Track severity based on per-degradation calibration. Severe crop loss, overexposure, or motion blur with unreadable text → show recapture recommendation, allow best effort marked review.
| Condition | Candidates | Gate / fallback |
| Quality high | raw; optional probe only | Skip if no quality flags, preserve raw; no M4 by default |
| Low light / low contrast | raw, CLAHE/gamma; M4 only if trained domain covers | protect clipped/diacritics; compare OCR probe |
| Noise | raw, bilateral/denoise, M4 | do not smooth thin strokes; lower score choose raw |
| Blur | raw, light unsharp, M4 if supported | edge halo/over-sharpness guardrail |
| Shadow / uneven light | raw, illumination normalization, M4 if supported | preserve dark text and figures; severe shadows warning |
| Skew / perspective | geometry first; raw canonical + others as appropriate | if uncertain corners ask user; no full warp hallucination |
| Multi-column / table | same canonical candidate; layout/grid separate branches | keep polygons and cell boundaries; use raw for figures if enhancement modifies them |
| Multi-page | per-page policy and model pin per job | page failure partial, preserve order, review before export |
Adaptive score proposal on validation: S(c)=w1·C(c)+w2·R(c)−w3·D(c)−w4·A(c)−w5·T(c). C is median calibrated line confidence on matched probes (0–1); R is relative detected text area/line coverage compared with union ROI, clipped, not GT; D is normalized text disagreement between raw and candidate on common regions; A is artifact penalty based on edge/stroke change and clipping; T is normalized latency. Disagreement may signal real improvement, so do not reject only because text differs; gate catastrophic coverage drop, excessive clipping/edge change. Example initial weights 0,50/0,25/0,10/0,10/0,05, Δmin=0,03 (proposed, tune on validation, not claims). Probe ROI chosen from raw/union candidate detections, same polygon canonical for both, include random regions to avoid selecting only easy words. If confidence unavailable/unreliable, use geometry/quality checks and conservatively choose raw or explicitly user-selected candidate. If all scores similar, prefer cheaper/raw. On validation measure oracle best vs policy regret (CER selected − CER oracle) and selection rate. Test without GT-based candidate picking.
## 9.4. Pseudocode orchestration
```
def process_page(spec, page, adapters):
    check_cancel(spec.job_id)
    source = decode_and_validate(page.source_ref)
    qc = quality(source)
    canonical, transform = rectify(source, qc, page.corner_hint)
    qc2 = quality(canonical)
    candidates = {"raw": canonical}
    for method in policy.candidates(qc2, spec.profile):
        try:
            cand = run_enhancer(method, canonical, spec)
            if validate_candidate(cand, canonical):
                candidates[method] = canonicalize(cand)
        except RecoverableStageError as e:
            record_warning(method, e.code)
    if spec.profile.mode == "auto":
        selected, decision = choose_with_probes(candidates, adapters, spec)
    else:
        selected, decision = force_or_fallback(candidates, spec.profile.mode)
    persist_selection(selected, decision, transform)
    check_cancel(spec.job_id)
    lines, regions = run_detection_and_layout(selected, adapters)
    crops = crop_rectified_lines(selected, lines)
    ocr = adapters.vietocr.predict(crops)
    tables = recognize_tables(selected, regions, lines, ocr, adapters)
    ir = fuse_and_order(lines, regions, ocr, tables, transform)
    validate_page_ir(ir)
    return persist_page_result(ir, spec)
```
```
def choose_with_probes(candidates, adapters, spec):
    if len(candidates) == 1: return candidates["raw"], "RAW_ONLY"
    rois = shared_probe_regions(candidates, max_rois=12)
    raw = score(candidates["raw"], rois)
    best = raw
    for cand in candidates.values():
        s = score(cand, rois)
        if passes_guardrails(s, raw) and s.value > best.value:
            best = s
    if best.value - raw.value < spec.profile.min_gain:
        best = raw
    return best.image, best.provenance
```
Profile force raw/traditional/m4 vẫn được phép để nghiên cứu; nếu forced M4 không load được, product fallback raw với warning, evaluation strict ghi run failure thay vì silently dùng raw. Profile eval pin deterministic flags, no random UI correction, artifact intermediate retention. Không dùng threshold eval test để tune. Cấu hình ví dụ trong handoff; keys có validation, version, model refs và config hash.
## 9.5. Kiểm tra chất lượng giữa các stage
Input: reject decode fail, quá pixel/page, EXIF invalid, zip/PDF bomb; không ghi source thành công nếu validation thất bại. Geometry: verify H finite/invertible, area bounds, no invalid points; identity nếu không đủ tin cậy. Enhancement: finite RGB, compatible dimensions, range, no extreme contrast/clipping, text-aware guardrails; giữ original/canonical. Detection: polygons within page, positive area, no duplicate IDs, orphan region flags. OCR: NFC, max length, vocabulary coverage, score nullable, per-crop errors; nếu không có text nhưng ảnh có text detected, warning not empty success. Layout/table: validate assignment, order uniqueness, all cells cover grid; invalid table review. IR: JSON Schema + semantic checks, version, IDs, bbox and transforms, content/structure coverage. Export: open ZIP docx, check document.xml text/tables, ensure no external relationships, preview PDF convertible; lỗi conversion không làm mất Word. Những kiểm tra này khác với metric khoa học (GT unavailable in runtime).
## 9.6. Nghiên cứu latency và concurrency
Tách image decode/preprocess CPU (pool 2–4 threads/processes giới hạn RAM) khỏi GPU. GPU worker batch OCR crops theo width, prefetch nhỏ; không chạy hai restoration lớn cùng GPU mặc định. Table fallback nặng chỉ ở vùng bảng. Cache immutable outputs theo stage_key, không cache theo filename; không reuse output cross owner nếu privacy chưa bảo đảm. Bounded queue, user quota, fail fast 429/503 khi quá tải, heartbeat/lease timeout. Measure total elapsed gồm queue wait và inference, stage timings, memory, selected route, p50/p95. Tối ưu ONNX/tensorRT/quantization không nằm trong MVP nếu chưa parity; export native on CPU worker. Trường hợp GPU unavailable, CPU profile giảm resolution có ghi transform, không giảm quality test chỉ để đạt latency.

# CHƯƠNG 10. PHÂN TÍCH BỐ CỤC VÀ TÁI TẠO TÀI LIỆU
## 10.1. Document IR v1: mô hình và quy tắc
IR là contract giữa AI, UI, exporter và evaluation, không gắn framework model. Document có schema_version, document_id, revision_id, parent_revision_id, document metadata (title, locale, created_at), job provenance, page_order và pages. Page có page_id/index/status, original/selected refs, width_px/height_px, source dimensions, homography, page physical size mm nullable, orientation, margins estimate, columns, elements, reading_order, warnings. Tọa độ canonical pixel top-left, x sang phải, y xuống, bbox [x_min,y_min,x_max,y_max] half-open, floats, 0≤x_min<x_max≤W; polygon points canonical. Normalized optional được derived x/W,y/H, không lưu như nguồn chuẩn. EXIF normalize trước source geometry, record exif transform trong original metadata. H maps oriented source → canonical; inverse dùng overlay; dense warp ngoài MVP, không giả vờ inverse homography. Crop-local coords → canonical bằng homography/offset; mọi rescale/pad phải inverse trước trả polygons. Khi canonical page physical size không biết, mặc định A4 portrait/landscape theo ratio và warning “estimated”, không giả DPI ảnh camera.
![Document IR và vòng đời revision](../diagrams/ir.png)

*Sơ đồ: Document IR và vòng đời revision.*
Element kinds title, heading, paragraph, list, table, figure, caption, header, footer, page_number, formula, unknown. Element có element_id, class, bbox/polygon, source_region_id, reading_order qua page list, parent_id optional, confidence (layout), text raw và corrected, lines với bbox/score/raw, style estimated gồm font_family, size_pt, bold/italic, alignment, spacing; attributes role, caption_for, heading_level, list_type, col_id; table grid optional, image_ref optional; provenance stage/model refs, review status. TableGrid rows/cols, cells mỗi cell (row,col zero-based, rowspan/colspan ≥1, bbox,text,lines, header bool); merged cell anchors unique, mỗi slot đúng 1 cell, blanks explicit. Bbox của cell nằm trong table (tolerance documented). Figure image_ref từ crop canonical/original aligned, caption relation; header/footer riêng khỏi main reading order role, nhưng page-level evaluation canonical sequence gồm các thành phần đọc được theo policy Chương 13. User corrections immutable revision events, raw untouched; schema changes: additive optional minor version backward-compatible, breaking major migration explicit and tested; exporter reject unknown major. JSON Schema Draft 2020-12 trong handoff, semantic validator kiểm tra quan hệ liên trường, không chỉ schema.
## 10.2. JSON minh họa và validation
Ví dụ rút gọn cho một trang; IDs/paths chỉ fixture; xem contracts/document_ir.schema.json và document_ir.example.json để có schema và ví dụ hoàn chỉnh, được kiểm tra bằng validator. Không tự coi example là kết quả inference thật.
```
{
 "schema_version":"1.0.0","document_id":"demo-doc",
 "revision_id":"rev-demo-1","parent_revision_id":null,
 "page_order":["p1"],"pages":[{
  "page_id":"p1","page_index":0,"status":"ready",
  "width_px":1600,"height_px":2263,
  "coordinate_system":"canonical_px_top_left",
  "elements":[{"element_id":"e1","kind":"heading",
    "bbox":[120,90,1300,160],"text_raw":"THÔNG BÁO",
    "text_corrected":null,"confidence":0.94,
    "style":{"heading_level":1,"alignment":"center"},
    "review_status":"unreviewed"}],"reading_order":["e1"]
 }]
}
```
Semantic validation: page_order permutation of page IDs, indexes consistent; all IDs unique within document revision; every top-level readable element in reading_order exactly once, exclude table children (flatten within table row-major), header/footer included in canonical page sequence by explicit rule; relations refer existing same-page IDs, no parent cycles; line polygons in bounds; table spans not outside row/col and no overlap; image_ref must exist and belong document; corrected_text null means raw, empty string is intentional correction; confidence in [0,1] or null; page status failed allows empty elements + nonempty warning; transforms invertible and dimensions >0. Backend rejects invalid edits and records validation error with field path. Exporter never processes unvalidated IR.
## 10.3. Reading order và grouping
Algorithm: identify spanning title/header/footer and figure/table blocks, estimate column gutters from x projections and layout whitespace; partition page into horizontal bands at full-width elements; within band cluster blocks into columns by x overlap/gutter, left-to-right columns (Vietnamese), top-to-bottom within each; create directed edges for same-column y relation, full-width barrier precedence, caption adjacency (caption before/after based on position and role), table treated as single element. Header first, footer/page number last; repeated headers across pages retained per-page; if evaluation mode dedup header disabled. Weight edges confidence from geometry; if cycle, remove lowest-weight ambiguous edge, flag order uncertain, stable tie-break y,x,element_id; topological sort. When layout fails, use recursive XY-cut + text lines heuristic; no dropping orphan lines.
Group line into paragraph if same block/column, baseline gap ≤1.5× median line height candidate, left-edge alignment within tolerance or first-line indent, similar text size and no bullet/heading break; estimate line spacing by median baseline difference. Detect bullets/numbered prefixes only if source shows them; keep original prefixes if list mapping ambiguous. Join wrapped lines with space by default, preserve hyphen unless explicit soft-hyphen rules and review; do not autocorrect punctuation or names. For mixed scripts or formulas, retain raw and warning. Title/heading classification from model + relative font height/center/bold/spacing, heading hierarchy by size clusters and sequence, not semantic hallucination. Confidence low -> review.
```
for band in split_bands(page.elements, spanning_blocks):
    columns = infer_columns(band)
    for column in sorted(columns, key=lambda c: c.left):
        add_vertical_edges(column.elements)
    add_column_precedence(columns)
add_header_footer_edges(); add_caption_edges()
while graph.has_cycle():
    remove_weakest_edge_in_cycle(); flag_review()
reading_order = stable_topological_sort(graph)
```
## 10.4. Ước lượng style và physical mapping
Map pixel→point: if page width_mm measured, scale_x = width_mm/25,4×72 / W; height similarly; if no measurement, use target page size A4 and scaling based on fit inside margins. Bbox line height × scale approximates font size but includes ascenders/descenders and interline; calibrate coefficient by synthetic fonts, cap estimated range 8–36pt, keep confidence/estimated flag. Font family: if no font classifier/metadata, default Times New Roman or Noto Serif/Carlito per profile, not claim exact original. Bold/italic only when confident or user marks; alignment from x positions relative column and right edge, center from symmetry, justify only if evidence. Paragraph before/after spacing, indent and line spacing from relative distances, clamp extreme values. Margins from content bounds and physical size with minimum printable margin 10–15mm; review configurable. Use Word styles Normal, Title, Heading 1/2/3, List Paragraph, Caption, Table Text; no full page image to imitate structure.
## 10.5. Editable Mode và High-Fidelity Mode
Editable Mode: native paragraphs/runs with text and style, real heading styles, list numbering via OOXML where possible, actual tables, image crops and captions, page breaks for original page boundaries when feasible. Header/footer repeated blocks identified by position+text similarity; map to section header/footer if stable, otherwise retain as page body with warning to avoid changing content. For 2-column, use sections with w:cols; title across width via continuous section transitions, explicit column breaks when needed. If complex independent blocks cannot map to flow, preserve reading order in one column with warning. Images inline anchored near caption; fit to column/page width, maintain aspect ratio. Word may reflow/paginate due fonts; not promise pixel perfect.
High-Fidelity Mode: use sections, measured page geometry, column widths, paragraph spacing, table fixed width and cell merges, controlled page/column breaks; selectively use editable text boxes/anchored drawing shapes only if native text and compatibility tested (OOXML wps/tbxContent; not required MVP). Avoid using full-page images or invisible text as a substitute for editable text. For layouts that cannot be represented, warn and fall back to flow; record fidelity diagnostics per page. Option for image-only PDF is separate and clearly marked, not DOCX success. Text size min 8pt guideline; if overflow, reflow or new page rather than unreadable shrinking. User corrections take precedence over model guesses.
## 10.6. Table reconstruction and export algorithm
Build native table rows×cols using python-docx; compute column widths from normalized boundaries or distribute evenly; table layout fixed in high fidelity, autofit in editable mode if appropriate. For spans merge top-left anchor to bottom-right contiguous area using cell.merge, only write anchor text once; preserve blank cells; table headers repeat first header rows only if flagged, prevent splitting rows when feasible; no duplicate OCR text. Mixed line breaks in cells maintained; don't duplicate cell text as paragraph. Use grid validation before creating. If invalid topology, show warning with crop plus plain editable text if user allows partial; not counted as native table success.
```
def export_docx(ir, mode, output):
    validate_ir(ir); doc = init_document(mode, ir.metadata)
    for page in ordered_pages(ir):
        apply_page_setup(doc, page, mode)
        for eid in page.reading_order:
            e = page.by_id(eid)
            if e.kind == "table" and valid_grid(e.table):
                t = doc.add_table(rows=e.table.rows, cols=e.table.cols)
                set_widths(t, e.table, page, mode)
                for c in e.table.cells:
                    cell = merge_span(t, c)  # anchor only
                    write_cell(cell, effective_text(c), c.style)
            elif e.kind == "figure":
                insert_image_crop(doc, e.image_ref, fit_width(e, page))
            else:
                write_native_paragraph(doc, effective_text(e), e.style)
        end_page_or_section(doc, page, mode)
    save_atomic(doc, output)
    return validate_ooxml_and_render(output)
```
Effective text returns corrected if not null else raw. For table cell, same rule. Header/footer routed via section handler; pseudocode simplified, implement separate renderer for native list/heading/caption. Export spec contains revision_id, mode (editable/high_fidelity), format (docx/pdf/searchable or image PDF via pdf_kind), include_unreviewed/partial consent, page range default all, output title sanitized; immutable output with SHA, warning list and diagnostics (native text count, tables count, page overflow/reflow, missing assets).
## 10.7. PDF, preview và compatibility
Searchable PDF: generate DOCX native and use LibreOffice headless to PDF (isolated profile, no macros, no network, timeout), ensure Unicode text extraction and selection; PDF may differ pagination, compare source page mapping via markers. Alternative scanned searchable PDF (future) image background + invisible text layer aligned with OCR bbox, distinct product mode, not editable Word. Image PDF: raster pages selected/original with explicit pdf_kind=image, not searchable. Preview uses same converter as PDF export pinned fonts; preview tied to revision/mode; refresh after edits, show stale badge. If LibreOffice conversion fails, return DOCX download and PDF failed error, retry export only. Test Word and LibreOffice rendering on sample docs; fonts embed when allowed or document fallback. Visual similarity measured after rasterizing source/output aligned at common DPI and reporting reflow/missing pages; not compare unrelated pages as if matched. Content, layout and editability separate metrics.
## 10.8. Example review workflow and synchronization
A title has OCR “THÔNG BAO” raw; user corrects “THÔNG BÁO” via op replace_text target element e1. API checks owner, base revision, If-Match, target exists; transaction inserts revision v2 with raw unchanged, corrected_text, audit correction event; UI updates revision and confidence remains model's original. If user changes class from paragraph to heading, validate style and order; if reorder, new reading_order is permutation; if merge cells, topology validated, preserve text and reason. Export v1 is unchanged; v2 creates new artifact. Concurrent edit of v1 fails, UI shows conflict. Reprocess job from images creates candidate v3; do not auto-apply v2 corrections if bbox/eid changed; optional reconciliation by matching coordinates/text with user confirmation. IR validation, optimistic concurrency and provenance are mandatory to make export repeatable.

