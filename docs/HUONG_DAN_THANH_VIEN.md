# Hướng dẫn thành viên: tải app và chạy F03 Scan-to-Word

App Android chụp ảnh tài liệu, gửi lên máy chủ F03 trên Modal (chạy CPU), nhận về văn bản và xuất Word. Chỉ VietOCR đọc chữ. Không cần bật laptop, không cần chung Wi-Fi.

> Lưu ý: các bước cài từ máy sạch dưới đây chưa được thử lại trên một máy khác. Người đầu tiên làm theo hãy sửa tài liệu này nếu gặp lệch.

## Chọn cách dùng

| | Cách A: chỉ cài app, dùng máy chủ của người khác | Cách B: tự chạy máy chủ và tự build app |
|---|---|---|
| Cần | Điện thoại Android có mạng | Laptop Windows 16 GB RAM trở lên, khoảng 15 GB trống |
| Thời gian | 10 phút | 1 đến 2 giờ |
| Hạn chế | Ảnh được gửi lên máy chủ Modal | Phải có trọng số mô hình |

Hầu hết thành viên chỉ cần cách A.

---

## Cách A: cài app và dùng máy chủ của nhóm

1. Tải `docscan.apk` từ: `<ĐIỀN LINK DRIVE CỦA NHÓM>`. Không có trong git.
2. Chép vào điện thoại, mở tệp. Android sẽ hỏi cho phép **Cài ứng dụng không rõ nguồn gốc** cho trình duyệt hoặc ứng dụng Tệp: bật cho lần này.
3. Mở app **docscan**. Cho phép quyền camera khi được hỏi.
4. Chụp một trang, chỉnh góc, rồi chọn **Nhận diện văn bản**.

App có sẵn địa chỉ máy chủ, dùng Wi-Fi nào hay 4G đều được. Cần biết:

- Máy chủ tự ngủ khi không ai dùng, nên lần gọi đầu chờ lâu hơn để máy chủ khởi động.
- Ảnh và kết quả nằm trên Modal, tự xóa sau 24 đến 36 giờ. **Đừng quét giấy tờ nhạy cảm** nếu bạn không muốn gửi chúng lên đó.
- Đừng đăng APK hay địa chỉ máy chủ công khai: ai có địa chỉ cũng dùng được credit của nhóm.
- App báo **Mất kết nối**: kiểm tra mạng, rồi thử lại. Vẫn lỗi thì báo người giữ máy chủ, có thể đã hết credit tháng.

### Dành cho người giữ máy chủ

Chỉ cần triển khai lại khi đổi mã hoặc mô hình (đã làm xong B1 đến B3, cài `.venv\Scripts\python.exe -m pip install modal==1.7.1` và đăng nhập bằng `modal setup`):

```powershell
$env:PYTHONUTF8 = "1"; .venv\Scripts\python.exe -m modal deploy scripts/modal_app.py
```

Địa chỉ không đổi giữa các lần triển khai, nên không phải build lại APK. Nên triển khai khi không ai đang quét: tài liệu đang đọc dở sẽ báo lỗi và phải bấm **Thử lại**. Tắt hẳn máy chủ: `modal app stop docscan`.

---

## Cách B: tự chạy máy chủ và tự build app

### B0. Cài sẵn

| Công cụ | Phiên bản | Dùng cho |
|---|---|---|
| Git | bản mới | lấy mã |
| Python 3.12 | 3.12.x | máy chủ, môi trường `.venv` |
| Python 3.10 | 3.10.x | worker tìm dòng chữ, môi trường `.venv-paddle` |
| Flutter | 3.x (Dart ^3.9.2) | build app |
| Android Studio (SDK + cmdline-tools) | bản mới | build APK, `adb` |
| Microsoft Word | tùy chọn | mở bản xuất `.docx` |

Chạy `flutter doctor` và sửa các mục Android còn đỏ.

### B1. Lấy mã

```powershell
git clone https://github.com/rishimataro/scan-ocr-pbl6.git
cd scan-ocr-pbl6
git checkout main
```

Thư mục dự án nằm ở gốc repo (nơi có `src/`, `mobile/`, `configs/`). Các lệnh dưới chạy từ gốc đó.

### B2. Lấy trọng số mô hình (không có trong git)

Git không chứa trọng số. Xin thư mục `models` từ người giữ (link: `<ĐIỀN LINK DRIVE CỦA NHÓM>`) và đặt đúng đường dẫn. Cần đủ 6 mô hình, thiếu một là máy chủ không chạy:

| Mô hình | Đặt tại | SHA-256 bắt đầu bằng |
|---|---|---|
| NAFNet M4 | `models/retrain/m4_nafnet_all/best.pt` | `b9ff6d2a1a6e` |
| VietOCR | `models/ocr/esp32_stage4/best_vietocr.pth` | `99eb8318897d` |
| UVDoc | `models/dewarp/uvdoc_best_model.pkl` | `7e90861b8a51` |
| PP-OCRv5 (cả thư mục) | `models/text_det/PP-OCRv5_server_det/` | `183146fe9d99` (`inference.pdiparams`) |
| PP-DocLayoutV3 (cả thư mục) | `models/layout/PP-DocLayoutV3/` | `70bd316b0582` (`inference.pdiparams`) |
| RT-DETR-L ô bảng (cả thư mục) | `models/table/RT-DETR-L_wired_table_cell_det/` | `357321c2845f` (`inference.pdiparams`) |

Kiểm tra:

```powershell
Get-FileHash models/retrain/m4_nafnet_all/best.pt -Algorithm SHA256
```

Máy chủ đối chiếu SHA với `configs/research_assets.json` và `configs/f03_external_models.json`, và từ chối chạy nếu lệch. Đừng sửa hay ghi đè các tệp này.

### B3. Dựng môi trường Python và chạy máy chủ

Môi trường chính (Python 3.12):

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements/f03.lock.txt
```

Worker tìm dòng chữ (Python 3.10, tách riêng):

```powershell
py -3.10 -m venv .venv-paddle
.venv-paddle\Scripts\python.exe -m pip install -r requirements/paddle_det.txt
```

Chạy máy chủ, mở cho điện thoại cùng Wi-Fi truy cập:

```powershell
$env:PYTHONUTF8 = "1"
$env:PYTHONPATH = "src;."
.venv\Scripts\python.exe -m scan_service.api --host 0.0.0.0 --port 8000
```

Kiểm tra trên laptop: mở `http://127.0.0.1:8000/docs`. Lần xử lý đầu chậm hơn vì nạp mô hình.

Lấy IP Wi-Fi của laptop:

```powershell
(Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.InterfaceAlias -like "*Wi-Fi*" }).IPAddress
```

Cho điện thoại vào được cổng 8000: khi Windows hỏi tường lửa, cho phép mạng **Private**. Máy chủ chỉ nên mở trong mạng riêng tin cậy vì kết nối chưa mã hóa.

Dữ liệu máy chủ nằm ở `outputs/f03/server` và tự xóa sau 24 giờ.

### B4. Build và cài app

Thay `<IP>` bằng địa chỉ ở bước B3:

```powershell
cd mobile
flutter pub get
flutter build apk --debug --target-platform android-arm64 --dart-define=SCAN_API_BASE=http://<IP>:8000/api/v1
```

APK nằm ở `mobile\build\app\outputs\flutter-apk\app-debug.apk`. Cài bằng một trong hai cách:

- Chép sang điện thoại rồi mở tệp (như Cách A). Nếu Android báo khác chữ ký, gỡ bản cũ trước (tài liệu đã lưu trong app sẽ mất).
- Cắm USB, bật **Gỡ lỗi USB** trong Tùy chọn nhà phát triển, rồi `adb install -r mobile\build\app\outputs\flutter-apk\app-debug.apk`.

Chạy thẳng không cần tạo APK: `flutter run --dart-define=SCAN_API_BASE=http://<IP>:8000/api/v1`.

Chạy trên emulator Android thì không cần `--dart-define`: app dùng sẵn `http://10.0.2.2:8000/api/v1`.

### B5. Kiểm tra mã trước khi sửa

```powershell
.venv\Scripts\python.exe scripts/verify_f03.py     # khoảng 9 phút
cd mobile
flutter analyze --no-pub
flutter test --no-pub
```

---

## Dùng app

1. Màn hình đầu: chọn **Chụp ảnh đơn** hoặc **Chụp hàng loạt**.
2. Chỉnh bốn góc trang nếu cần. Có thể thêm ảnh hoặc chụp lại.
3. App hỏi có **nâng chất lượng ảnh** không. Tùy chọn, ảnh nâng cũng có thể lưu.
4. Chọn **Nhận diện văn bản**. Kết quả có các tab: Văn bản, Đoạn văn, Chi tiết. Dòng chữ tin cậy thấp được tô để soát.
5. **Lưu tài liệu** để mở lại không cần mạng. Thư viện ở mục **Đã lưu**.
6. **Xuất tệp**: Word, Markdown, ảnh PNG/JPG, PDF.

Sửa chữ chỉ ghi vào bản đã sửa, chữ gốc do VietOCR đọc được giữ nguyên. Đọc sai là bình thường: kết quả đo cho thấy cần soát tay, đặc biệt ở bảng và dòng cong.

## Lỗi thường gặp

| Triệu chứng | Cách xử lý |
|---|---|
| App báo mất kết nối | Cách A: kiểm tra mạng, thử lại. Cách B: cùng Wi-Fi? Máy chủ đang chạy? IP đúng? Tường lửa cho phép cổng 8000? |
| Máy chủ báo SHA không khớp, không chạy | Tệp trọng số sai bản. Tải lại từ nguồn nhóm, không sửa tệp |
| Máy chủ báo thiếu mô hình | Kiểm tra đường dẫn ở B2 |
| Lỗi lúc tìm dòng chữ | Kiểm tra `.venv-paddle` (Python 3.10) đã cài `paddle_det.txt` |
| Lần chạy đầu rất lâu | Đang khởi động và nạp mô hình vào bộ nhớ, đợi |
| Văn bản có ký tự `?` hoặc lỗi mã hóa khi chạy lệnh | Đặt `PYTHONUTF8=1` |
| Không cài được APK | Bật cài ứng dụng không rõ nguồn gốc. Gỡ bản cũ nếu khác chữ ký |

## Quy tắc khi làm việc chung

- Không commit `outputs/`, `data/`, `image_demo_test/`, `HANDOFF.md`, APK hay trọng số.
- Không sửa `src/dewarp.py`, `src/layout_doc.py`, `src/restore_model.py`, `src/deployed_vietocr.py`.
- Không thay `models/ocr/esp32_stage4/best_vietocr.pth` khi chưa đo đầu-cuối và chưa có đồng ý của chủ dự án.
- Chỉ đẩy lên bằng `git push origin publish/main:main`.
