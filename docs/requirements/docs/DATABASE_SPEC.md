# CHƯƠNG 11. THIẾT KẾ CƠ SỞ DỮ LIỆU VÀ LƯU TRỮ
## 11.1. Mô hình logical và quyết định lưu trữ
PostgreSQL giữ metadata, ownership, lifecycle, jobs, model registry, revisions và metrics. JSONB cho IR snapshot bất biến (schema validated), vì layout có nhiều kiểu phần tử khác nhau và revision cần toàn bộ dữ liệu nhất quán; không đồng thời lưu mutable OCR text ở nhiều bảng. Document elements/OCR/layout/table là các object có cấu trúc trong revision IR; khi cần query nhanh, tạo projection read-only (document_elements_index) theo revision, có thể rebuild từ IR, không phải nguồn sự thật. Blob ảnh, crop, weights, DOCX/PDF, báo cáo benchmark lớn lưu object store, metadata có checksum. Người dùng không được dùng path do họ cung cấp để truy cập file. DB và object store phải backup cùng manifest.
![ERD logical (các quan hệ lõi)](../diagrams/erd.png)

*Sơ đồ: ERD logical (các quan hệ lõi).*
## 11.2. Data dictionary
| Bảng | Trường dữ liệu chính | Ràng buộc / index | Vai trò |
| --- | --- | --- | --- |
| users | id UUID PK, email, password_hash, role, status, created_at | unique email lower-case; role owner/researcher/admin | Auth, owner scope |
| sessions | id UUID PK, user_id FK, token_hash, expires_at, revoked_at | unique token_hash; index expiry | Session auth, no raw token |
| processing_profiles | id text PK, config JSONB, config_sha, created_by, active | immutable config version, active flag | Profile resolves models and thresholds |
| documents | id UUID PK, owner_id FK, title, locale, lifecycle, current_revision_id, row_version, timestamps | owner+updated index, soft deletion; pointer checked composite FK | User document root |
| artifacts | id UUID PK, document_id nullable FK, kind, object_key, sha256, mime, size_bytes, width/height, created_at, expires_at | unique object_key; sizes positive, owner scope via doc | Source, page, selected image, export/research blob |
| source_files | id UUID PK, document_id FK, artifact_id FK, display_name, media_type, page_count | unique artifact_id, page count positive | Immutable upload provenance |
| document_pages | id UUID PK, document_id FK, source_file_id FK, page_index, source_page_index, original_artifact_id, prepare_json | unique doc+index deferrable; reorder transaction | Snapshot source order and geometry hints |
| ai_models | id UUID PK, family, task, created_at | unique family/task | Model family registry |
| model_versions | id UUID PK, model_id FK, version, manifest JSONB, checkpoint_key/hash, status, created_at | unique model/version; single active per model if policy; license audit | Immutable model version refs |
| processing_jobs | id UUID PK, document_id nullable FK, kind, status, progress, profile_id FK, spec JSONB, parent_job_id, revision_id, lease_until, timestamps | status/progress constraints; doc+created, queue index | Process/export/preview/delete; evaluation run linked separately |
| processing_stages | id UUID PK, job_id/page_id FK, stage, stage_key, state, attempt_count, output_ref, result_json, timestamps | unique job/page/stage/key; no silent overwrite | Durable stage outcomes |
| job_events | id bigserial PK, job_id FK, event_type, payload JSONB, created_at | index job/id, TTL; no text | SSE/reconnect |
| outbox | id UUID PK, job_id FK, event_type, payload, published_at, created_at | partial pending index | Reliable dispatch |
| document_revisions | id UUID PK, document_id FK, revision_no, parent_revision_id, job_id, ir JSONB, ir_sha, review_state, created_by, created_at | unique doc/revno and doc/id; immutable IR | Document IR as source of truth |
| user_corrections | id UUID PK, revision_id FK, user_id FK, element_ref, operation, old_hash, new_hash, created_at | no raw content duplicated; audit | Revision audit trail |
| export_files | id UUID PK, document_id/revision_id/job_id/artifact_id FK, format, mode, pdf_kind, diagnostics, created_at | unique job_id, no export overwrite | Output file and validation |
| dataset_versions | id text PK, manifest_key, manifest_sha, split_sha, license_state, created_at | immutable approved version, locked test | Research inventory |
| evaluation_runs | id UUID PK, dataset_version_id FK, config, model_refs JSONB, status, artifacts_ref, created_by, timestamps | run config hash; immutable results | Baseline/ablation jobs |
| evaluation_metrics | id UUID PK, run_id FK, metric_name, stratum, value nullable, n_docs/pages/chars, ci_low/high, reason | unique run/metric/stratum; null needs reason | Metrics actual only |
| idempotency_keys | actor_id FK, route, key, request_hash, response JSONB, expires_at | PK actor/route/key | Safe retry semantics |
| system_logs | id bigserial PK, actor_id nullable, correlation_id, action, target_ref, severity, metadata JSONB, created_at | index created_at; privacy TTL | Audit metadata without OCR text |

## 11.3. Constraints, indexes và transaction boundaries
Primary UUID, FK owner/document/job/revision và ON DELETE theo policy. Documents.current_revision_id nullable, composite FK (document_id, revision_id) tránh trỏ revision tài liệu khác, kiểm tra trong transaction. Unique(document_id,page_index) deferrable hoặc reorder qua vị trí tạm trong một transaction; source files immutable. Unique(document_id, revision_no), Unique(job_id,page_id,stage,stage_key) bảo đảm idempotency. Processing stages giữ attempt_count và attempt events; final result references artifact. Check sizes >0, statuses enum, progress 0..100, row_version nonnegative. Với artifact source FK liên kết tài liệu; model/dataset artifact tách scope. ETag từ canonical JSON SHA-256; validate JSONB và semantic IR trước insert. Không index toàn bộ IR hoặc OCR content mặc định vì chi phí/quyền riêng tư; search document title local optional, full-text OCR chỉ khi cần và opt-in.
Index jobs(status, created_at) partial queued/running; jobs(document_id, created_at desc); documents(owner_id, updated_at desc) where deleted_at is null; pages(document_id,page_index); revisions(document_id,revision_no desc); artifacts(document_id,kind); exports(revision_id,created_at desc); evaluation_metrics(run_id,metric_name,stratum); outbox(published_at, created_at) where published_at null; idempotency(actor_id,route,key) unique. Use EXPLAIN and actual query plan before adding indexes. Transaction lock doc row for revision, reject expected base mismatch; current_revision pointer update and correction event commit together. Outbox row insert with job; dispatcher SELECT FOR UPDATE SKIP LOCKED and mark published after send; duplicate queue delivery accepted. Use optimistic job lease with expiry and heartbeat; terminal state compare-and-swap. Read consistency: API queries primary DB; Redis cache optional, no authoritative state.
## 11.4. File storage structure và retention
```
objects/{owner_id}/{document_id}/source/{artifact_id}.bin
objects/{owner_id}/{document_id}/pages/{page_id}/{artifact_id}.png
objects/{owner_id}/{document_id}/jobs/{job_id}/{stage}/{artifact_id}
objects/{owner_id}/{document_id}/exports/{export_id}/{artifact_id}.docx
models/{family}/{version}/{sha256}.weights
research/{dataset_version}/{run_id}/{artifact_id}.json
```
Internal object key random UUID, no user filename path; normalized key allowlist, no symlink follow, atomic write temp + fsync + rename; store MIME, size, sha256, dimensions, role, owner/doc and retention class. Signed URL or API download authenticated, expires 5 minutes Proposed; Content-Disposition attachment sanitized, no execute inline unsafe types. Original, selected, IR, exported files retained per doc retention; optional candidate/crop TTL 24h after job unless research consent, no references deleted until dependent revision/export removed. Tombstone document immediately hides content and revokes download; worker checks deleting state; async purge after cancel jobs, remove blobs and related metadata, retain minimal non-content audit only per policy. Default 30 days last activity (configurable), purge within 24h; backup retention separate (7–30 days Proposed), explicit restore policy to avoid resurrection after delete. Model weights and research corpus managed separately from user files, not automatically deleted or shared across owner.
## 11.5. Physical schema và migration strategy
Bộ handoff có `contracts/schema.sql` với PostgreSQL DDL khởi tạo, constraints và indexes. Đây là baseline Proposed, chưa chạy PostgreSQL thật; chuyển Alembic migration 0001, chạy upgrade/downgrade trong DB test. Quy trình expand–migrate–contract cho breaking schema: add nullable column/index concurrently khi cần, deploy writers dual-read only temporarily, backfill idempotent batches, verify, enforce NOT NULL rồi remove old field sau release. IR major migration tạo revision mới, giữ v1 export đọc được; không rewrite original snapshots. DB backup trước migration, dry run và rollback restore nếu destructive. Local dev database seeded fixture không chứa dữ liệu thật. Model registry write scope admin, dataset rights reviewed; evaluation runs immutable status, metric value nullable với reason nếu N/A. JSON schema/SQL names thống nhất với API adapter; SQL migration không thay thế semantic validation.
