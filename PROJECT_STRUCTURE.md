# Cấu trúc dự án

**Đề tài**: Hệ thống số hóa tài liệu thông minh ứng dụng học sâu (NAFNet M4 + VietOCR).

**Sản phẩm cuối**: app Flutter chụp tài liệu, gửi lên máy chủ GPU. Máy chủ nâng ảnh, nhận dạng tiếng Việt, rồi trả về file Word/PDF.

Cập nhật: 04/12/2026, sau đợt dọn dẹp.

## Quy tắc chung

- **Chỉ đọc, không xóa, không di chuyển**:
  - `data/`, `dataset/`, `checkpoints/`, `models/`: dữ liệu và trọng số.
  - `notebooks/`: notebook.
  - `reports/`, `results/`, `outputs/`: kết quả.

  Bản mới luôn là file mới. Xem Nguyên tắc I trong `.specify/memory/constitution.md`.
- **Code mới** đặt ở `src/`, `scripts/` và `mobile/`. Test đặt ở `tests/`.
- **Đường dẫn cứng**: code nghiên cứu dùng đường dẫn cứng tới `data/`, `models/`, `reports/results/`… (xem `src/paths.py`). Vì vậy **không đổi tên các thư mục này**.

## Mô hình bên ngoài của máy chủ F03 (cập nhật 05/12/2026)

Máy chủ F03 dùng thêm hai mô hình có sẵn, dùng nguyên, không huấn luyện:
- **UVDoc**: làm phẳng trang, giấy phép MIT.
- **PP-OCRv5_server_det**: phát hiện dòng chữ, giấy phép Apache-2.0.

Trọng số **không có trong Git** (`models/` bị bỏ qua). Nguồn, commit và SHA-256 ghi trong `configs/f03_external_models.json`; máy chủ kiểm SHA khi khởi động.

Cài trên máy mới:
1. Tải trọng số đúng commit trong manifest:
   - `models/dewarp/uvdoc_best_model.pkl`
   - toàn bộ thư mục `models/text_det/PP-OCRv5_server_det/`
2. Tạo venv riêng cho bộ phát hiện dòng theo `requirements/paddle_det.txt` (Python 3.10).
   Máy chủ tự tìm `Scripts/python.exe` trên Windows hoặc `bin/python` trên Linux.
3. Muốn chạy khi chưa có các mô hình này, đặt trong `configs/f03_profile.json`:
   - `"geometry": {"dewarp": "none"}`: chỉ nắn phối cảnh như trước;
   - `"lines": {"detector": "projection"}`: tìm dòng như trước.

   Bước nào tắt thì máy chủ không kiểm trọng số của bước đó.

Nếu bộ phát hiện dòng lỗi khi đang chạy, máy chủ dùng cách tìm dòng cũ và ghi cảnh báo `lines_fallback_projection` cho trang.

## Sơ đồ

```
document-enhancement/
├── src/                  Code Python đang dùng
│   ├── scan_service/     ★ Máy chủ F03 (FastAPI /api/v1): ảnh → nâng ảnh → OCR → DOCX
│   └── *.py              Thư viện nghiên cứu: NAFNet, VietOCR, làm phẳng, tìm dòng, đánh giá, dữ liệu F01/F02
├── scripts/              Lệnh chạy độc lập: verify_f01/f02/f03, dataset_f02, calibrate_confidence
├── tests/                Unittest; tests/f03/ cho máy chủ F03
├── mobile/               ★ App Flutter (Android/iOS): chụp/chọn ảnh, theo dõi job, tải file Word
├── configs/              Manifest trọng số có SHA (research_assets.json), profile xử lý F03, schema JSON
├── requirements/         Phụ thuộc theo feature + file lock (f01, f03)
├── requirements.txt      Phụ thuộc gốc của phần nâng ảnh (cũ, vẫn dùng cho Colab)
│
├── data/                 Dữ liệu (không đưa lên Git, chỉ đọc)
├── dataset/              Ảnh suy biến tổng hợp, ảnh ESP32/scan gốc (chỉ đọc)
├── models/               Trọng số ĐANG PHỤC VỤ (khớp SHA trong configs/research_assets.json)
├── checkpoints/          Lịch sử huấn luyện: mọi run, kể cả run không dùng (chỉ đọc)
│
├── notebooks/            Notebook Colab (huấn luyện, kết quả) + script sinh notebook
├── reports/              Kết quả nghiên cứu đã công bố: reports/results/*, reports/figures/*
├── results/              Kết quả thô cũ (ocr_pp, retrain*); trùng tên với reports/results (giữ nguyên)
├── outputs/              Bằng chứng kiểm chứng theo feature: f01/, f02/, f03/ và kết quả đợt N3–N8
├── logs/                 Log huấn luyện cũ (restore_v*, vietocr_ft_*)
│
├── specs/                Spec Kit: đặc tả từng feature (002-f02…, 003-scan-to-word)
├── docs/                 Tài liệu: requirements/ (đặc tả + hợp đồng API/DB/IR), audit/, development/
├── .specify/             Spec Kit: constitution, template, script
├── .agents/, skills-lock.json  Skill cho trợ lý AI (công cụ, không phải code sản phẩm)
│
├── archive/              Code cũ không còn dùng, giữ để tra cứu
│   └── legacy_code_n1_n10/
├── README.md             Giới thiệu, kết quả nâng ảnh, cách chạy
└── PROJECT_STRUCTURE.md  File này
```

★ = phần đang phát triển (F03, MVP quét → Word).

## Chi tiết từng thư mục

### Code

| Thư mục | Dùng để làm gì | Ghi chú |
|---|---|---|
| `src/scan_service/` | Máy chủ F03. Gồm: `api.py` (route `/api/v1`), `store.py` (SQLite + file), `auth.py` (token thiết bị), `jobs.py` (hàng đợi một worker GPU), `pipeline.py` (các bước xử lý), `ir_builder.py` (DocumentIR), `export/docx_writer.py`, `model_lock.py` (kiểm SHA), `retention.py` (xóa sau 24 giờ), `adapters/` (bọc các module nghiên cứu) | Chạy thử: `python -m scan_service.api --device cuda` (cần `src` trong `PYTHONPATH`) |
| `src/*.py` | Code nghiên cứu: `restore_model.py` (NAFNet/U-Net), `deployed_vietocr.py`, `ocr_pipeline.py` (tìm dòng + nhận dạng), `dewarp.py`, `layout_doc.py` (dựng Word cũ), `train_restore.py`, `eval_*.py`, `dataset_*.py` / `benchmark_*.py` (F02), `demo_app.py` (demo web cũ) | Máy chủ F03 chỉ **bọc lại** các file này, không sửa |
| `scripts/` | `verify_f01.py`, `verify_f02.py`, `verify_f03.py` (chạy test + coverage + hợp đồng, xuất JSON), `dataset_f02.py` (kiểm kê/khóa dữ liệu), `calibrate_confidence.py` (chọn ngưỡng tin cậy trên tập val) | Báo cáo ghi vào `outputs/fNN/` |
| `tests/` | Test F01/F02 ở gốc; `tests/f03/` cho máy chủ | Không dùng `discover`; chạy qua `scripts/verify_f03.py` |
| `mobile/` | App Flutter: `lib/api/client.dart`, `lib/capture/`, `lib/jobs/`; test ở `mobile/test/`; ảnh màn hình ở `mobile/test/screenshots/goldens/` | `flutter test`; `--dart-define=SCAN_API_BASE=...` để chỉ tới máy chủ |
| `archive/legacy_code_n1_n10/` | Nhánh nghiên cứu N1–N10 cũ: bảng/TEDS, demo camera, gói code cho Colab (`pbl6_pipeline_code*.zip`) | Không còn được import. Bản mới của các file trùng tên nằm ở `src/` |

### Dữ liệu và trọng số (chỉ đọc)

| Thư mục | Nội dung |
|---|---|
| `data/n2_ocr_lines/` | 4.464 crop dòng ESP32/scan, chia train/val/test. Dùng huấn luyện/đánh giá VietOCR và hiệu chỉnh ngưỡng tin cậy (chỉ dùng val) |
| `data/DocLayNet/` | Cặp ảnh LR/HR theo Train/Val/Test. Trang val dùng cho test end-to-end F03 |
| `data/ocr_rec_pack/` | Dữ liệu huấn luyện PaddleOCR nhận dạng của thành viên nhóm: `dataset_clean`, `dataset_multitier` (trước ở `text-recognize/dataset_pack`) |
| `data/layout/`, `data/n7/` | Nhãn bố cục và bảng (N7) |
| `data/*.zip`, `data/vietocr_n2_upload_parts/` | Bản nén để đưa lên Google Drive/Colab |
| `data/vgg_transformer.pth` | Trọng số VietOCR gốc (base) |
| `dataset/` | Ảnh suy biến tổng hợp (blur, color, jpeg, lowlight, noise, shading, mix), ảnh ESP32 và scan gốc, `trained_vietocr/` |
| `models/retrain/m4_nafnet_all/` | **NAFNet M4**, đang phục vụ (SHA `b9ff6d2a…`) |
| `models/retrain/m4_doclaynet_selected/` | NAFNet M4d (SHA `f29d7f91…`) |
| `models/ocr/esp32_stage4/` | **VietOCR Stage 3**, đang phục vụ (SHA `69f688e2…`), kèm metrics val |
| `checkpoints/` | Mọi run huấn luyện: `retrain*`, `restore_v*`, `vietocr_ft_*`, `drnet`, `gcnet`, và `paddleocr_rec/` (M1/M2/M3 của PaddleOCR, trước ở `text-recognize/output`) |

### Kết quả và bằng chứng

| Thư mục | Nội dung |
|---|---|
| `reports/results/` | Kết quả đánh giá theo đợt: `retrain*`, `esp32_cer`, `dewarp`, `docaligner`, `jung`, `gcdrnet`, `ocr_pp*`, `paddleocr_rec/` (benchmark của nhánh PaddleOCR, trước ở `text-recognize/reports`) |
| `reports/figures/` | Hình cho báo cáo |
| `results/` | Kết quả thô cũ, trùng một phần với `reports/results/`. Giữ nguyên vì là kết quả lịch sử |
| `outputs/f01/`, `outputs/f02/`, `outputs/f03/` | Bằng chứng kiểm chứng của từng feature: báo cáo verify, coverage, decode-equivalence, hiệu chỉnh ngưỡng, log E2E |
| `outputs/n3`, `n5`, `n7`, `n8` | Dự đoán và báo cáo của các đợt nghiên cứu N3–N8 |
| `logs/` | Log huấn luyện cũ |

### Notebook

| File | Dùng để |
|---|---|
| `notebooks/PBL6_Colab_Retrain.ipynb`, `PBL6_Colab_Seeds.ipynb` | Huấn luyện lại NAFNet trên Colab |
| `notebooks/PBL6_Colab_VietOCR_*.ipynb` | Huấn luyện và ghép checkpoint VietOCR |
| `notebooks/PBL6_Colab_PaddleOCR_Rec_M1_M3.ipynb` | Huấn luyện PaddleOCR nhận dạng M1/M2/M3 (trước là `text-recognize/ocr_pbl.ipynb`). Notebook dùng đường dẫn `/content/...` và Google Drive, nên việc chuyển file không ảnh hưởng tới nó |
| `notebooks/PBL6_Ket_qua_retrain.ipynb/.html` | Kết quả đợt 2 |
| `notebooks/make_*.py` | Script sinh notebook |

### Đặc tả và tài liệu

| Thư mục | Nội dung |
|---|---|
| `docs/requirements/` | Đặc tả sản phẩm (PRD/SRS/SDD) và `contracts/` (openapi.yaml, schema.sql, document_ir.schema.json, validate_contracts.py) |
| `docs/audit/2026-12-04/` | 10 báo cáo audit Phase 0 |
| `docs/development/` | Ghi chép hoàn thành F01, F02 |
| `specs/003-scan-to-word/` | Spec, plan, tasks và hợp đồng của F03 (đang làm) |
| `.specify/memory/constitution.md` | 10 nguyên tắc bắt buộc của dự án |

## Dọn dẹp ngày 04/12/2026

**Đã xóa** (file tự sinh lại được, không phải tài sản nghiên cứu):
- Mọi thư mục `__pycache__/` ngoài `.venv`.
- `.coverage` ở gốc và `outputs/f03/.coverage.verify`.
- `mobile/build/`.
- `logs/demo_8010.pid`, `logs/demo_8010.stdout.log`, `logs/demo_8010.stderr.log` (log demo ngày 25/11).

**Đã di chuyển** (hoàn tác bằng cách chuyển ngược lại):

| Từ | Sang |
|---|---|
| `code/` | `archive/legacy_code_n1_n10/` (`git mv`) |
| `text-recognize/ocr_pbl.ipynb` | `notebooks/PBL6_Colab_PaddleOCR_Rec_M1_M3.ipynb` (`git mv`) |
| `text-recognize/reports/*` | `reports/results/paddleocr_rec/` (`git mv`) |
| `text-recognize/output/M1_*, M2_*, M3_*` | `checkpoints/paddleocr_rec/` |
| `text-recognize/dataset_pack/dataset_clean`, `dataset_multitier` | `data/ocr_rec_pack/` (đã đối chiếu số file: 60.216 và 60.221) |

**Không động tới**:
- Các thư mục dữ liệu, trọng số, notebook và kết quả khác.
- `results/` và `reports/results/` trùng tên nhưng là kết quả lịch sử, nên giữ cả hai.
