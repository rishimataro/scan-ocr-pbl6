# CHƯƠNG 4. SOFTWARE REQUIREMENTS SPECIFICATION
## 4.1. Quy ước và các actor
FR là yêu cầu chức năng; NFR là yêu cầu phi chức năng; TC là mã kiểm thử; AC là điều kiện nghiệm thu. Actor U = owner/người dùng; R = researcher; A = admin; W = worker nội bộ. Mọi thao tác có tài nguyên phải xác thực owner, hoặc scope nghiên cứu/admin chuyên biệt. Mọi timestamp lưu UTC ISO 8601, ID UUID, lỗi theo mã thống nhất. Trạng thái chức năng dưới đây là Proposed. Tài nguyên bất biến gồm source file, output stage, revision và export; mọi thay đổi tạo phiên bản hoặc tombstone, không ghi đè bằng kết quả mới.
## 4.2. Đặc tả chức năng theo mã FR
### FR01. Xác thực và quyền tài liệu
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | U/R/A; Must |
| Trigger / Preconditions | Mở ứng dụng; local owner seeded hoặc remote tài khoản hợp lệ |
| Input | Email/password hoặc session cookie |
| Main flow | Xác thực → session → kiểm tra quyền theo scope/owner từng route |
| Alternative flow | Local mode chỉ localhost; hết hạn yêu cầu đăng nhập lại |
| Exception flow | 401 sai/hết hạn; 404 cross-owner; 429 brute force |
| Output / Business rules | Session/token metadata; không trả password hash |
| Acceptance criteria | Hai owner không đọc được tài liệu của nhau; session revoke được |
| Dependencies / test | NFR06, DB Users; TC-S02 |

### FR02. Tạo và quản lý tài liệu
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | U; Must |
| Trigger / Preconditions | Bấm Tạo mới; đã đăng nhập |
| Input | title, locale=vi-VN |
| Main flow | Validate → create DRAFT → return document_id |
| Alternative flow | Đổi title/archived qua PATCH |
| Exception flow | 422 title quá dài; 404 không thuộc owner |
| Output / Business rules | Document metadata; title ≤200 ký tự |
| Acceptance criteria | Create/list/get/update chỉ owner; không có revision giả |
| Dependencies / test | FR01; TC-U01 |

### FR03. Tải ảnh hoặc PDF scan
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | U; Must |
| Trigger / Preconditions | Thêm tệp; doc chưa deleting |
| Input | Multipart JPG/PNG/PDF, nhiều tệp |
| Main flow | Stream, kiểm MIME/magic, decode limit, hash, lưu source và page artifacts theo thứ tự |
| Alternative flow | Nhập file scanner, duplicate trong doc cảnh báo; PDF raster bounded |
| Exception flow | 413 size/pixel, 415 type, 422 decode; không commit trang lỗi |
| Output / Business rules | Source/page refs; ≤25 MiB/file, ≤40 pages/doc, ≤25 MP/page |
| Acceptance criteria | Upload ảnh/PDF hợp lệ, sai magic reject, pixel bomb reject, rollback |
| Dependencies / test | FR02, ST01; TC-S01, TC-U01 |

### FR04. Chụp ảnh camera/webcam
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | U; Must |
| Trigger / Preconditions | Mở Capture; browser HTTPS/localhost, permission |
| Input | MediaDevices stream, captured JPEG/PNG |
| Main flow | Preview → focus/lighting hints → capture → confirm → FR03 |
| Alternative flow | Permission denied/file fallback; retake |
| Exception flow | Camera unavailable, not supported, stream stop when leave |
| Output / Business rules | Page uploaded, no capture without action; stop tracks |
| Acceptance criteria | Chụp và retake, denied permission fallback; không tự gửi ảnh |
| Dependencies / test | FR03; TC-UI02 |

### FR05. Chuẩn bị trang, xoay/crop/reorder
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | U; Must |
| Trigger / Preconditions | Mở Prepare; doc có pages |
| Input | page IDs, corner points, orientation |
| Main flow | Drag/reorder, crop corners, rotate, validate and save input snapshot |
| Alternative flow | Reset to original; scanner image already aligned |
| Exception flow | 422 invalid polygon/order, 409 doc deleting |
| Output / Business rules | Page preparation metadata; source immutable, job snapshot unchanged |
| Acceptance criteria | Thay thứ tự 3 trang; transform roundtrip ≤1 px trên fixture; current job snapshot giữ nguyên |
| Dependencies / test | FR03; TC-G01, TC-U01 |

### FR06. Đánh giá chất lượng ảnh
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | U/W; Must |
| Trigger / Preconditions | Prepare hoặc ST02; decode hợp lệ |
| Input | Image ref and quality profile |
| Main flow | Tính features, severity, flags; hiển thị recapture suggestions |
| Alternative flow | Unknown/uncertain confidence, manual corners |
| Exception flow | Decode invalid fail; feature unavailable nullable |
| Output / Business rules | QualityReport with reasons, no true CER claim |
| Acceptance criteria | Ảnh mờ fixture có flag theo config; clean bypass candidate; report hash |
| Dependencies / test | FR03, ST02; TC-AI03 |

### FR07. Tạo job xử lý và theo dõi
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | U/W; Must |
| Trigger / Preconditions | Bấm Xử lý; pages hợp lệ |
| Input | profile_id, page_ids, strict, idem key |
| Main flow | Validate → snapshot → enqueue → stage updates SSE/poll → terminal |
| Alternative flow | SSE mất kết nối polling; partial list pages; cancel/retry |
| Exception flow | 409 active/idem conflict; 429 quota; 503 unavailable |
| Output / Business rules | Job durable; no request-thread inference |
| Acceptance criteria | Duplicate key same response, crash/retry idempotent, cancel no final revision |
| Dependencies / test | FR05, FR06, ST01–ST11; TC-J01, TC-J02 |

### FR08. Hiệu chỉnh hình học và enhancement
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | W/U; Must |
| Trigger / Preconditions | Worker ST03/04/05; job snapshot pinned |
| Input | Canonical image, profile, model refs |
| Main flow | Rectify → raw candidate → OpenCV/M4 → validate/score → select |
| Alternative flow | Force mode; raw fallback warning; user corners |
| Exception flow | OOM/timeout reduced tile then fallback; strict eval fail |
| Output / Business rules | Selected image, transform, decision provenance; original immutable |
| Acceptance criteria | Load M4 strict, finite outputs; fallback recorded, no silent mock |
| Dependencies / test | FR07, ST03–05; TC-G01, TC-AI03 |

### FR09. So sánh ảnh trước/sau
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | U; Should |
| Trigger / Preconditions | Job có canonical/selected refs |
| Input | page_id, candidate artifact IDs |
| Main flow | Toggle raw/selected/original; zoom sync; show selected reason |
| Alternative flow | Candidate expired show unavailable; compare side-by-side |
| Exception flow | 404 unauthorized/missing, no broken UI |
| Output / Business rules | Visual compare linked canonical; no image content log |
| Acceptance criteria | Original SHA unchanged, synchronized zoom and correct overlay |
| Dependencies / test | FR08; TC-UI01 |

### FR10. Phát hiện vùng chữ
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | W; Must |
| Trigger / Preconditions | ST06; selected image valid |
| Input | PageImageRef, detector profile |
| Main flow | DB polygon detection → inverse resize/pad → line merge/crop |
| Alternative flow | Raw retry if severe coverage suspicion; blank warning |
| Exception flow | Invalid polygon quarantined; detector fail page partial |
| Output / Business rules | Line polygons/confidence, canonical coords; no recognition in detector |
| Acceptance criteria | Fixture bounds, matching F1 on validation; missed lines counted |
| Dependencies / test | FR08, ST06; TC-AI04, TC-G01 |

### FR11. OCR tiếng Việt
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | W; Must |
| Trigger / Preconditions | ST08; line crops from detector |
| Input | CropRef, pinned VietOCR checkpoint/vocab |
| Main flow | Batch widths → inference → raw/NFC → confidence nullable → errors |
| Alternative flow | Long crop split at gap; post-process suggestion; low score flag |
| Exception flow | Vocab/checkpoint mismatch fail; OOM reduce batch; no cloud fallback |
| Output / Business rules | RecognitionResult; keep dấu, text_raw immutable |
| Acceptance criteria | Strict load; NFC test, real eval CER <0.10 e2e criterion measured |
| Dependencies / test | FR10, ST08; TC-AI01, TC-AI02 |

### FR12. Phân tích layout và thứ tự đọc
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | W; Must |
| Trigger / Preconditions | ST07/10; canonical/lines ready |
| Input | Image + region/line outputs |
| Main flow | Detect classes → assign lines → order graph/toposort → orphan preserve |
| Alternative flow | Layout failed text-only provisional; uncertain review |
| Exception flow | Cycle resolve flagged; invalid IR fail |
| Output / Business rules | Typed elements/order, warnings; no dropped lines |
| Acceptance criteria | Two-column fixture correct order, no duplicate ID; layout AP and coverage reported |
| Dependencies / test | FR10, FR11, ST07/10; TC-IR01, TC-AI04 |

### FR13. Nhận dạng và sửa cấu trúc bảng
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | W/U; Must |
| Trigger / Preconditions | Layout table region or user class; table inspector |
| Input | Table crop, polygons, OCR, replacement grid |
| Main flow | Grid rule→TATR fallback→assign cells→validate→review edits |
| Alternative flow | Borderless/merged fallback; invalid grid user fixes |
| Exception flow | Overlapping/out of bounds spans 422; no fake topology |
| Output / Business rules | TableGrid, row/col spans, blank cells; OCR via VietOCR |
| Acceptance criteria | 2×3 grid with merged anchor native; overlap rejected; GriTS report |
| Dependencies / test | FR11, FR12, ST09; TC-T01, TC-X01 |

### FR14. Tạo Document IR và workspace review
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | W/U; Must |
| Trigger / Preconditions | Pages processed; open revision |
| Input | Stage results, IR revision, page ID |
| Main flow | Fuse → validate → persist immutable revision → display bbox/lines/low score |
| Alternative flow | Partial page flags, text-only layout warning |
| Exception flow | Invalid transform/schema fail; missing artifact warning |
| Output / Business rules | IR version, provenance, review status and links |
| Acceptance criteria | Schema/semantic checks pass; selected bbox links correct text; missing page visible |
| Dependencies / test | FR08–13, ST11; TC-IR01, TC-UI01 |

### FR15. Chỉnh sửa OCR/layout/order
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | U; Must |
| Trigger / Preconditions | Review revision, base matches current |
| Input | If-Match, base_revision_id, operations |
| Main flow | Validate ops → clone IR → apply corrected fields → new revision/audit |
| Alternative flow | Manual bbox/order/class/style, mark reviewed; conflict reload draft |
| Exception flow | 412 etag, 422 invalid grid/IDs; no last-write-wins |
| Output / Business rules | New revision/etag, raw untouched; correction history |
| Acceptance criteria | Change dấu preserves raw/score, two-tab conflict; old export unchanged |
| Dependencies / test | FR14; TC-E01, TC-T01 |

### FR16. Tái tạo và xuất Word/PDF
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | U/W; Must |
| Trigger / Preconditions | Select revision; confirm partial/unreviewed |
| Input | format, mode, pdf_kind, revision_id, flags |
| Main flow | Enqueue export → native Word → optional PDF convert → validation/download |
| Alternative flow | High-fidelity reflow warnings; image PDF explicit; DOCX retained on PDF fail |
| Exception flow | 422 invalid revision, converter timeout, missing assets |
| Output / Business rules | Export artifact/hash/diagnostics, immutable revision pointer |
| Acceptance criteria | OOXML native paragraphs/table spans, no full-page screenshot; PDF searchable test |
| Dependencies / test | FR14, FR15, ST12; TC-X01, TC-X02 |

### FR17. Lịch sử, xóa và quản lý profile
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | U/A; Must |
| Trigger / Preconditions | Open history/settings; owned doc or admin scope |
| Input | filters, document_id, profile config/version |
| Main flow | List versions/jobs/exports → select; archive/delete; admin register validated profile |
| Alternative flow | Retry failed job, restore archived (not deleted) |
| Exception flow | 404 cross-owner; 409 profile invalid/in use; deleting blocks new job |
| Output / Business rules | Tombstone, purge job, immutable profile snapshots |
| Acceptance criteria | Delete revokes downloads; purge ≤24h test; profile pin unchanged in running job |
| Dependencies / test | FR01, FR07, FR16; TC-S03, TC-J02 |

### FR18. Đánh giá mô hình và nghiên cứu
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | R/A; Should |
| Trigger / Preconditions | Research dashboard/CLI; approved frozen manifest |
| Input | dataset_version, run_config, model refs, protocol |
| Main flow | Create run → evaluate baseline → persist metrics/artifacts → export report |
| Alternative flow | Missing paired ref metric N/A; fail run strict; validation vs locked test |
| Exception flow | 403 scope, 422 dataset/model rights, no test tune |
| Output / Business rules | EvaluationRun, metrics, hashes, charts only actual data |
| Acceptance criteria | Run reproducible on fixture; leakage check fails invalid split; results blank until actual run |
| Dependencies / test | FR07, FR14, model registry; TC-AI01, TC-AI02, TC-D01 |


## 4.3. Yêu cầu phi chức năng (NFR)
| ID | Yêu cầu / ngưỡng Proposed | Phương pháp kiểm tra |
| NFR01 | CER <0,10 trên test độc lập trước review; không bỏ vùng missed | E01–E07, TC-AI01, báo cáo CI |
| NFR02 | GPU p95 ≤30 s/trang, CPU ≤120 s/trang; trang ≤8 MP; một job active/GPU, cấu hình phần cứng ghi log | TC-P01: ≥30 trang, warm/cold, p50/p95, VRAM |
| NFR03 | API metadata p95 ≤500 ms trên local 5 người đồng thời, không bao gồm upload/inference | Locust/k6, 5 phút, error rate <1% |
| NFR04 | File ≤25 MiB, ≤40 trang/tài liệu, ≤25 MP/trang sau decode; giới hạn config và từ chối sớm | TC-S01, kích thước compressed/decoded, PDF bomb |
| NFR05 | Job durable: retry sau crash không sinh duplicate IR/artifact; progress monotonic trong attempt; hủy hợp tác | TC-J02, kill worker, broker redelivery |
| NFR06 | Không cross-owner, signed URL ngắn hạn, TLS khi remote, secret không vào Git/log | TC-S02, IDOR, credential scan |
| NFR07 | Quyền riêng tư local-first, không cloud mặc định; retention mặc định 30 ngày có cấu hình; xóa DB metadata phù hợp và blobs trong 24h | TC-S03, purge/backup rotation audit |
| NFR08 | Maintainability: schema/version pin, adapter độc lập; lint/typecheck, review PR, coverage ≥80% core logic (không phải metric duy nhất) | CI, contract tests, ADR |
| NFR09 | Khả năng phục hồi: backup DB hằng ngày khi staging/production, restore thử mỗi release; RPO 24h, RTO 4h dự kiến | TC-O01: restore DB + object manifest |
| NFR10 | Desktop 1280px trở lên tối ưu workspace, tablet/mobile hỗ trợ capture/review đơn giản, keyboard navigation và WCAG AA contrast | TC-UI02, Chrome/Edge/Firefox, Safari mobile nếu có |
| NFR11 | Reproducibility: dataset/model/config hash, seed, env, hardware; kết quả và GT lưu versioned; eval không có sửa tay | TC-AI02, rerun run_id mới |
| NFR12 | Tương thích Word DOCX native và PDF có text selectable; font fallback được báo cáo | TC-X01, kiểm tra OOXML + Word/LibreOffice |
| NFR13 | Khả năng mở rộng: worker concurrency configurable; queue backpressure, CPU/GPU profiles; không gắn model vào web request thread | TC-P02, 20 job queued, memory budget |
| NFR14 | Bảo toàn chứng cứ: raw text, ảnh gốc và tọa độ không bị mất khi sửa; truy hồi bản chỉnh sửa đúng revision | TC-IR01, TC-E01, compare hash |
## 4.4. Trạng thái tài liệu và job
Document state được suy ra từ revision và job: DRAFT khi chưa có revision; PROCESSING nếu có job xử lý; REVIEW_READY nếu revision đã hợp lệ nhưng chưa xác nhận; REVIEWED nếu người dùng xác nhận revision cụ thể; ARCHIVED nếu user lưu trữ; DELETING/DELETED là trạng thái lifecycle. Export job không làm mất trạng thái review. Processing job state: QUEUED → RUNNING → SUCCEEDED hoặc PARTIAL hoặc FAILED hoặc CANCELLED; RUNNING → CANCEL_REQUESTED → CANCELLED (worker kiểm tra giữa các stage). QUEUED có thể hủy trực tiếp. Không quay ngược trạng thái terminal; retry tạo job mới, liên kết parent_job_id, snapshot version/model/profile. Nếu một trang lỗi, PARTIAL và danh sách trang lỗi; export từ partial chỉ khi người dùng xác nhận rõ trang thiếu, không mặc định loại bỏ. Khi processing mới hoàn thành không tự ghi đè revision đã sửa; tạo revision candidate và người dùng chọn base.
![Vòng đời job](../diagrams/job.png)

*Sơ đồ: Vòng đời job.*
## 4.5. Quy tắc nghiệp vụ xuyên module
Một tài liệu gồm danh sách page_id duy nhất, page_index bắt đầu 0, thứ tự được ghi trong snapshot job. Sửa reorder/crop/rotate khi đang xử lý tạo bản nháp mới, không ảnh hưởng job đang chạy. Mỗi job pin model version theo profile và input hash ngay lúc tạo. OCR raw và corrected_text tách biệt; mỗi correction ghi editor, timestamp, target element, old/new hash và lý do. Confidence không được đổi thành 1.0 sau sửa tay; review_status tách riêng. Mọi export trỏ revision bất biến. Các API idempotent áp dụng Idempotency-Key theo actor + route + key + request hash, xung đột trả 409. Cập nhật revision dùng If-Match và base_revision_id; xung đột trả 412/409 theo hợp đồng. Không có endpoint trực tiếp cho user tùy ý tải weights hoặc thực thi mã.
