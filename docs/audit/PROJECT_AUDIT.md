# PROJECT_AUDIT — Hiện trạng repository và phần mềm

Ngày kiểm tra: 26/11/2026. Phạm vi: audit và lập kế hoạch; không triển khai feature, sửa source, cài dependency, chạy training, khởi động server hoặc thay đổi Git/Drive. Hai kiểm tra suy luận nhỏ dùng checkpoint local tin cậy, hash và strict state-dict; NAFNet được nạp riêng bằng weights_only=True, không gọi loader deserialize rộng của source.

## 1. Executive Summary

Repository chứa một hệ thống nghiên cứu nâng chất lượng ảnh và OCR có tài sản thật, kèm web demo FastAPI chạy tại máy. Đường xử lý hiện tại là ảnh đơn → nắn hình học tùy chọn → phương pháp nâng ảnh do người dùng chọn → phát hiện dòng bằng OpenCV → VietOCR fine-tune → phân tích bố cục gần đúng → DOCX. Chức năng này có source đáng kế thừa; chưa phải hệ thống workspace, Document IR, job bền vững và API sản phẩm trong bộ đặc tả mới.

Đã xác minh đường demo cổ điển qua ASGI trong tiến trình, không mở cổng mạng: trang chủ, options, nâng ảnh tổng hợp, và ba nhánh lỗi trả mã phù hợp. NAFNet được kiểm tra với ảnh tổng hợp 32×64 và VietOCR với crop trắng 128×32; cả hai nạp strict và trả output hợp lệ. Chưa chạy UVDoc/Paddle hoặc đánh giá page OCR end-to-end trong đợt audit. Vì vậy smoke `VERIFIED` chỉ xác minh khả năng thực thi trên fixture nhỏ, không chứng minh chất lượng mô hình hay toàn bộ flow.

Rủi ro chính trước triển khai sản phẩm: xử lý nặng chặn event loop, session toàn cục không có chủ sở hữu, thiếu giới hạn pixel sau giải mã, không có DB/queue, thiếu dependency xuất DOCX, thiếu trọng số/môi trường cho các nhánh bổ sung, và drift notebook so với builder. Nhánh `code/` có nhiều nghiên cứu layout/table/reading-order hữu ích nhưng đang untracked và dùng đường dẫn cũ; không nên xóa hoặc tự động chọn nhánh này làm runtime chính.

## 2. Project Context và nguồn bằng chứng

Mục tiêu nghiên cứu mới rộng hơn phạm vi README cũ. README:1–9 mô tả đề tài nâng ảnh, trong khi `docs/requirements/PRODUCT_SPECIFICATION.md` và các tài liệu dưới `docs/requirements/docs/` là nguồn yêu cầu sản phẩm; không được dùng README để thu hẹp yêu cầu mới. Chi tiết requirement IDs và xung đột được quản lý trong `SPECIFICATION_GAP_ANALYSIS.md`.

Báo cáo này dựa trên đọc source, tìm kiếm file, lịch sử Git chỉ đọc, kiểm tra đường dẫn, metadata môi trường và kết quả kiểm tra an toàn do tác vụ audit chính thực hiện. Những phát hiện thuật toán/bảo mật ghi rõ là phân tích tĩnh; chưa thực hiện pentest, benchmark tải hoặc khai thác mạng. Không sao chép secret vào báo cáo.

HEAD quan sát: branch `main`, commit `09fb2594`. Workspace đã có thay đổi trước audit; `git status --short -- code` trả `?? code/`. Các thay đổi có sẵn phải được giữ nguyên; audit không commit, reset, clean, checkout hay chuyển file. Chỉ tạo tài liệu audit mới, dùng chế độ tạo độc quyền để tránh ghi đè báo cáo cũ.

## 3. Repository Structure

| Vị trí | Vai trò quan sát được | Lưu ý |
|---|---|---|
| `src/` | Runtime demo, model adapter, xử lý ảnh, data preparation, training/evaluation scripts | README:42 xác định đây là code đang dùng; nhiều script import trực tiếp bằng `sys.path` |
| `code/` | Nhánh nghiên cứu N1–N10: detector Paddle, table fusion, TEDS, XY-cut, DOCX/HTML, demo camera | Hiện untracked; giữ nguyên làm nguồn đối chiếu, chưa thay thế `src/` |
| `tests/` | Unittest cho dữ liệu, checkpoint, notebook, resume/evaluation | Không có suite API/layout/dewarp/export chuyên dụng |
| `notebooks/` | Notebook và builder Colab, workflow, gói code | Có test riêng `notebooks/test_smartdoc_workflow.py` |
| `models/`, `checkpoints/` | Trọng số và cấu hình nghiên cứu | Chỉ nạp an toàn hai artifact local cho tiny smoke; không tải/xóa/thay thế |
| `data/`, `dataset/` | Dữ liệu và artifact xử lý | Chi tiết trong DATASET_AUDIT |
| `reports/`, `results/`, `outputs/`, `logs/` | Kết quả, hình và log nghiên cứu | Không xem tên file là bằng chứng chất lượng |
| `text-recognize/` | Tài sản OCR/benchmark liên quan | Không đồng nhất với API demo |
| `docs/requirements/` | Bộ đặc tả, contract, sơ đồ và template | Contract chưa được runtime tiêu thụ |
| `.specify/` | Spec Kit đã tồn tại | Không khởi tạo lại; xem SPEC_KIT_ADOPTION_PLAN |
| `.agents/skills/` | Skills cho workflow | Đọc nội dung trước sử dụng, không cài thêm |
| `.venv/` | Môi trường local thực tế | Khác tên `.venv-ocr/` và `.venv-paddle/` trong code cũ |

README:73–75 còn nêu `third_party/UVDoc/`, `hardware/`, `archive/ocr_topic/`; các thư mục này không tồn tại trong workspace đã kiểm tra. README:121–122 trỏ manifest/script hoàn tác cũng không được tìm thấy. Đây là tài liệu/asset thiếu tại local, không phải giấy phép xóa hoặc phục dựng tự động.

## 4. Technology Stack Inventory

| Lớp | Thực tế trong source | Môi trường audit/khả dụng |
|---|---|---|
| Ngôn ngữ/runtime | Python và một file HTML/CSS/JS | Python 3.12.14 |
| Backend | FastAPI; `src/demo_app.py:20`, `:60`; Uvicorn `:255–256` | FastAPI 0.163.1; import FastAPI/Uvicorn thành công |
| Frontend | Vanilla HTML/CSS/JavaScript, SVG overlay, Fetch API, clipboard/localStorage | `src/demo_page.html:1–308`; không có package.json/framework frontend |
| Ảnh/CV | OpenCV, NumPy, Pillow | OpenCV 5.1; NumPy 2.5.5; import cv2/numpy/PIL thành công |
| Deep Learning | PyTorch, torchvision; VietOCR | torch 2.15.0+cpu; torchvision 0.29.2; vietocr 0.3.13; CUDA không khả dụng |
| Bố cục/bảng tùy chọn | PaddleX PP-DocLayout-M + SLANet_plus, subprocess riêng | Paddle/PaddleX và `.venv-paddle` thiếu |
| OCR so sánh tùy chọn | PP-OCRv4/SVTR_LCNet M3 trong worker | Nhánh chưa sẵn sàng, không dùng làm fallback VietOCR |
| DOCX | python-docx, OpenXML thông qua API thư viện | python-docx thiếu trong môi trường audit |
| PDF | pypdfium2 dùng đọc/render PDF và tạo GT | Không thấy PDF exporter tài liệu số hóa |
| Thử nghiệm bổ sung | rapidfuzz, lpips, matplotlib; legacy apted/lxml | Không được xem là đủ chỉ từ requirements hiện có |
| Test | Python unittest | pytest, coverage và httpx thiếu; không cài trong audit |
| DB/jobs | Dict trong RAM, file local | Không có ORM, migration, DB service hay durable queue trong app |

`requirements.txt:3–14` khai báo torch/numpy/opencv/lpips/fastapi/uvicorn/pypdfium2/vietocr/torchvision/setuptools; phần lớn không pin chính xác. python-docx, Paddle/PaddleX, các dependency nghiên cứu khác không được mô tả đầy đủ. Không có lockfile dependency ứng dụng. `skills-lock.json` là artifact skills, không thay thế environment lock. Cả `opencv_python` và `opencv_python_headless` có metadata tại local; cần tái lập môi trường và xác định một biến thể phù hợp khi bước implementation được phép, chưa gỡ/cài trong audit.

Không tìm thấy Dockerfile, Compose, `.github` CI, pyproject hay package.json trong application tree. SQL/OpenAPI trong `docs/requirements/contracts/` là đặc tả, chưa phải DB/API đang vận hành. Không có bằng chứng một deployment production đã được tạo từ repository hiện tại.

## 5. Module Inventory và khả năng kế thừa

Trạng thái trong bảng đánh giá source và phụ thuộc; kết quả chạy thực tế được tách tại mục 8.

| Module | Trách nhiệm và bằng chứng | Trạng thái/kế thừa |
|---|---|---|
| `src/paths.py:8–30` | Đường dẫn dữ liệu/model/report mặc định tập trung | IMPLEMENTED; giữ, bổ sung cấu hình deployment khi được phép |
| `src/demo_app.py:60–260` | API demo, cache model, session, enhancement/OCR/layout/export | PARTIAL so với API sản phẩm; tái dùng handlers/processing logic sau khi tách boundary |
| `src/demo_page.html:109–155`, `:163–305` | Upload/drop/paste, options, so ảnh, OCR overlay/copy, layout/DOCX | IMPLEMENTED demo; chưa có workspace chỉnh sửa |
| `src/enhance.py:16–76` | White balance, illumination flatten, NLM, CLAHE, sharpening | IMPLEMENTED; baseline cổ điển và smoke đã VERIFIED |
| `src/restore_model.py:136–141`, `:165–208` | Model loader, tensor/image restoration, tiling tùy chọn | IMPLEMENTED; selected NAFNet tiny forward VERIFIED; loader hiện tại chưa được dùng trong audit |
| `src/dewarp.py:60–119` | Quadrilateral detection, homography, UVDoc, auto crop trước UVDoc | PARTIAL; corners có source, UVDoc BLOCKED do thiếu trọng số |
| `src/uvdoc_model.py:1` | Kiến trúc UVDocnet được ghi nguồn và MIT | IMPLEMENTED source; không thay thế VietOCR/NAFNet, chưa xác minh suy luận |
| `src/ocr_pipeline.py:99–197`, `:279–325` | Detection dòng heuristic, chunking, recognition, deskew | IMPLEMENTED; detection khác recognition; chưa có page CER audit mới |
| `src/deployed_vietocr.py:17–65` | Adapter checkpoint Stage4, SHA-256, cấu hình Stage3, bucket width, decode | VERIFIED tiny white-crop inference; ưu tiên giữ; không tự tải/fallback base model |
| `src/ppocr_worker.py:44–93` | PP-OCRv4 recognizer JSON-lines worker | BLOCKED local; chỉ đối chứng tùy chọn, không thay tài sản VietOCR |
| `src/ppocr_run.py`, `src/ppocr_chunk.py` | Suy luận/chia crop OCR Paddle cho nghiên cứu | IMPLEMENTED script; thiếu Paddle local |
| `src/layout_doc.py:29–64`, `:357–616` | Row/Block nội bộ, ruled tables, figures, paragraph/heading/list/columns, DOCX | PARTIAL reconstruction; không phải Document IR contract |
| `src/layout_worker.py:23–49` | PaddleX layout + SLANet table cells/tokens | BLOCKED thiếu môi trường/model; output tokens chưa được tận dụng đầy đủ |
| `src/n1_align.py`, `src/n2_build_data.py`, `src/prep_realdae.py`, `src/degrade.py` | Căn chỉnh nguồn/PDF, tạo cặp/crop/GT, chuẩn hóa và suy biến | IMPLEMENTED research data pipeline; kế thừa kiểm soát provenance/split |
| `src/smartdoc_prepare.py` | Chuẩn bị SmartDoc và split/validation | IMPLEMENTED; có unittest, chi tiết DATASET_AUDIT |
| `src/train_restore.py` | Train/resume checkpoint enhancement | IMPLEMENTED; không chạy training trong audit |
| `src/vietocr_scan_inputs.py`, `src/vietocr_scan_data.py`, `src/vietocr_scan_synthetic.py` | Snapshot nguồn, crop/nhãn và synthetic data | IMPLEMENTED; chi tiết AI_MODEL_AUDIT/DATASET_AUDIT |
| `src/vietocr_scan_train.py`, `src/vietocr_scan_store.py`, `src/vietocr_scan_run.py` | Training/resume/store/run reproducibility | IMPLEMENTED; chỉ kiểm tra an toàn được cho phép, không train |
| `src/vietocr_scan_eval.py`, `src/n2_eval.py` | CER/WER, normalization/review và thống kê đánh giá | IMPLEMENTED; chưa tương đương full page pipeline benchmark |
| `src/eval_sets.py`, `src/restore_eval.py`, `src/eval_dewarp.py`, `src/eval_docunet.py` | Enhancement/dewarp image metrics và crop evaluation | IMPLEMENTED scripts; artifact và hạn chế xem AI_MODEL_AUDIT |
| `src/run_gcdrnet.py` | Runner đối chứng GCDRNet | IMPLEMENTED script; không thay core model |
| `src/score_ppocr.py`, `src/score_ppocr_chunk.py`, `src/score_ppocr_vs_vietocr.py` | Chấm điểm và đối chiếu OCR Paddle/VietOCR | IMPLEMENTED research scripts |
| `src/report_docx.py:350–352` | Chuyển Markdown báo cáo sang DOCX | Công cụ viết báo cáo; không nhầm với reconstruction ảnh tài liệu |
| `src/fig_pipeline.py:19–39` | Sinh hình pipeline báo cáo | Công cụ tài liệu; có ghi file ngay khi thực thi, audit chỉ đọc |
| `code/n7_table_gt.py`, `code/n7_paddle.py`, `code/n7_celldet.py`, `code/n7_eval.py` | GT bảng, table structure/cell detection/fusion và evaluation | Nguồn tái sử dụng có giá trị; phụ thuộc/path cũ, UNVERIFIED |
| `code/table_recog.py:213–340`, `code/teds.py:55–60` | Classical table segmentation, cell OCR, TEDS | Kế thừa có chọn lọc sau characterization tests và license review |
| `code/n8_pipeline.py:68–87`, `:223–334` | XY-cut, assembly, DOCX merged cells, HTML, evaluation | Hữu ích hơn nhánh mới ở merged cells/reading order; chưa được nối với runtime chính |
| `code/n8_colab.py` | Tính layout/table artifacts trên Colab | Script nghiên cứu, chưa coi là deployment đã xác minh |
| `code/n9_demo.py:149–233`, `:354–405`; `code/n9_paddle_worker.py:27–105` | Demo hướng camera, orientation/detection/layout/table đa mô hình, DOCX/HTML | PARTIAL/UNVERIFIED; defaults/assets cũ thiếu, có release security gates |
| `code/n10_analysis.py`, `code/n10_docx.py`, `code/n10_figures.py`, `code/run_seeds3.py`, `code/finetune_vietocr.py` | Analysis/report/train experiments cũ | Giữ làm provenance; không tự chạy hoặc xóa |

Các file trùng tên giữa hai cây được so SHA-256: `enhance.py`, `ppocr_run.py`, `ppocr_chunk.py` giống nhau; `n1_align.py`, `n2_build_data.py`, `n2_eval.py`, `restore_eval.py`, `restore_model.py`, `train_restore.py` khác nhau. Do đó không được coi `code/` chỉ là bản sao bỏ đi hoặc đồng bộ bằng cách ghi đè hàng loạt. README:42 là bằng chứng nhánh `src/` đang được công bố; `code/` là nguồn nghiên cứu cần rà soát và thích nghi từng phần.

## 6. AS-IS Architecture và input/output contracts

### 6.1. Luồng đang có

```mermaid
flowchart LR
    UI[Vanilla HTML/CSS/JS] --> API[FastAPI demo_app]
    API --> Decode[Decode ảnh và resize]
    Decode --> Geo[OpenCV corners hoặc UVDoc tùy chọn]
    Geo --> Enh[Classic hoặc checkpoint enhancement]
    Enh --> Det[Deskew và heuristic line detection]
    Det --> Rec[VietOCR fine-tune]
    Rec --> RAM[8 session trong RAM]
    RAM --> Lay[Heuristic layout hoặc Paddle subprocess]
    Lay --> Word[python-docx]
```

PP recognizer là lựa chọn rõ ràng trong menu `src/ocr_pipeline.py:19–29`; không tự fallback khi VietOCR lỗi. Layout có fallback về hình học nếu optional model không sẵn sàng hoặc lỗi (`src/layout_doc.py:316–337`, `:357–381`). Đây là hành vi thật cần hiển thị provenance/error, không phải một mô hình layout đã được xác minh.

### 6.2. API thực tế

| Route | Input hiện tại | Output/hành vi |
|---|---|---|
| `GET /` | Không | HTML local `demo_page.html`; `demo_app.py:86–88` |
| `GET /api/options` | Không | device/methods/dewarp/engines/samples; readiness phần lớn kiểm tra file; `:91–99` |
| `GET /api/sample/{key}` | Key trong whitelist | FileResponse hoặc 404; `:102–106` |
| `POST /api/enhance` | Toàn bộ bytes ảnh trong body; query method/long_side/dewarp | JSON ảnh PNG data URL trước/sau, timing/device/kích thước; `:153–166` |
| `POST /api/ocr` | Bytes ảnh; method/long_side/dewarp/engine/compare | Ảnh đã deskew, w/h, lines, text, job id, tùy chọn raw comparison; `:211–242` |
| `POST /api/layout` | Query job và model int | Block type/box/text rút gọn/column, columns, model_used, timing; `:194–198` |
| `GET /api/docx` | Query job/model/font whitelist | Bytes DOCX; `:201–208` |

Đây là API demo đồng bộ ở cấp tác vụ, không phải job contract versioned đã đặc tả. Không có request/response schema Pydantic riêng, API envelope chuẩn hóa, upload multipart nhiều trang, idempotency, job lifecycle, polling progress, cancel/retry hay durable error/result record. FastAPI tự sinh OpenAPI không có nghĩa khớp `docs/requirements/contracts/openapi.yaml`.

### 6.3. Contract xử lý ảnh, OCR và layout

- `enhance_1a` và `restore_image` nhận/trả NumPy BGR uint8 H×W×3 (`src/enhance.py:9`, `src/restore_model.py:203–208`). `restore_tensor` có tiling, nhưng demo gọi `restore_image` mà không truyền tile (`demo_app.py:149`); không thể mặc định demo đã có giới hạn RAM theo tile.
- Decode nhận ảnh từ bytes, báo lỗi rỗng/25 MB/decode thất bại (`demo_app.py:112–120`). Chưa kiểm tra min/max pixel, tỷ lệ khung hoặc số trang. PDF upload chưa hỗ trợ.
- `dewarp_corners` trả `(image, found)`, không trả homography; UVDoc chỉ trả image (`dewarp.py:42–52`, `:87–96`). Thiếu transform provenance từ source sang working/page coordinates để tích hợp IR.
- `read_page` trả ảnh sau deskew và danh sách `{"box": [x0,y0,x1,y1], "text": str}` theo hệ tọa độ ảnh trả về (`ocr_pipeline.py:311–325`). Chưa có polygon, confidence, stable IDs, source/model revision hoặc flags cần review. Các dòng chỉ có ký hiệu bị lọc tại `:324`.
- `detect_lines` dùng threshold/projection/morphology; không phải detector học sâu. `boxes.sort` tại `ocr_pipeline.py:196` ưu tiên hàng rồi x; thứ tự đọc nhiều cột chưa tương đương reading-order engine.
- Layout nội bộ dùng dataclass chứa NumPy và các thuộc tính gán thêm (`layout_doc.py:29–64`, `:403–460`); không phải JSON Document IR được schema validate.
- DOCX dựng A4 mặc định, font whitelist, heuristic cỡ chữ/lề/cột (`layout_doc.py:22`, `:357`, `:473–616`). Table grid được xuất editable; độ trung thực và chất lượng cần đánh giá riêng. Không có PDF export.

### 6.4. Nguồn frontend

Frontend hiện tại là file được Git quản lý, không phải trang từ framework bên ngoài hay file đặc tả UI đã chạy được. `git log --follow -- src/demo_page.html` cho hai commit `f251bba8` (17/11/2026) và `09fb2594` (18/11/2026). `demo_app.index` đọc chính file này từ disk. Không tìm thấy package.json/build pipeline hoặc module React/Next/Vue trong runtime; không suy luận một stack frontend mới từ sơ đồ/đặc tả.

Upload/drop/paste ở `demo_page.html:177–193`; biểu diễn OCR là danh sách chỉ đọc (`:237–251`) và nút copy (`:272–273`); layout overlay và DOCX link ở `:252–267`. Chưa có editor OCR/IR, lưu chỉnh sửa, batch/multi-page/history, webcam `getUserMedia`, scanner interface hay evaluation dashboard. Người dùng có thể upload ảnh scanner/camera có sẵn, khác với acquisition integration trực tiếp.

## 7. Implementation Status, vấn đề và technical debt

### 7.1. Trạng thái chức năng

| Thành phần | Trạng thái | Bằng chứng/giới hạn |
|---|---|---|
| Trang demo, options, validation lỗi cơ bản | VERIFIED trong kiểm tra ASGI giới hạn | Xem mục 8; không bao gồm mọi lựa chọn UI |
| Enhancement cổ điển ảnh đơn | VERIFIED với ảnh tổng hợp | `demo_app.py:146–147`; một smoke không chứng minh metric nghiên cứu |
| NAFNet local integration | VERIFIED tiny selected-model forward / PARTIAL end-to-end | 6.816.611 tham số, synthetic32×64 trả ảnh uint8 hữu hạn cùng kích thước; full API route chưa chạy |
| VietOCR local integration | VERIFIED tiny adapter inference / PARTIAL end-to-end | 37.650.217 tham số; crop trắng128×32 trả1 string; không phải bằng chứng OCR chính xác |
| UVDoc learned dewarp | BLOCKED local | Thiếu `models/dewarp/uvdoc_best_model.pkl` |
| OCR-M3 Paddle | BLOCKED local | `.venv-paddle`, PaddleOCR source/weights prerequisites thiếu |
| Learned layout/table runtime | BLOCKED local | Môi trường/trọng số PP-DocLayout-M và SLANet_plus thiếu |
| Heuristic layout và DOCX source | PARTIAL / DOCX BLOCKED dependency | Có thuật toán, nhưng python-docx local thiếu; chưa export smoke |
| Adaptive enhancement/quality gate | MISSING trong demo | Người dùng chọn method; auto chỉ là geometry |
| Review/edit, Document IR và PDF | MISSING runtime sản phẩm | Read-only UI; dataclass nội bộ; không exporter PDF |
| DB/durable job/storage/API sản phẩm | MISSING | In-memory dict không thay thế DB/queue/schema |
| Benchmark nghiên cứu | IMPLEMENTED scripts/artifacts | Kết luận chất lượng và split xem báo cáo AI/Dataset |
| CI/container/reproducible deployment | MISSING | Chỉ requirements và Uvicorn demo |

### 7.2. Findings tĩnh cần ưu tiên

| ID / mức | Finding và tác động thực tế | Evidence | Đề xuất, chưa thực hiện |
|---|---|---|---|
| CODE-01 / High | Async route chạy enhancement/OCR/model forward đồng bộ sau đọc body; một OCR dài giữ event loop, ảnh hưởng mọi request cùng worker | `demo_app.py:153–166`, `:211–242`; frontend tự cảnh báo 1–3 phút ở `demo_page.html:222` | Đưa compute sang worker/job boundary có giới hạn đồng thời; giữ adapter mô hình hiện có |
| CODE-02 / High | Session chỉ giữ 8 phiên toàn server, evict theo thứ tự thêm; restart/multiple workers làm mất hoặc không tìm thấy kết quả | `demo_app.py:169–178`, `:181–191` | Durable metadata/result, ownership, TTL/cleanup có kiểm thử; chưa cần microservices |
| CODE-03 / High | Layout table model phát tokens có rowspan/colspan nhưng wrapper chỉ cluster biên và dựng lưới đầy; merged cells bị mất | `layout_worker.py:48`; `layout_doc.py:340–350`, `:385–405`, `:534–549` | Tái dùng parse_grid/merged export từ legacy sau test, ánh xạ vào IR, không bỏ tài sản bảng cũ |
| CODE-04 / Medium | Trang không có text OCR trả layout rỗng trước khi xử lý figure/model regions; figure-only page bị bỏ | `layout_doc.py:366–370` trước `:373–381` | Characterization test cho trang hình/biểu đồ và xử lý regions độc lập text |
| CODE-05 / Medium | `run_model` nuốt mọi exception rồi trả None; model lỗi thành geometric fallback, thiếu reason/error record | `layout_doc.py:316–337`; API chỉ `model_used` ở `demo_app.py:198` | Giữ fallback minh bạch nhưng trả provenance, reason và log riêng; không báo learned inference thành công |
| CODE-06 / Medium | Readiness của VietOCR luôn True, dù adapter có thể thiếu artifact/hash mismatch/dependency; method readiness chỉ exists | `ocr_pipeline.py:28–29`; `demo_app.py:95–98`; `deployed_vietocr.py:26–40` | Preflight artifact/dependency/capability cụ thể, phân biệt ready với verified |
| CODE-07 / Medium | Auto geometry bỏ thông tin cropped và vẫn trả page_found=None | `demo_app.py:137–143`; `dewarp.py:99–107` | Bảo toàn transform và kết quả detection khi thiết kế contract adapter |
| CODE-08 / Medium | Reading order row-major và table/figure sort theo y không đồng nhất thứ tự cột; chưa có evaluation thứ tự đọc | `ocr_pipeline.py:196`; `layout_doc.py:436–459` | Characterization nhiều cột và tái đánh giá XY-cut `code/n8_pipeline.py:68–87` |
| CODE-09 / Medium | Thiếu dependency export/optional runtimes, path Windows cố định, README command sai với env hiện tại | `requirements.txt:3–14`; `ocr_pipeline.py:23–25`; `layout_doc.py:312–313`; `README.md:89` | Lập environment profiles CPU/Colab và artifact manifest trước tích hợp |
| CODE-10 / Medium | Notebook được lưu không khớp builder hiện tại; Colab có thể chạy source cũ | `tests/test_vietocr_scan_notebook.py:15–31`; test FAIL đã quan sát | Xác định phiên bản chuẩn, rebuild/diff/review ở phase sau; không sửa trong audit |
| CODE-11 / Low | long_side của enhance không có ràng buộc tối thiểu; resize có thể tạo một chiều 0 với yêu cầu cực nhỏ/tỷ lệ lớn | `demo_app.py:73–78`, `:132–135`, `:154` | Schema bounds và dimension guard; cần negative test, chưa chạy reproducer |

## 8. Existing System Verification

Các kết quả dưới đây do audit chính chạy bằng môi trường local; không train, không server/network và không cài dependency. Nạp model chỉ cho hai tiny smoke an toàn bên dưới; không chạy pipeline tải model tự động.

| Kiểm tra | Kết quả | Phạm vi kết luận |
|---|---|---|
| AST source | 76 file, 0 lỗi cú pháp | Parse thành công; không chứng minh import/logic mọi module |
| Import thư viện và demo_app | torch/cv2/numpy/fastapi/uvicorn/PIL/yaml và demo_app thành công | CPU environment usable, CUDA không có; không xác minh inference |
| Unittest an toàn chọn lọc | 33 test: 32 PASS, 1 FAIL | 30 test trong nhóm chính =29 pass/1 fail; workflow3 pass. Không phải toàn bộ suite |
| Test fail | `NotebookTest.test_uploaded_notebook_contains_compilable_current_sources` | Notebook JSON không khớp builder; lỗi không được sửa trong audit |
| Training-related test modules | Không chạy `test_train_restore_checkpoints.py` và `test_vietocr_scan_train.py` | Chủ động loại vì có thể train/tối ưu, nằm ngoài boundary audit |
| Coverage | UNVERIFIED | Không có coverage package/report đo mới; không tuyên bố đạt 80% |
| Selected NAFNet tiny smoke | PASS, CPU khoảng0,281 giây | SHA-256 khớp selected f29d…; weights_only=True và strict all keys; 6.816.611 tham số; ảnh tổng hợp32×64 → cùng kích thước, uint8 hữu hạn |
| DeployedVietOCR tiny smoke | PASS, CPU khoảng9,076 giây | SHA-256 khớp69f688…; strict state-dict; 37.650.217 tham số; crop trắng128×32 →1 string dài3; không dùng làm metric chất lượng |

Sáu kiểm tra ASGI được tính riêng, không cộng lẫn vào 33 unittest:

1. `GET /`: 200, 20.082 bytes HTML.
2. `GET /api/options`: 200; m4d/m4/classic ready, m2/m4l không ready, PP false, samples rỗng.
3. `POST /api/enhance?method=classic&dewarp=none&long_side=128`: ảnh PNG tổng hợp 96×160 → 200, ảnh 128×77, CPU, PNG data URL hợp lệ.
4. Bytes không phải ảnh: 400.
5. Method không hỗ trợ: 400.
6. Sample không tồn tại: 404.

Môi trường không có httpx, nên dùng ASGI call trong tiến trình; không xem đây là browser E2E. Chưa test DOCX thực tế vì thiếu python-docx, chưa test PDF vì chưa có exporter, chưa stress/rate-limit/auth/session isolation, chưa đo end-to-end CER/layout/table/fidelity. 43 test methods được thấy trong `tests/` và workflow test; đợt audit chỉ chạy subset an toàn 33 test nêu trên. Test hiện có tích cực ở corruption/resume/path escape/data leakage guards (`test_vietocr_scan_store.py:29–119`, `test_smartdoc_prepare.py:43–80`, `notebooks/test_smartdoc_workflow.py:18–29`); chưa có API/layout/dewarp/DOCX suite chuyên dụng.

## 9. Security Review và release gates

Đây là static review trong vai trò security reviewer của audit, không phải chứng nhận hệ thống an toàn. Chưa phát hiện/ghi lại secret qua phần source được đọc; chưa thực hiện secret scan toàn repository. Không có source fix nào được phép trong nhiệm vụ này.

| ID / scope / mức | Bằng chứng và điều kiện ảnh hưởng | Release gate đề xuất |
|---|---|---|
| SEC-01 / runtime hiện tại / High | `demo_app.py:169–208`: mọi phiên nằm trong dict dùng chung, các route layout/docx tra job id trực tiếp, không kiểm tra user/owner. Job id chỉ là 10 hex UUID (`:174`), không phải auth. Bất kỳ client truy cập server và có id đều đọc/xuất kết quả | Xác định mô hình single-user hoặc multi-user; nếu có người dùng khác phải kiểm soát ownership server-side, token/session và không coi id là quyền truy cập |
| SEC-02 / runtime hiện tại / High | Bytes được nhận hết vào RAM trước khi `_decode` kiểm tra 25MB (`:156`, `:220`, `:112–120`); sau đó imdecode trước resize, không có giới hạn decoded pixels. Các route compute không có rate/concurrency controls | Giới hạn body khi stream/reverse proxy, pixel/dimension validation trước xử lý, budget/timeouts/concurrency theo tài nguyên CPU |
| SEC-03 / legacy khi bật serve / High | `code/n9_demo.py:394–402`: query host được đưa thẳng vào requests.get HTTP, không allowlist/IP policy; redirect mặc định vẫn bật. Có thể server-side request vào địa chỉ do caller chọn | Không expose route này trước khi có allowlist camera/network policy, disable/validate redirects và bounded response. Chưa kiểm thử khai thác |
| SEC-04 / legacy khi bật serve / High | `code/n9_demo.py:361` public-mount toàn bộ jobs directory; `:185–186` lưu input.jpg cùng output/results/figures; không ownership/retention | Không mount nguyên artifact root; download qua authorization, retention/deletion, tách private input khỏi public output |
| SEC-05 / trusted local artifacts / Medium | `src/restore_model.py:138` và `code/n9_demo.py:168` dùng torch.load weights_only=False. Checkpoint không đến từ upload route, nên đây là supply-chain/local trust boundary, không phải remote upload RCE đã chứng minh | Chỉ dùng artifact được tin cậy/hash, kiểm tra nhu cầu deserialize không an toàn trước deployment; giữ nguyên trọng số trong audit |
| SEC-06 / runtime hiện tại / Medium | PP client chờ stdout không timeout, bỏ stderr (`ocr_pipeline.py:246–274`); layout fallback nuốt lỗi (`layout_doc.py:332–336`) | Worker timeout/health/structured failure và log không lộ nội dung tài liệu; không biến lỗi thành thành công thiếu provenance |

Các điểm tích cực: sample key whitelist chặn đọc đường dẫn tùy ý (`demo_app.py:102–106`), method/dewarp/engine/font có allowlists (`:123–127`, `:203–204`, `:216–219`), OCR text được escape trước chèn HTML (`demo_page.html:217`, `:239`, `:260`), hash checkpoint core được kiểm tra (`demo_app.py:65–69`, `deployed_vietocr.py:29–33`), UVDoc/VietOCR dùng weights_only=True (`dewarp.py:36`, `deployed_vietocr.py:43`), server mặc định loopback (`demo_app.py:248`). Loopback giảm exposed scope nhưng README:92 hướng dẫn mở LAN; không được suy diễn các kiểm soát trên đã đủ để public deploy.

Các lỗi UI được đưa vào innerHTML mà không escape (`demo_page.html:213`, `:232`, `:264`); nên chuẩn hóa textContent khi mở rộng error data. Chưa chứng minh đường khai thác XSS qua các lựa chọn UI hiện tại, vì phần lớn input method là option do server cung cấp; không xếp đây thành lỗ hổng khai thác đã xác minh.

## 10. Missing Resources

Đã kiểm tra tồn tại bằng filesystem, không tìm ở Drive hoặc tải bù:

| Resource | Local status | Ảnh hưởng |
|---|---|---|
| `.venv-ocr/Scripts/python.exe` | MISSING | Lệnh README không chạy nguyên trạng; dùng .venv hiện tại cho audit |
| `.venv-paddle/Scripts/python.exe`, `third_party/PaddleOCR/ppocr` | MISSING | OCR-M3 và learned layout subprocess chưa chạy được |
| `models/dewarp/uvdoc_best_model.pkl` | MISSING | UVDoc và dewarp auto phụ thuộc UVDoc không chạy local |
| `models/layout_pp/PP-DocLayout-M/inference.pdiparams` | MISSING | Learned page layout chưa ready |
| `models/layout_pp/SLANet_plus/inference.pdiparams` | MISSING | Learned table structure chưa ready |
| `models/retrain/m2_unet_all/best.pt`, `models/retrain/m4l_nafnet64_all/best.pt` | MISSING | Hai lựa chọn demo bị disable |
| `models/retrain/m4_doclaynet_selected/best.pt`, `models/retrain/m4_nafnet_all/best.pt` | PRESENT | Selected model tiny forward PASS; model gốc chưa forward trong audit |
| `models/ocr/esp32_stage4/{best_vietocr.pth,config_stage3_inference.yml,best_validation_metrics.json}` | PRESENT | Adapter tiny white-crop inference PASS; kiểm tra sâu xem AI_MODEL_AUDIT |
| `work/n5/ckpt/vietocr_ft_mix.pth`, `work/n3/ckpt/v1/best.pt` | MISSING | Default của code/n9_demo không phù hợp workspace |
| python-docx/Paddle/jsonschema/pytest/coverage/httpx | MISSING environment | Phân biệt thiếu dependency với lỗi thuật toán; không cài trong audit |
| DB/job runtime, frontend workspace, PDF exporter, CI/container | MISSING implementation | Cần xây tiếp theo roadmap, không phải artifact tải bù |

`GET /api/options` trả samples[] tại audit; sample paths trong `demo_app.py:40–47` không cung cấp demo data hiện tại. Không giả định data đã mất vĩnh viễn: nhiều tài sản được README mô tả lưu Drive, cần manifest và quyền truy cập để kiểm chứng riêng.

## 11. Reuse Recommendations và Overall Assessment

Giữ nguyên trước: checkpoint VietOCR/NAFNet_M4, adapter hash/config, data preparation/evaluation scripts, báo cáo thí nghiệm, notebook gốc, classical baseline và các phép nắn hình học hiện có. Không thay recognizer bằng OCR service hay dùng Paddle recognizer làm mặc định để che lỗi.

Mở rộng có kiểm soát: chuẩn hóa model capability/artifact manifest; characterization tests cho line detection/layout/table/reading order; boundary ảnh có budget; Document IR adapter bảo toàn transforms, stable IDs và provenance; reconstruction DOCX sử dụng lại logic hiện có và có thể học từ legacy merged cells. Ưu tiên modular monolith CPU local, worker compute và storage/jobs tối thiểu đáp ứng hợp đồng; chưa có bằng chứng cần microservices.

Xây mới theo requirement: quality assessment/adaptive selection có scientific evaluation, IR validation, durable job API, metadata/storage/retention, review editor, multi-page acquisition và PDF export, API contract/integration/security tests và reproducible deployment. Những quyết định stack/schema/model mới chỉ là Proposed cho đến khi người dùng duyệt kiến trúc và roadmap.

Phase đầu nên là tái lập baseline và xác minh tài sản hiện có: chốt nguồn artifact/config, environment profiles, notebook drift, scoped inference smoke và benchmark plan tách validation/test; đồng thời hoàn thành traceability với contract. Không bắt đầu training hoặc refactor trong audit. Không đưa ra phần trăm hoàn thành cảm tính: số lượng script hay sự tồn tại checkpoint không đo được độ hoàn thành yêu cầu sản phẩm.

## 12. Nhật ký kiểm chứng và phạm vi bàn giao

Các lệnh kiểm tra đã thực thi tại repository, bằng `.venv/Scripts/python.exe`; Python hệ thống không có trong PATH. Đây là nhật ký kết quả audit, không là yêu cầu tự chạy tất cả khi đọc báo cáo.

| Invocation / cách thực hiện | Kết quả thực tế | Giới hạn |
|---|---|---|
| `git branch --show-current`, `git rev-parse HEAD`, `git status --short -unormal -- .` | `main`, `09fb2594b7c428489fa93ac028ebe48c2069a896`; status ban đầu đã dirty | Không commit/reset/checkout/clean; Git HEAD đơn lẻ không tái tạo source chưa commit |
| Python `ast.parse` trên `src/*.py`, `code/*.py`, `tests/*.py`, `notebooks/*.py` | 76 tệp; 0 SyntaxError | Không parse/execute toàn bộ notebook cells, không compile-cache hoặc import tất cả modules |
| Import torch/cv2/numpy/fastapi/uvicorn/PIL/yaml; import demo_app | PASS; `torch.cuda.is_available()` False | Không suy ra mọi optional runtime hoặc API flow đều chạy |
| Từ `tests/`: Python `-B -X utf8 -m unittest -v test_smartdoc_prepare test_vietocr_scan_data test_vietocr_scan_eval test_vietocr_scan_inputs test_vietocr_scan_notebook test_vietocr_scan_store` | 30 tests:29 PASS/1 FAIL, exit1 | Lần capture đầu gặp UnicodeDecodeError ở helper; rerun với PYTHONUTF8=1 cho output đọc đầy đủ, cùng notebook drift failure. Không sửa source/test |
| Từ `notebooks/`: Python `-B -m unittest -v test_smartdoc_workflow` | 3 tests PASS, exit0 | Fixture safe ZIP/run behavior, không train |
| `.venv/Scripts/python.exe -B -m pip check` | `No broken requirements found.`, exit0 | Chỉ kiểm ràng buộc packages đã cài; không chứng minh optional python-docx/Paddle/jsonschema đã có |
| `.venv/Scripts/python.exe -B docs/requirements/contracts/validate_contracts.py` | BLOCKED: `ModuleNotFoundError: jsonschema` | Không cài bù; không tuyên bố toàn bộ contract validator pass |
| Chỉ trích function `validate_semantics` bằng AST, chạy fixture/deepcopy trong RAM | Base fixture PASS; negative cases được mô tả tại gap analysis bị ACCEPT | Không chạy top-level validator/SQL/live API. Root xác minh lại case failed page thiếu warnings và CSV23/22 |
| Six in-process ASGI calls và two restricted model smokes | Chi tiết mục8 | Không HTTP browser session, full-page metric, GPU parity hoặc performance benchmark |

Khi tái chạy unittest từ thư mục khác, dùng đường dẫn tuyệt đối tới Python trong `.venv`; đặt `PYTHONUTF8=1` và `PYTHONDONTWRITEBYTECODE=1` cho helper/subprocess nếu cần. Hai module `test_train_restore_checkpoints` và `test_vietocr_scan_train` cố ý không chạy trong audit vì chứa vòng tối ưu/training fixtures. Chưa đo coverage; không gán mức80%.

Đầu ra audit gồm đúng10 Markdown tại `docs/audit/`. Kiểm tra máy xác nhận tập tên báo cáo đầy đủ, liên kết file local trong cả10 báo cáo tồn tại, code fences cân bằng, gap report có FR01–FR18/NFR01–NFR14/RQ01–RQ06. Kiểm tổng effort roadmap bằng phép cộng: phase1–11 là80–138 ngày công; cộng phase0 review thành81–140. Kiểm tra báo cáo không chứa signed-download URLs, inline base64 response hoặc credential từ connector. Sơ đồ Mermaid chưa render; không gán visual verification.

Cuối audit, `git status --short -unormal -- .` vẫn hiển thị cùng tracked modifications/deletions và các untracked roots đã quan sát ban đầu, bổ sung `?? docs/audit/`. Các tool mutation trong tác vụ chỉ tạo/cập nhật10 báo cáo mới; không sửa source/requirements/.specify/notebooks/models/data. Không dùng đối chiếu nội dung byte toàn bộ dataset hoặc source từ baseline snapshot, vì audit không tạo baseline hash cho mọi tệp; không diễn giải status match thành chứng minh bitwise toàn workspace. Không có training, dependency install, Git commit/push hoặc Drive mutation trong nhiệm vụ này.
