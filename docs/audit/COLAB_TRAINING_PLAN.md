# Kế hoạch nghiên cứu trên Google Colab Free và Drive

Ngày: 26/11/2026. **Chỉ là kế hoạch; audit không chạy training/fine-tuning, không cài package, không sửa Drive và không tải dataset/checkpoint từ xa.** Inference smoke dùng hai checkpoint đã có local; xem AI_MODEL_AUDIT.

## Ràng buộc và mục tiêu

Ưu tiên Colab Free cho mọi training sau khi được chủ đề tài cho phép. Tài nguyên GPU, RAM/VRAM, thời gian và quyền truy cập runtime có thể thay đổi; không lập lịch dựa vào GPU T4 luôn sẵn hoặc phiên chạy cố định. Đây là giới hạn được xác nhận từ [Google Colab FAQ](https://research.google.com/colaboratory/faq.html), kiểm tra ngày audit. Không dùng Colab làm dịch vụ inference sản phẩm luôn bật.

Mục tiêu kế tiếp là xác minh model/dataset/evaluation hiện có, **chưa có cơ sở mặc định phải train thêm**. Nếu lỗi E2E chủ yếu ở missed regions/order/table, fine-tune recognizer không giải quyết nguyên nhân. M4d tăng PSNR/SSIM trên validation nhưng LPIPS target không đạt; Stage4 mới không thắng inherited Stage3. Phải giữ cả ứng viên và baseline.

## Drive inventory đã quan sát

Đã dùng plugin Google Drive chỉ đọc metadata/list và hai JSON nhỏ, bắt đầu từ [PBL6](https://drive.google.com/drive/folders/10uxy8sD8VcB_bPgth5E4S8U5oh0sPmTM). Connector trả `source_visibility_status=access_not_verified`; **listing có trả dữ liệu**, nhưng trường này không chứng minh mọi file có thể download hoặc mọi subtree đầy đủ. Không suy diễn ACL hoặc mount filesystem từ ID.

| Đường dẫn quan sát qua listing | Bằng chứng metadata / nội dung đọc | Giới hạn |
|---|---|---|
| PBL6/NAFNet_M4_DocLayNet_Finetune | Có model, source, dataset, plan, notebooks, runs; preflight.json và manifest.sha256 | Không đệ quy toàn Drive |
| model/nafnet_m4_best.pt | 27.326.783 bytes | Không tải/nạp bản remote; hash lấy từ preflight là claim artifact |
| dataset/DocLayNet_HR_LR.zip.part00…part10 | 10 part ×94.371.840 bytes + part10 74.000.229 bytes | Tổng 1.017.718.629 bytes; chưa hash lại bytes remote |
| preflight.json | Đọc được JSON: 1000 train/200 val/200 test; checksum/source bundle manifest | Không chứng minh split theo document hoặc license |
| runs/ | Sweep 1e-5 và 3e-5 seed2026; selected 3e-5 seeds11/22/33; val metrics và selection | Không đồng nghĩa đã có test evaluation |
| runs/validation_selection.json | selection_split=val; candidate seed33; meets_all_targets=false; test_split_used=false | Nội dung ghi nhận, không rerun benchmark |
| PBL6/vietocr_scan | raw, base_models, datasets, dependencies, runs, review, curricula, notebooks, benchmarks | Không đọc nhãn/ảnh người dùng từ xa |
| datasets/ | n2_ocr_lines.zip 152.306.715 bytes; part000/001; ocr_dataset.zip 7.706.859.350 bytes; trained_vietocr, synthetic, data_snapshots và pinned snapshot folders | Không tải ZIP; chưa kiểm nội dung/hashes từ xa |
| runs/ | scan-ft1, scan-ft1-synthetic, scan-ft-synthetic-direct-v1 | Chưa kiểm kết quả từng run |
| benchmarks/ | pbl6-scan-A2DE2FC438E1, scan-ft1-s0-s1-synthetic | Metadata không chứng minh benchmark độc lập |

Các subtree chưa list: trained_vietocr stages, raw, review, curricula, snapshots và từng checkpoint/run con. Không thấy `test-evaluation/` hoặc `ocr-regression/` trong listing NAFNet root đã trả; coi **MISSING trong listing đã quan sát**, không khẳng định không tồn tại ở Drive ngoài scope. JSON selection có ID checkpoint; không dùng ID để download checkpoint trong audit.

Tài nguyên cần bổ sung/xác minh: dataset cards/license records theo revision; manifests group/hash/label; artifact mapping stage1→stage2→stage3→stage4; training state mới nhất, scaler/scheduler/RNG/optimizer; independent test lock; DocLayNet test and paired OCR regression evidence; env lock CPU/GPU. Không đề nghị tạo cấu trúc Drive mới trước khi reconcile inventory hiện tại.

## Đường dẫn tập trung và mount

Notebook hiện có hai kiểu truy cập: Drive API theo folder/file IDs trong NAFNet; mount `/content/drive` và MyDrive/PBL6 trong VietOCR/retrain. MyDrive/PBL6 là giả định từ code, **không suy ra từ folder URL**. Shared folder có thể cần shortcut người dùng tạo trong My Drive; quyền mount và API listing là hai cơ chế khác nhau.

Sau khi được triển khai, một cell cấu hình duy nhất nhận:

| Biến | Trách nhiệm | Điều kiện |
|---|---|---|
| PROJECT_ROOT | Path dự án đã xác minh trong mounted Drive hoặc resolved API workspace | Người dùng chọn/kiểm directory; không hard-code từ ID |
| DATASET_ROOT | Persistent source/snapshot manifests | Raw immutable; quyền rõ |
| CHECKPOINT_ROOT | Persistent run/checkpoint generations | Không trùng baseline directory |
| EXPERIMENT_ROOT | Run ID, frozen config, source hash | Mỗi experiment riêng, không reuse ID khi config khác |
| LOG_ROOT | History và metadata | Không PII/secret; bounded sync |
| OUTPUT_ROOT | Predictions/metrics/report | Tách validation, exploratory test và confirmation test |
| RUNTIME_ROOT | Local ephemeral cache trong /content | Có thể mất hoàn toàn; không là copy duy nhất |

Đây là thiết kế, không phải một config file đã tạo. Kiểm tra path tồn tại/readable/writable và free disk; in đường dẫn tương đối hoặc metadata phù hợp, không in credential. Không thay nhiều hard-coded paths hiện tại trong audit.

## Kế thừa notebook có sẵn

| Workflow | Notebook/module | Kế thừa | Việc cần xác minh trước chạy |
|---|---|---|---|
| NAFNet DocLayNet | notebooks/nafnet_m4_doclaynet/00–03 | Checksum preflight, source bundle, lazy pairs, val sweep, seed selection, separate test/OCR regression | Alias files/part IDs đúng, rights, LR/HR same-size contract, no overwritten checkpoint |
| VietOCR sách | notebooks/vietocr_retrain_VieBookRead/01–03 | Data prep, train, continue from best | Non-commercial gate, pseudo-GT quality, book-level split, exact saved run provenance |
| V17 | notebooks/vietocr_retrain_vi-ocr-rec-v17-dataset/01–02 | Pinned snapshot, validation pack, cross-domain retention | Aggregated source overlap/rights, no pseudo validation accepted as true independent GT |
| ESP32 Stage3/4 | notebooks/vietocr_finetune_esp32_from_v17/00–04 | Hash-bound data package, val-only checkpoint selection, epoch state, long-line comparison | Selected epoch0 is Stage3; widths/decode differ; test crops are correlated variants |
| Scan resume helpers | src/vietocr_scan_store.py / train.py | Commit markers/checksums, signature checks, writer fencing; safe store tests đã chạy | Training fit test bị loại theo boundary; no claim full GPU resume verified |
| SmartDoc | notebooks/smartdoc_workflow.py, src/smartdoc_prepare.py | Safe extraction, unique runs, group split/provenance tests | Actual data presence/license và notebook parity |

`PBL6_Colab_VietOCR_Scan.ipynb` không khớp `make_vietocr_scan_notebook.build()` trong test hiện tại; **không regenerate rồi upload trong audit**. Trước sử dụng phải review diff source-vs-embedded cells, xác định bản canonical và tái kiểm chứng ở phase được duyệt. Một số workflow cũ dùng Colab install cells/legacy weights loader; không chạy cell chỉ vì notebook tồn tại.

## Chuỗi nghiên cứu đề xuất và gates

1. **Inventory và quyền:** version/size/hash, parent checkpoint, source revision, dataset lineage. Thiếu quyền thì research-only/quarantine, không phân phối weights.
2. **Dataset chuẩn:** root-source grouping, near duplicates và derived variants cùng split; manual GT sample và adjudication; khóa holdout trước model selection.
3. **Baseline chưa train:** NAFNet original/M4d với identity/OpenCV; VietOCR selected Stage3; text detection/geometry failure decomposition. Cùng normalization và cùng evaluator. Mọi fallback/missed page được đếm.
4. **Quyết định có train:** chỉ khi validation error analysis chỉ ra bottleneck model và dữ liệu đủ; không chọn LR/width/loss theo independent test đã mở.
5. **Training bounded:** một run GPU mỗi thời điểm, epoch/step checkpoint không overwrite baseline; early stopping trên validation. Không chạy nhiều seed song song trên Free.
6. **Resume rehearsal:** fixture nhỏ, interrupt sau checkpoint và sau commit; khôi phục optimizer/scheduler/scaler/RNG/sampler, so với uninterrupted tolerance được định nghĩa.
7. **Evaluation:** candidate lock, chạy test một lần theo protocol, CI clustered theo source; lưu negative results. Test đã được dùng cho decisions chuyển thành exploratory evidence; muốn confirm cần holdout mới.
8. **Registration/promotion:** model card + license + hashes + strict load + CPU/GPU parity + E2E regression; chủ đề tài phê duyệt. Không auto-promote chỉ dựa PSNR.

## CPU/GPU và ngân sách tài nguyên

- CPU: inventory/hash/schema, data/GT review, split/duplicate graph, metric fixtures, limited inference and export tests. Khi Free không cấp GPU, ưu tiên việc này; không chuyển sang paid GPU mặc định.
- GPU: baseline throughput/profile hoặc fine-tune đã duyệt. Ghi device name, torch/CUDA/cuDNN, peak VRAM, batch, shape, seed; không dùng GPU đã thấy trong log cũ làm guarantee.
- AMP: chỉ bật khi CUDA + dtype support thật; CPU dùng fp32. Đo fp32/AMP parity, nhất là dấu tiếng Việt. bf16 config cũ cần hardware/API validation, không assume mọi GPU hỗ trợ.
- Batch/shape: bắt đầu smoke nhỏ; tăng đến ngân sách đo được. OCR bucket theo width, cap chiều dài rõ ràng. NAFNet crop128/width32 là giá trị run hiện có, không hứa batch8 phù hợp mọi Free GPU.
- Gradient accumulation: chỉ thêm khi cần batch effective; scaler, loss scaling, optimizer/scheduler step và resume offset phải nhất quán. Clip gradients có threshold ghi config; không tự thay loss hay architecture.
- OOM: ghi thất bại, release batch references, giảm batch/resolution/tile theo kế hoạch; thay đổi input contract có thể ảnh hưởng metric nên log thành profile/run mới. Không silently skip hard samples. Nếu không đủ tài nguyên, stop và persist checkpoint.
- Tiling NAFNet: có global channel pooling; tile output có thể khác full-page. Đo parity/seams/CER; không thay full-page evaluation bằng tiles rồi so trực tiếp metric cũ.
- Stage data cần thiết vào `/content` để giảm Drive I/O, có checksum và free-disk preflight. Không RAM-load toàn bộ ZIP 7,7 GB; streaming/shards/lazy decode. Copy source subset chỉ khi được phép.

## Checkpoint và resume contract

Checkpoint generation mới gồm model/state_dict, arch/config/vocab hash, optimizer, scheduler, scaler, Python/NumPy/Torch CPU/CUDA RNG, epoch/global_step, sampler/batch offset, early-stop counter, best metric/path, dataset/source revision, parent checkpoint hash. Bản lightweight inference export tách khỏi training state. Không cho checkpoint “best” mất provenance khi metric epoch0 thực chất inherited model.

Ghi vào temp file trên cùng persistent destination → flush/close → hash/size → publish generation/commit marker → cập nhật pointer. Drive mount/API semantics cần thử thực tế, không coi rename là transaction phân tán. Không cleanup checkpoint local trước khi metadata/bytes hoặc download-readback cần thiết xác minh upload. Hai runtime không cùng write run; fencing helper hiện có là tài sản cần kiểm chứng trên Drive.

History append-only JSONL/CSV và snapshot config có version. Lưu validation per-epoch và failed runs; best chỉ chọn val; scheduler/optimizer không reset khi resume trừ khi intentionally new experiment được ghi rõ. NAFNet config cũ có stringified paths: cần manifest typed và run signature trong phase tiếp theo. State mới nhất local còn thiếu ở vài run; không thể hứa exact resume từ inference-only `best.pt`.

## Experiment tracking tối thiểu

Git lưu source, notebook/config templates, manifest schema, protocol, small metric summaries và decision records. Drive lưu ảnh/nhãn có quyền, dataset snapshots, checkpoints, predictions/logs lớn; không lưu token. Run ID liên kết commit + dirty patch hash nếu dùng code chưa commit, source bundle SHA, model SHA, dataset version/split hash, normalization version, seeds, env/hardware, timing scope và exclusions. Dirty HEAD hiện tại không tái tạo toàn bộ code bằng commit hash đơn lẻ.

Không cần MLflow/DVC server cho bước đầu. Chỉ xem xét khi JSON/CSV không đủ truy xuất; cloud tracking không mặc định. `configs/eval_runs.template.csv` hiện lệch 23 header/22 cell nên phải sửa ở phase được phép trước dùng làm source of truth.

## Điều kiện kết thúc và giới hạn audit

Đã đọc code/notebook, config và outputs lưu; đã quan sát Drive một phần; đã smoke CPU nhỏ. Chưa mount Colab, chưa xác minh RAM/GPU hiện tại, chưa thử actual Drive checkpoint recovery, chưa benchmark full-page hoặc chạy independent test mới. Training plan khả thi theo từng gate nhưng thời gian GPU chờ là **không xác định**. Các thay đổi notebook, path centralization, checkpoint protocol và training đều cần yêu cầu triển khai tiếp theo; báo cáo không cấp quyền tự chạy.
