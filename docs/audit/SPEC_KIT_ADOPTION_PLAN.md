# Kế hoạch áp dụng Spec Kit — audit 2026-11-26

Đây là đề xuất adoption, không phải một lần chạy Spec Kit. Không ghi đè constitution/templates/feature metadata, không tạo feature/branch/tasks mới, không chạy implement hoặc hook có side effect. Specification hiện có được giữ nguyên làm product baseline.

## 1. Trạng thái xác minh

| Artifact | Evidence hiện tại | Kết luận |
|---|---|---|
| `.specify/init-options.json:1–10` | codex,ai_skills=true,feature_numbering=sequential,script=ps,speckit_version1.4.3 | Scaffold đã cài, không đồng nghĩa SDD đã áp dụng |
| `.specify/integration.json:1–16` | codex installed/default,invoke_separator '-' | Skill command `$speckit-*`; không giả slash command harness khác |
| `.specify/integrations/{speckit,codex}.manifest.json` | installed2026-11-23; hashes scripts/templates/9skills | Lưu provenance cài đặt; chưa đối chiếu toàn bộ hashes với registry bên ngoài |
| `.specify/memory/constitution.md:1–52` | [PROJECT_NAME],[PRINCIPLE_*],[GOVERNANCE_RULES],[CONSTITUTION_VERSION]… nguyên placeholder | Chưa ratify. Không lấy example comments thành quy tắc có hiệu lực |
| `.specify/memory/.constitution-template.json` | source=core,template hash | Nguồn scaffold, không evidence adoption |
| `.specify/templates/{constitution,spec,plan,tasks,checklist}-template.md` | templates chứa placeholder chuẩn | Giữ template, không bulk thay tên/project-wide regeneration |
| `specs/` | không tồn tại trong inventory | Chưa feature spec/plan/tasks machine-consumable |
| `.specify/feature.json` | không có trong inventory | Chưa active feature explicit; không tạo chỉ để analyzer chạy |
| `.specify/extensions.yml` | không có trong inventory | Không hooks cấu hình được tìm thấy; vẫn review lại trước invocation tương lai |
| `.specify/workflows/speckit/workflow.yml:1–91` | Full SDD Cycle1.0.2: specify→review-spec→plan→review-plan→tasks→implement | Không chạy full-cycle trong audit. Gate trước spec/plan không thay implementation authorization của người dùng |
| `.specify/workflows/workflow-registry.json` | bundled speckit workflow1.0.2 | Workflow version khác package1.4.3 là hai artifact khác nhau, không tự gọi conflict |
| `docs/requirements/docs/TASKS.md`,contracts/tasks.csv |27epics T001–T027; table/CSV, dependencies theo phase | Product WBS có giá trị, nhưng chưa `[ ] T### [US#] file/path` tasks Spec Kit |

## 2. Các skill đã đọc và ranh giới sử dụng

Các đường dẫn trong bảng là actual local SKILL.md dưới `.agents/skills/`. Chỉ đọc quy trình để đề xuất, không dispatch write flows. Skill có hướng dẫn ghi không vượt quyền audit hiện tại.

| Skill | Actual behavior cần biết | Prerequisite / quyết định |
|---|---|---|
| `speckit-constitution/SKILL.md` | Resolve active template, thay placeholders,Sync Impact Report,semver; overwrite **chỉ constitution** | Sau khi được phép governance update; lấy principles từ yêu cầu hiện tại/AGENTS và baseline, không sửa template |
| `speckit-specify/SKILL.md` | Một feature mỗi invocation; tạo specs/NNN-name/spec.md và checklists/requirements.md,ghi `.specify/feature.json`; branch qua optional hook,feature dir độc lập branch | Không dùng để dựng lại toàn bộ15chương. Feature đầu nhỏ và crosslink FR/RQ/TC gốc |
| `speckit-clarify/SKILL.md` | Read feature,scan ambiguity; ≤5 câu từng lần; ghi mỗi câu trả lời vào spec và re-evaluate built-in checklist | Cần feature spec hiện hữu; không giả người dùng đã approve scope/identity/scorer |
| `speckit-plan/SKILL.md` | setup-plan script,có thể copy/write plan; Phase0 research; Phase1 data-model/contracts/quickstart; constitution gates | Không copy kiến trúc mẫu đè current src. Dùng decisions confirmed,phân rõ current/proposed |
| `speckit-checklist/SKILL.md:12–40,86–240` | Checklist chất lượng **yêu cầu**, không implementation tests; generate/append items unchecked; reviewer sở hữu marker | Check completeness/clarity/conflict/AC measurable; không tick pass dựa code smoke |
| `speckit-tasks/SKILL.md:61–102,140–205` | tasks theo user story,checkbox/ID/path/[P]/[US#],dependencies; constrained field phải cite `data-model.md` + `Entity.field` ở implementation task | Có spec+plan; tests bắt buộc ở project dù generic skill nói 'if requested'. Preserve WBS crosswalk thay renumberT001–27 gốc |
| `speckit-analyze/SKILL.md:61–90` | Strictly read-only cross-artifact analysis, chỉ sau tasks hoàn chỉnh; cần spec/plan/tasks; constitution authority | Hiện chưa đáp ứng, báo **NOT READY**, không giả có formal analyze pass. Audit gap report là kiểm tra riêng |
| `speckit-converge/SKILL.md:61–108` | **Sau implement đã chạy** trên tasks hiện tại; chỉ append convergence phase/tasks; không sửa code/spec/plan; unfilled constitution skip gracefully | Không dùng làm first audit command. Trái vị trí converge-before-implement trong workflow định hướng; giữ conflict và đề xuất thứ tự đúng actual skill |
| `speckit-implement/SKILL.md` | Có writes code/ignore files/checkoff tasks,checklist gate rồi thực thi | **PROHIBITED trong audit**. Chỉ dùng sau audit/architecture/roadmap được user chấp thuận và có yêu cầu implementation tiếp theo |

Skill instructions/metadata version1.4.3 thống nhất package installed. Scope AGENTS bắt buộc giữ models/checkpoints,raw immutable,no test tuning,local-first,real evidence. Constitution template chưa có authority override những yêu cầu này.

## 3. Nguy cơ side effect trong lệnh kiểm tra

Đã đọc `.specify/scripts/powershell/check-prerequisites.ps1` và các phần path-resolution của `common.ps1` trước cân nhắc chạy.

- `check-prerequisites.ps1:63–69`: nhánh `-PathsOnly` gọi `Get-FeaturePathsEnv -NoPersist`; nhánh bình thường gọi không cờ này.
- `common.ps1:113–158`: helper persist có New-Item/WriteAllText vào `.specify/feature.json`.
- `common.ps1:161–174`: có `-NoPersist` và environment `SPECIFY_FEATURE_NO_PERSIST=1` để ngăn persistence.
- Actual analyzer yêu cầu `check-prerequisites.ps1 -Json -RequireSpec -RequireTasks -IncludeTasks`, nhưng không chạy lệnh này trong audit vì chưa feature và cần tránh write metadata. Không biến extension hooks thành phép chạy tùy ý.

Nếu chỉ kiểm path một lần ở phiên sau, reviewed variant `check-prerequisites.ps1 -Json -PathsOnly` bỏ persist nhưng vẫn có thể fail vì chưa active feature. Nếu cần prerequisite validation sau khi tạo feature được phép, dùng process-scoped `SPECIFY_FEATURE_NO_PERSIST=1` và restore env cũ trong finally; đây là đề xuất, chưa thực thi. Các setup-plan/setup-tasks/create-new-feature là scripts ghi; không xem tên 'setup/check' như chứng minh read-only.

## 4. Tận dụng bộ15chương hiện có

Giữ `docs/requirements/PRODUCT_SPECIFICATION.md` và contracts thành product baseline versioned; extracts chương là views. Không tạo constitution bằng copy toàn bộ specification. Không copy mọi contract vào nhiều feature rồi để drift.

Đề xuất crosswalk:

| Nguồn hiện tại | Artifact Spec Kit tương lai | Quy tắc tái sử dụng |
|---|---|---|
| PRD/SRS/RQ+AC | feature spec.md | Reference `FR11`, `NFR11`, `RQ03` gốc; nếu Spec Kit yêu cầu FR-001 local, ghi mapping rõ. Không đổi ID product |
| SDD/AI/DATASET/EXPERIMENT | plan.md/research.md | Dẫn decision và evidence code/model mới, ghi Proposed/Confirmed,quyết định có ADR |
| API_SPEC/DATABASE_SPEC/contracts | data-model.md + contracts references | Canonical constraints exact field names; minimal compatibility adapter khi cần; no silent design↔runtime substitution |
| WBS T001–T027 | feature tasks.md | WBS là epic,parent reference; localT### thuộc feature namespace rõ, `[WBS:T001] [SRS:FR11] [TC-AI02]`; không gán checkbox completed từ bảng gốc |
| TEST_PLAN/TCs | tasks tests + quickstart.md | Command/fixture/output/hash/blocker cụ thể; tách fixture vs real model smoke; core coverage≥80% phải đo thật |
| RTM CSV | derived mapping | Expand ranges và shorthand TC; bổ sung NFR IDs từng dòng; kiểm orphan requirements/tasks |
| reports hiện hữu | research evidence links | Giữ historic scorer/protocol,tạo version mới khi normalization/holdout thay đổi; không rewrite metrics trước |

`data-model.md` nên ghi rõ Owner.id/public UUID vs IR-local ID,Artifact.sha256,Page canonical bounds/transform,TableCell spans/coverage,Revision base/ETag,Export format/pdf_kind,Metric nullable-reason,Job terminal/cancel constraints nếu feature liên quan. Tasks cite canonical Entity.field; không lặp constraint số ở nhiều nơi gây drift.

## 5. Constitution nội dung đề xuất, chưa ratify

1. Preserve research assets: NAFNet_M4/VietOCR originals read-only,hash/lineage; không thay recognizer hoặc guess architecture; model change phải ADR+validation+review.
2. Evidence/reproducibility: no fake endpoint/charts/metrics; strict model load,finite shape,input/output/vocab/config/dataset/env hashes; fixture rõ nhãn.
3. Scientific integrity: split theo document/near duplicates,independent locked test trước run,không tune test; NFC full-page micro CER trước user edits,failed/missed pages được tính.
4. Immutable source/revisions: raw image/text không overwrite,canonical pixel transforms; schema+semantic validation; export pin revision; optimistic concurrency.
5. Local-first/privacy/security: least privilege owner checks,upload decode limits,no PII logs,no external transfer/training reuse thiếu consent; rights/license riêng code/data/weights.
6. Resource reality: Colab Free ưu tiên,auto CPU/GPU/VRAM,AMP parity,accumulation,checkpoint/resume RNG+optimizer+scheduler,không fixed GPU/session budget; no auto paid jobs.
7. Verification/TDD: test-before-implementation phù hợp project,unit/contract/integration/E2E,meaningful80%core coverage,migrations/OOXML/PDF gates; không tuyên bố pass từ source.
8. Incremental architecture: giữ code có giá trị và adapter boundaries; chốt frontend/DB/queue theo ADR,không reset repository vì proposed target tree.

Governance cần người dùng xác nhận version/date/principles và amendment process; constitution không tự cho phép implementation/train/Drive writes. Audit chỉ đề xuất, không điền ngày ratification giả.

## 6. Trình tự adoption được đề xuất

1. Review audit + Conflict Register (`SPECIFICATION_GAP_ANALYSIS.md`),chốt first feature scope,identity/scorer/source-of-truth và environment/resource budget. Người dùng đã trả lời trong yêu cầu thì không hỏi lại.
2. Khi có yêu cầu cập nhật governance sau audit: `$speckit-constitution` cho bản đầu thực,review placeholders/impact/semver; không sửa toàn bộ docs để khớp example.
3. `$speckit-specify` cho **một** feature nhỏ dựa yêu cầu gốc + evidence; `$speckit-clarify` chỉ high-impact ambiguity; không regenerate product spec.
4. `$speckit-plan` chọn reuse/adapter và evidence/validation; data-model/contracts/reference,quickstart tối thiểu; no full product migration mặc định.
5. `$speckit-checklist` quality requirements,reviewer đánh giá; `$speckit-tasks` tạo local tasks có original WBS/FR/NFR/RQ/TC links và exact files/tests/dependencies.
6. `$speckit-analyze` khi đủ ba artifacts; resolve CRITICAL/HIGH conflicts,zero requirement/task orphans trước code. Kiểm constraint citations và OpenAPI/SQL/IR consistency.
7. **DỪNG tại đây nếu chưa yêu cầu triển khai.** Người dùng xem kết quả,thống nhất kiến trúc/roadmap,và yêu cầu implementation tiếp theo theo boundary đã đặt.
8. Khi implementation được phép: `$speckit-implement` chạy từng vertical slice,review/test thực; `$speckit-converge` sau lần implement đầu để append remaining tasks; tiếp tục implement→verify nếu được phép. Không dùng converge trước implement hoặc để tự refactor scope ngoài feature.
9. Release gates: licensed real checkpoint+full flow; fresh frozen independent test,CI/coverage,security/privacy,performance/restore,known limits; model training là yêu cầu riêng và Colab Free constraints vẫn áp dụng.

## 7. First feature/phase đề xuất

`Research asset provenance + reproducible validation contract` (liên hệ WBS T001–T005 và T012 theo phạm vi chọn): chuẩn hóa evidence manifests,rights/source IDs,scorer protocol crosswalk,strict adapter compatibility,IR negative semantic cases và environment lock. Tách subgoal không training và không đổi recognizer. Deliverable cần review: full manifest có field UNKNOWN rõ,checkpoint/config/vocab hashes,source grouping/holdout policy,metric fixture tests,IR/API/SQL conflict decisions,notebook-source sync evidence.

First acceptance: không ghi đè checkpoint,real hashes/config đủ để reproduce hoặc blocker đúng,history metric giữ nguyên,group leakage check vàscorer fixtures đúng,các contract defects C05–C08 có failing tests rồi fix trong implementation được cho phép. Tiny synthetic model smoke hiện root đã chạy chỉ xác minh load/runtime,không đạt NFR01 và không thay independent real eval. Nếu model/data rights hoặc GT thiếu thì giai đoạn vẫn tiến được ở manifest/contracts nhưng không quảng cáo release đạt>90%.

Không đề xuất làm toàn bộ React workspace đầu tiên,không train thêm để bù thiếu benchmark,không reset Spec Kit. All scripts/hook side effects cần review ngay trước chạy vì installed configuration có thể thay đổi.

## 8. Điều kiện kết thúc adoption planning hiện tại

- Đã xác minh scaffold,placeholder constitution,thiếu feature artifacts và WBS compatibility.
- Đã đọc actual9skills và xác định behaviors ghi/đọc; không thực thi workflow ghi.
- Đã nêu source-of-truth,crosswalk,governance candidate,thứ tự đúng và implementation approval boundary.
- Chưa tạo constitution/specs/feature/tasks,không claim formal Speckit analyze/converge đã pass. Audit reports là evidence planning,không thay quyết định phê duyệt của người dùng.
