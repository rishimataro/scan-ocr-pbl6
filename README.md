# PBL6: Nâng chất lượng ảnh tài liệu chụp trong điều kiện xấu

Model học sâu nhận ảnh chụp trang tài liệu bị tối, nhiễu, ám màu, sáng không đều, nhòe hoặc nén JPEG, và trả về ảnh trang sạch, giống ảnh scan.

- **Kiến trúc chính:** NAFNet.
- **Dữ liệu train:**
  - RealDAE (ảnh chụp thật);
  - cặp ảnh ESP32-CAM ↔ scan;
  - ảnh suy biến tổng hợp.

Kế hoạch: [docs/KE_HOACH_NANG_ANH.md](docs/KE_HOACH_NANG_ANH.md).
Cách train lại từ đầu: [docs/HUONG_DAN_TRAIN_LAI.md](docs/HUONG_DAN_TRAIN_LAI.md).
Nhật ký train: [docs/NHAT_KY_TRAIN_LAI.md](docs/NHAT_KY_TRAIN_LAI.md).

## Kết quả chính (tập test)

PSNR dB / SSIM / LPIPS (LPIPS càng thấp càng tốt). Bảng đầy đủ: `reports/results/retrain/summary_main.csv`.

| Model | Tham số | RealDAE (150 ảnh thật) | Tổng hợp (1.260 ảnh) |
|---|---|---|---|
| Ảnh vào, không xử lý | — | 12,40 / 0,858 / 0,216 | 17,68 / 0,726 / 0,261 |
| Cổ điển (cân bằng trắng, CLAHE, ...) | — | 17,77 / 0,886 / 0,177 | 14,97 / 0,753 / 0,292 |
| U-Net (ENH-M2) | 7,8M | 25,77 / 0,965 / 0,061 | 23,42 / 0,896 / 0,153 |
| NAFNet (ENH-M4), model chạy CPU | 6,8M | 26,48 / 0,968 / 0,050 | 24,75 / 0,912 / 0,125 |
| NAFNet width 64 (M4L) | 27,1M | **27,31 / 0,971 / 0,045** | **27,83 / 0,942 / 0,082** |

## Cấu trúc thư mục

Xem [PROJECT_STRUCTURE.md](PROJECT_STRUCTURE.md). File đó mô tả mục đích từng thư mục (cập nhật 04/12/2026), các quy tắc chỉ đọc và đợt dọn dẹp ngày 04/12.

Tóm tắt:
- `src/`: code; `src/scan_service/` là máy chủ F03.
- `mobile/`: app Flutter.
- `scripts/`: lệnh kiểm/đo; `tests/`: test.
- `configs/`: cấu hình.
- `data/`, `dataset/`, `models/`, `checkpoints/`: dữ liệu và trọng số, chỉ đọc.
- `reports/`, `results/`, `outputs/`: kết quả.
- `notebooks/`: notebook Colab.
- `specs/`, `docs/`: đặc tả và tài liệu.
- `archive/`: code cũ.

## Chạy

Web demo (tải ảnh lên, chọn ENH-M4 / ENH-M2 / M4L / cổ điển, kéo thanh để so trước/sau, tải ảnh ra):

```bash
.venv-ocr/Scripts/python.exe -X utf8 src/demo_app.py --port 8010
```

Mở http://localhost:8010. Trang cạnh dài 1024 px mất khoảng 2–3 giây với ENH-M4 trên CPU. Thêm `--host 0.0.0.0` để máy khác trong mạng LAN mở được.

Chấm một tập ảnh trên máy (Windows, CPU):

```bash
.venv-ocr/Scripts/python.exe -X utf8 src/eval_sets.py --set <thư mục có inp/ và gt/> --method model --ckpt models/retrain/m4_nafnet_all/best.pt --out reports/results/thu.json
```

Nâng một ảnh bằng model ENH-M4:

```python
import sys, cv2
sys.path.insert(0, "src")
from restore_model import load_model, restore_image
model = load_model("models/retrain/m4_nafnet_all/best.pt")          # CPU
out = restore_image(model, cv2.imread("anh_vao.jpg"))               # khoảng 2–3 giây cho ảnh cạnh dài 1024 px trên CPU
cv2.imwrite("anh_ra.png", out)
```

Train lại trên Colab:

1. Chạy `python notebooks/make_retrain_notebook.py` để sinh gói code.
2. Đưa `notebooks/pbl6_pipeline_code.zip` lên `MyDrive/PBL6/code/`.
3. Mở `notebooks/PBL6_Colab_Retrain.ipynb` trên Colab và chạy từ trên xuống.

Chi tiết: [docs/HUONG_DAN_TRAIN_LAI.md](docs/HUONG_DAN_TRAIN_LAI.md).

## Hoàn tác việc cấu trúc lại thư mục (16/11/2026)

- Mọi lần chuyển được ghi trong `docs/restructure_manifest_20261116.json`.
- Chạy `python docs/undo_restructure_20261116.py` để trả file về chỗ cũ.
- Code trong `src/` đã được sửa đường dẫn theo cấu trúc mới, nên sau khi hoàn tác cần sửa đường dẫn lại.
