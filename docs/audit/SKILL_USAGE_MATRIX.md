# Skill Usage Matrix

Ngày: 26/11/2026. Bảng phân biệt **đã đọc/áp dụng trong audit**, **đã đọc nhưng workflow chưa chạy**, và **ứng viên tương lai**. Có skill không đồng nghĩa phải cài công nghệ đó. Không chạy script skill chưa review; không cài dependency/skill mới. User scope audit/planning ưu tiên hơn workflow có commit/scaffold/implementation.

## Orchestration theo nhóm nhiệm vụ

| Phase / task | Applicable Skill | Purpose / phạm vi | Expected output / completion condition |
|---|---|---|---|
| Audit: discovery và chia domain độc lập | superpowers:using-superpowers; superpowers:dispatching-parallel-agents | Đọc hướng dẫn, task ownership rõ, agent chỉ đọc rồi viết file report được phân công; không sửa app | Spec/code/ML evidence được coordinator đối chiếu; no shared-file overwrite |
| Audit: code/API review | code-reviewer; fastapi-expert; secure-software-engineering | Review source thực và trust boundaries; không convert framework/khắc phục ngoài scope | PROJECT_AUDIT với static defects riêng runtime checks, scoped release gates |
| Audit: AI/CV/dataset | deep-learning-pytorch; computer-vision-opencv | Kiến trúc từ source/config; normalization/metrics/leakage/lineage, safe checkpoint practices | AI_MODEL_AUDIT và DATASET_AUDIT, unknown explicit, actual smoke riêng saved metrics |
| Audit: read-only Drive | google-drive:google-drive | Metadata/list root và subtree liên quan, hai JSON nhỏ; không upload/download dataset/weights | Inventory có IDs/path/bytes/scope; không suy ra local mount hoặc full access |
| Audit: specification/Spec Kit | speckit-constitution/specify/clarify/plan/checklist/tasks/analyze/converge | Đọc workflow prerequisites; đánh giá .specify và reuse contracts; không khởi tạo lại/chạy implement | SPECIFICATION_GAP_ANALYSIS và SPEC_KIT_ADOPTION_PLAN; feature docs chưa tạo |
| Audit: TO-BE và transition | software-architecture; codebase-design; superpowers:brainstorming | Đặt drivers/alternatives/tradeoffs trên existing assets; design proposals theo yêu cầu đã rõ | ARCHITECTURE_ALIGNMENT có boundaries/ownership/failure behavior; mọi decision Proposed |
| Audit: diagrams/ADR | c4-diagramming; adr-authoring | Tách context/container/component/flow, reusable decision rationale, validation gates | 7 loại view trong alignment, embedded proposed ADRs; renderer limitation explicit |
| Audit: completion | verification-before-completion | Fresh execution evidence, links/IDs/reports consistency, Git scope | Counts/check outcomes/blockers, exactly10 reports, no source edits claimed beyond observed diff |

Skill source local: [software-architecture](../../.agents/skills/software-architecture/SKILL.md), [codebase-design](../../.agents/skills/codebase-design/SKILL.md), [c4-diagramming](../../.agents/skills/c4-diagramming/SKILL.md), [adr-authoring](../../.agents/skills/adr-authoring/SKILL.md), [deep-learning-pytorch](../../.agents/skills/deep-learning-pytorch/SKILL.md), [computer-vision-opencv](../../.agents/skills/computer-vision-opencv/SKILL.md), [verification-before-completion](../../.agents/skills/verification-before-completion/SKILL.md). Host plugin skills nằm tại paths được cung cấp trong phiên, không thuộc application dependency.

Phạm vi reference đã dùng ở root: `using-superpowers/references/codex-tools.md`; architecture characteristics/tradeoffs, styles/granularity, coupling/data ownership, distributed workflows, migration/coexistence, evolution/fitness; C4 technical-diagram-communication; ADR format và fitness-functions. Skill đề nghị tool/plugin/reference khác không có hoặc không cần không tạo dependency bắt buộc. Không áp dụng requirement tạo/commit design doc ở nơi khác vì user đã quy định output `docs/audit/` và cấm commit/implementation.

## Mapping kế hoạch phát triển — chưa thực thi

| Phase | Task | Applicable Skill | Purpose | Expected Output / acceptance |
|---|---|---|---|---|
| 0 | Resolve architecture/contracts/priority conflicts | software-architecture, adr-authoring | Decision scope/authority rõ | Accepted/rejected dispositions do user, không tự Accepted |
| 1 | Environment/model compatibility | deep-learning-pytorch, verification-before-completion | Pin sau actual smoke, giữ model | CPU/GPU locks, import/load/output evidence |
| 1 | Dataset/GT/duplicate graph | computer-vision-opencv; huggingface-datasets khi cần HF Viewer; secure-software-engineering | Grouping/rights/annotation QA | Versioned manifest/independent protocol/license ledger |
| 1 | Benchmark/evaluator fixtures | test-master, computer-vision-opencv | Micro CER/WER, failed denominator, CIs | Known-distance tests + immutable outputs |
| 2 | Existing model integration | deep-learning-pytorch, computer-vision-opencv, codebase-design | Strict no-download adapters, task separation | Real licensed sample, SHA/vocab/shape mismatch tests |
| 3 | Geometry/quality/policy | computer-vision-opencv, codebase-design | Canonical transforms/val calibration | ≤1px fixture roundtrip, transparent fallback |
| 4 | Detection/layout candidate evaluation | computer-vision-opencv, deep-learning-pytorch | Benchmark DB/layout vs heuristic | F1/AP/coverage/order/runtime/rights report |
| 5 | IR/table/order | codebase-design, api-design-and-evolution, data-architect | Schema semantics và ownership | Cycle/bounds/span negatives + no dropped lines |
| 6 | DOCX/PDF renderer | docx, pdf (đọc khi thực sự thao tác artifact) | Native export và render/inspect | OOXML spans/text, selectable PDF và conversion diagnostics |
| 7 | FastAPI/storage/jobs/auth | fastapi-expert, secure-software-engineering, data-architect, sql-pro | Implement approved contract/owner/retry invariants | Contract/integration/crash/replay/IDOR tests |
| 8 | Workspace/capture/editor | test-master, secure-software-engineering | UX/negative/E2E và data handling | Real flow camera/upload→review/export, IME/ETag/accessibility |
| 9 | System integration | test-master, verification-before-completion | Full story real models + isolated fixture CI | Live model E2E evidence and core coverage measured |
| 10 | Conditional Free-Colab experiments | deep-learning-pytorch, jupyter-notebook nếu sửa notebook | Budget/AMP/resume/provenance, no test tune | Actual val ablation, locked confirmation report |
| 10 | Experiment tracking mở rộng, chỉ khi cần | mlflow-onboarding | Đánh giá need trước cài server | Small pilot có lợi ích rõ, optional |
| 11 | Deploy/monitor/release | devops-engineer, monitoring-expert, secure-software-engineering, verification | Pin images, privacy/restore/metrics | Compose CPU/GPU + release evidence sau approval |
| Mỗi feature được duyệt | speckit-* theo dependency | Reuse master FR/NFR/TC, scope feature | spec→clarify→plan→checklist/tasks→analyze; implement chỉ sau user giao việc; converge sau implementation thực |

Skill ở bảng tương lai **chưa được kích hoạt để triển khai**. Chưa đọc toàn bộ references/scripts của mọi future skill; bắt buộc kiểm lại đúng SKILL.md, references và side effects trước dùng. Không xem skill matrix là xác nhận công cụ có thể chạy trong environment hiện tại.

## Những lựa chọn không áp dụng

- Không Flutter/Dart/Spring Boot skill: không thấy runtime ứng dụng tương ứng. React trong spec không là lý do rewrite demo ngay.
- Không YOLO training/tuning/datasets: chưa có decision/task evidence cần YOLO. Layout/DB model candidate phải qua own rights/evaluation.
- Không Gradio: demo hiện là FastAPI, không thay demo stack.
- Không ai-slop-cleaner/code-simplifier/repo-maintainer mutations: audit chỉ ghi dead/duplicate/legacy issues, không xóa notebook/checkpoint/dataset/code.
- Không speckit-implement, không Spec Kit bootstrap/reinit và không tự tạo tất cả feature specs.
- Không docx/pdf conversion để phân tích prose khi bản Markdown đầy đủ đã có; DOCX là file tồn tại nhưng chưa render/đối chiếu layout. Các skill tương ứng chỉ dùng nếu cần artifact-format verification.

## Điều kiện kiểm chứng skill workflow

`improve-architecture` và `refactor` có thư mục thật nhưng không cần chạy audit mutation workflow. Một số narrow skills được architecture routing nhắc đến không nằm catalog; ghi routing limitation, dùng read-only source evidence thay vì tự cài skill. Các script Spec Kit có thể persist `.specify/feature.json` khi resolve feature; không chạy mặc định trong audit. Constitution hiện placeholder, prerequisites feature artifacts thiếu: đọc `speckit-analyze` không có nghĩa đã chạy cross-artifact analyzer thành công. Skill không được dùng để suy diễn result, tăng scope hoặc vượt authorization.
