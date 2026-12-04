# CHƯƠNG 12. THIẾT KẾ API VÀ TÍCH HỢP HỆ THỐNG
## 12.1. Quy ước REST và authentication
Base /api/v1, content-type application/json hoặc multipart cho upload; UTF-8; ID UUID; ISO 8601 UTC; request_id/correlation_id. Metadata GET trả 200, create 201, async 202, deletion 202; validation 422, invalid type 415, too large 413, 401 unauth, 403 scope, 404 resource unavailable (không leak owner existence), 409 state/idempotency conflict, 412 ETag mismatch, 429 quota, 503 worker/store unavailable. RFC 9457 style problem: type, title, status, code, detail, request_id, errors list with path/message. Không gửi stack trace/absolute path/recognition text vào lỗi. Auth local dev single owner seeded; remote session cookie HttpOnly Secure SameSite=Lax, CSRF token for mutating requests, password Argon2id, rate limit login; optional OIDC phase v1. API clients must use credentials and X-CSRF-Token when session. Role scopes U/R/A; research/admin checks separately. Internal worker not public API, uses DB/queue under least privilege; no direct user-specified model path.
## 12.2. API catalog
Bảng chi tiết dưới đây là contract đề xuất; OpenAPI 3.1 machine-readable trong handoff cung cấp request/response schemas, examples, parameters, status/error codes; ID examples là fixture hợp lệ. Error codes chung: AUTH_REQUIRED, FORBIDDEN, NOT_FOUND, INVALID_INPUT, UNSUPPORTED_MEDIA, FILE_TOO_LARGE, REVISION_CONFLICT, JOB_CONFLICT, QUOTA_EXCEEDED, SERVICE_UNAVAILABLE. Một job document xử lý cả pipeline; stage-specific actions chỉ researcher dùng qua profile/stage subset, không bypass core.
| Method / endpoint | Actor / chức năng | Request → response (schema) | Success | Validation chính |
| --- | --- | --- | --- | --- |
| POST /auth/login | public / Xác thực session | LoginRequest → Session | 200 | Email valid, password ≥8; rate limit, secure cookie |
| POST /auth/logout | U/R/A / Thu hồi session | None → None | 204 | CSRF; revoke session |
| GET /auth/me | U/R/A / Thông tin actor hiện tại | None → Session | 200 | Valid session |
| POST /documents | U / Tạo document | DocumentCreate → Document | 201 | Title 1–200 chars; locale vi-VN |
| GET /documents | U / Danh sách tài liệu | None → DocumentList | 200 | limit 1–100; cursor opaque; owner filter |
| GET /documents/{document_id} | U / Chi tiết tài liệu | None → Document | 200 | Owner check |
| PATCH /documents/{document_id} | U / Đổi metadata hoặc archive | DocumentPatch → Document | 200 | Only title/lifecycle; cannot restore deleted |
| DELETE /documents/{document_id} | U / Tombstone và purge async | None → Job | 202 | Owner, cancel active jobs; no content after tombstone |
| POST /documents/{document_id}/sources | U / Upload JPG/PNG/PDF, camera/scanner indirect | Upload → UploadResult | 201 | ≤25 MiB/file, ≤40 pages, ≤25MP/page, magic+decode |
| GET /documents/{document_id}/pages | U / List pages theo thứ tự | None → PageList | 200 | Owner, no raw content inline |
| PATCH /documents/{document_id}/pages/order | U / Đổi thứ tự trang | PageOrder → PageList | 200 | Permutation of current pages; snapshot unaffected |
| PATCH /documents/{document_id}/pages/{page_id}/prepare | U / Góc crop/rotation | Prepare → Page | 200 | Four corners, convex/in bounds, angle enum |
| GET /documents/{document_id}/pages/{page_id}/quality | U / Quality report hiện có | None → Quality | 200 | If not computed return status pending |
| POST /documents/{document_id}/pages/{page_id}/quality | U / Queue quality assessment | None → Job | 202 | Authorized page; budget; no inference inline |
| POST /documents/{document_id}/jobs | U / Xử lý pipeline (image/detect/OCR/layout/table) | JobCreate → Job | 202 | Profile exists, page subset, idem key; active conflict |
| GET /documents/{document_id}/jobs | U / Lịch sử xử lý | None → JobList | 200 | limit/cursor; owner |
| GET /jobs/{job_id} | U/R/A / Job status/progress | None → Job | 200 | Owner or researcher/admin scope for own authorized jobs |
| GET /jobs/{job_id}/events | U/R/A / SSE progress stream | None → SSE | 200 | Same owner; Last-Event-ID, heartbeat, fallback GET |
| POST /jobs/{job_id}/cancel | U/R/A / Yêu cầu hủy job | None → Job | 202 | Nonterminal; repeated cancel idempotent |
| POST /jobs/{job_id}/retry | U/R/A / Retry lỗi (job mới) | Retry → Job | 202 | Failed/partial; same pinned version; idem key |
| GET /documents/{document_id}/revisions | U / List immutable revisions | None → RevisionList | 200 | Owner; cursor/limit |
| GET /documents/{document_id}/revisions/{revision_id} | U / IR snapshot | None → IR | 200 | Owner, correct document; ETag |
| PATCH /documents/{document_id}/revision | U / Chỉnh text/layout/order/table/bbox/review | RevisionPatch → Revision | 201 | If-Match/base required; validated ops; 412 conflict |
| POST /documents/{document_id}/exports | U / Xuất Word/PDF hoặc preview | ExportCreate → Job | 202 | Immutable revision, warnings confirmed, format/mode, idem key |
| GET /documents/{document_id}/exports | U / Danh sách exports | None → ExportList | 200 | Owner; limit/cursor |
| GET /exports/{export_id} | U / Export metadata & diagnostics | None → Export | 200 | Owner, revision pinned |
| GET /exports/{export_id}/download | U / Download file | None → Binary | 200 | Owner, no tombstone, sanitized attachment |
| GET /artifacts/{artifact_id}/download | U/R/A / Source/selected/crop authorized download | None → Binary | 200 | Scope ownership or approved research, no arbitrary key |
| GET /profiles | U/R/A / Processing profiles read | None → ProfileList | 200 | Only active allowed for U |
| POST /admin/profiles | A / Register immutable profile version | ProfileCreate → Profile | 201 | Config validation, active model refs/license |
| GET /admin/models | A / Model registry list | None → ModelList | 200 | Admin only; no local checkpoint path exposed |
| POST /admin/models/{model_id}/versions | A / Register audited model version metadata | ModelVersionCreate → ModelVersion | 201 | Trusted local manifest/checksum, no remote code upload |
| POST /admin/model-versions/{version_id}/activate | A / Promote validated version | None → ModelVersion | 200 | License, validation, smoke gate, ADR |
| GET /research/datasets | R/A / Approved dataset versions | None → DatasetList | 200 | No raw PII, no arbitrary file URI |
| POST /research/evaluations | R/A / Run baseline/ablation/evaluation job | EvalCreate → Job | 202 | Approved frozen dataset, protocol, strict, idem key |
| GET /research/evaluations/{run_id} | R/A / Run status and manifest | None → EvalRun | 200 | Research scope; no actual metric before result |
| GET /research/evaluations/{run_id}/metrics | R/A / Metric table including strata/CI | None → MetricList | 200 | Missing values null with reason; no synthetic performance |
| GET /research/evaluations/{run_id}/report | R/A / Download JSON/CSV result artifact | None → Binary | 200 | Authorized completed run; if absent 404 |

## 12.3. Ví dụ request/response và lifecycle
```
POST /api/v1/documents/{document_id}/jobs
Idempotency-Key: 6dcf4b1e-2c92-4f3b-9b6a-fd40391b3f7a
Content-Type: application/json
{"profile_id":"auto-v1","page_ids":[],"strict":false}
```
Empty page_ids means all current pages; otherwise unique existing page IDs ordered by document snapshot. Profile_id resolves active model versions; user cannot change checkpoint. Validate document has pages, no deletion, no active processing job for same document (or queue policy); snapshot input_hashes, page order, transform hints, versions; respond 202.
```
{"id":"00000000-0000-4000-8000-000000000003",
 "kind":"process","status":"QUEUED","progress":0,
 "document_id":"00000000-0000-4000-8000-000000000001",
 "warnings":[],"revision_id":null}
```
Poll GET /jobs/{id} if SSE unavailable; event payload and reconnect:
```
id: 42
event: stage_progress
data: {"job_id":"00000000-0000-4000-8000-000000000003",
       "page_index":0,"stage":"ST08","status":"RUNNING","progress":65}
```
SSE uses same-origin cookie, Last-Event-ID and bounded persisted events; if history expired return current snapshot and reset event; heartbeat 15s Proposed, fallback polling 2–5s, terminal stop. Progress calculated stage weights (validation 5, quality/geometry 10, enhancement/select 20, detection/layout 20, OCR 25, tables/fusion 15, commit 5), aggregate per page; no progress regression within attempt, partial terminal 100 means all pages attempted not all successful. Canceled job cannot create final revision; check state before commit. Retry POST /jobs/{id}/retry creates new id parent, subset failed pages, uses pinned versions unless explicit authorized profile new run; if partial base revision, copy completed pages into new candidate with provenance; corrections never overwritten.
```
PATCH /api/v1/documents/{id}/revision
If-Match: "sha256-of-current-ir"
{"base_revision_id":"00000000-0000-4000-8000-000000000004",
 "ops":[{"op":"replace_text","page_id":"p1",
          "element_id":"e1","text":"THÔNG BÁO"}]}
```
Allowed ops replace_text, set_kind, set_style, reorder, set_review, replace_table (full validated table grid), and set_bbox (when manual correction). No arbitrary JSON patch over owner, source/model provenance, raw text, schema version. Validate string length ≤20k per element, ops max 100, style whitelist, ID references, bbox/cell constraints; return new revision (id, revision_no, etag, ir_url). Error example:
```
{"type":"urn:digitization:error:revision-conflict",
 "title":"Revision đã thay đổi","status":412,
 "code":"REVISION_CONFLICT","detail":"Tải revision mới trước khi lưu.",
 "request_id":"req-demo","errors":[]}
```
Export POST takes immutable revision_id, format docx/pdf, mode editable/high_fidelity, pdf_kind searchable/image (null for docx), allow_partial, include_unreviewed; validate explicit confirmation if warnings. Queue export CPU, response Job, GET /exports/{id} or job output_ref, download route returns content stream or signed URL. Same Idempotency-Key+same body returns original response; body mismatch 409; key TTL 24h proposed, persistent enough for retry. Content-hash upload duplicates not automatic cross owner; may warn user duplicate within doc. Delete revokes URLs immediately or use short TTL plus check on download; avoid signed URL bypass after delete by proxy authorization for local.
## 12.4. Internal contracts and API design validation
JobSpec includes id, kind, document_id, source snapshots, model_refs, profile_sha, strict, requested_by, deadline, attempt; queue payload only job_id. Worker StageResult persisted before progress event; service boundary `ArtifactStore` and `ModelAdapter`. Frontend generated TS types from OpenAPI; errors typed, optional fields truly nullable; no free-form patch raw text. Backend service layer checks owner before storage, DB foreign key consistency. All requests validate before enqueue; unsupported media no source committed; use streaming multipart with count limit. Batch eval endpoint only dataset_version allowlisted, no arbitrary file URIs, no upload models through public API. OpenAPI spec and JSON schema in handoff are baseline implementation contract, not claim server running. CI: validate YAML, schema, generated client, contract tests against real FastAPI OpenAPI, breaking change diff requires ADR; same major URI /v1 additive optional fields; /v2 if incompatible. Client tolerant unknown warning codes, but reject unknown IR major. Timeout: HTTP metadata 10s, upload 60s depending size, no long HTTP inference. SSE disconnect doesn't cancel job. Backpressure 429 with Retry-After. Audit trace spans from HTTP→outbox→worker→revision/export, no user text in telemetry.

