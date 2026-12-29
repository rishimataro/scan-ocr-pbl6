# Hướng dẫn thành viên: tải app và chạy F03 Scan-to-Word

App Android chụp ảnh tài liệu, gửi lên máy chủ F03 chạy trên laptop, nhận về văn bản và xuất Word. Chỉ VietOCR đọc chữ. Máy chủ chạy CPU: khoảng 1 đến 3 phút cho mỗi trang.

> Lưu ý: các bước cài từ máy sạch dưới đây chưa được thử lại trên một máy khác. Người đầu tiên làm theo hãy sửa tài liệu này nếu gặp lệch.

## Chọn cách dùng

| | Cách A: chỉ cài app, dùng máy chủ của người khác | Cách B: tự chạy máy chủ và tự build app |
|---|---|---|
| Cần | Điện thoại Android, chung Wi-Fi với máy chủ | Laptop Windows 16 GB RAM trở lên, khoảng 15 GB trống |
| Thời gian | 10 phút | 1 đến 2 giờ |
| Hạn chế | App có sẵn địa chỉ máy chủ, đổi địa chỉ phải build lại | Phải có trọng số mô hình |

Hầu hết thành viên chỉ cần cách A.

---

## Cách A: cài app và dùng máy chủ của nhóm

Người giữ máy chủ (hiện là chủ repo) cần đang chạy máy chủ và đưa cho bạn: **tệp APK** và **địa chỉ Wi-Fi của máy chủ**.

1. Tải `docscan.apk` (khoảng 177 MB) từ: `<ĐIỀN LINK DRIVE CỦA NHÓM>`. Không có trong git.
2. Chép vào điện thoại, mở tệp. Android sẽ hỏi cho phép **Cài ứng dụng không rõ nguồn gốc** cho trình duyệt hoặc ứng dụng Tệp: bật cho lần này.
3. Nối điện thoại **cùng Wi-Fi** với laptop máy chủ.
4. Mở app **docscan**. Cho phép quyền camera khi được hỏi.
5. Chụp một trang, chỉnh góc, chọn **Xử lý**. Chờ 1 đến 3 phút.

Bản APK này là bản debug, nói chuyện với máy chủ qua HTTP không mã hóa, địa chỉ cố định lúc build (hiện `http://192.168.0.12:8000`). Nếu app báo **Mất kết nối**:

- Laptop máy chủ có đang chạy và cùng Wi-Fi không?
- Địa chỉ IP của laptop có đổi không (Wi-Fi khác, khởi động lại router)? Nếu đổi, người giữ máy chủ phải build lại APK (Cách B, bước B4) và gửi bản mới.
- Wi-Fi trường hoặc quán có thể chặn các máy nói chuyện với nhau. Dùng điểm phát Wi-Fi của một điện thoại.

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

Git bỏ qua `*.pt` và `*.pth`. Xin ba tệp từ người giữ (link: `<ĐIỀN LINK DRIVE CỦA NHÓM>`) và đặt đúng đường dẫn:

| Tệp | Đặt tại | SHA-256 bắt đầu bằng |
|---|---|---|
| NAFNet M4 | `models/retrain/m4_nafnet_all/best.pt` | `b9ff6d2a1a6e` |
| NAFNet M4 DocLayNet | `models/retrain/m4_doclaynet_selected/best.pt` | `f29d7f917435` |
| VietOCR | `models/ocr/esp32_stage4/best_vietocr.pth` | `77bc3964343d` |

Kiểm tra:

```powershell
Get-FileHash models/retrain/m4_nafnet_all/best.pt -Algorithm SHA256
```

Máy chủ đối chiếu SHA với `configs/research_assets.json` và từ chối chạy nếu lệch. Đừng sửa hay ghi đè các tệp này.

Các mô hình PP-OCR, UVDoc, SLANet được thư viện tự tải về `C:\Users\<tên>\.paddlex` lần chạy đầu, cần có mạng.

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

- Chép sang điện thoại rồi mở tệp (như Cách A).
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
| App báo mất kết nối | Cùng Wi-Fi? Máy chủ đang chạy? IP đúng? Tường lửa cho phép cổng 8000? |
| Máy chủ báo SHA không khớp, không chạy | Tệp trọng số sai bản. Tải lại từ nguồn nhóm, không sửa tệp |
| Máy chủ báo thiếu mô hình | Kiểm tra đường dẫn ở B2 |
| Lỗi lúc tìm dòng chữ | Kiểm tra `.venv-paddle` (Python 3.10) đã cài `paddle_det.txt` |
| Lần chạy đầu rất lâu | Đang tải mô hình về `.paddlex` và nạp bộ nhớ, đợi |
| Văn bản có ký tự `?` hoặc lỗi mã hóa khi chạy lệnh | Đặt `PYTHONUTF8=1` |
| Không cài được APK | Bật cài ứng dụng không rõ nguồn gốc. Gỡ bản cũ nếu khác chữ ký |

## Quy tắc khi làm việc chung

- Không commit `outputs/`, `data/`, `image_demo_test/`, `HANDOFF.md`, APK hay trọng số.
- Không sửa `src/dewarp.py`, `src/layout_doc.py`, `src/restore_model.py`, `src/deployed_vietocr.py`.
- Không thay `models/ocr/esp32_stage4/best_vietocr.pth` khi chưa đo đầu-cuối và chưa có đồng ý của chủ dự án.
- Chỉ đẩy lên bằng `git push origin publish/main:main`.
