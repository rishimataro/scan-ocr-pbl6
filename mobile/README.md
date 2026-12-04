# docscan — ứng dụng quét tài liệu (F03)

App Flutter của F03 có các chức năng sau:
- chụp trang, hiện viền trang trực tiếp;
- tự cắt trang và cho người dùng chỉnh 4 góc;
- gửi ảnh gốc kèm 4 góc lên máy chủ GPU `/api/v1`;
- cảnh báo chất lượng ảnh trước khi xử lý;
- nhận file Word.

Đặc tả nằm trong `specs/003-scan-to-word/`.

## Chạy app

```powershell
flutter run --dart-define=SCAN_API_BASE=https://<may-chu-gpu>/api/v1
```

Khi chạy trên emulator Android mà không truyền `SCAN_API_BASE`, app dùng địa chỉ mặc định `http://10.0.2.2:8000/api/v1`.

## Test

```powershell
flutter analyze
flutter test
```

### Test OpenCV (`test/crop/corner_detector_test.dart`)

`opencv_dart` 1.x build thư viện native `dartcv` khi build app cho Android/iOS. `flutter test` trên máy tính không có thư viện này. Vì vậy các test OpenCV sẽ **SKIP**, kèm lý do, khi chưa đặt `DARTCV_LIB_PATH`. Các test hình học thuần Dart vẫn luôn chạy.

Cách chạy đủ trên Windows:

1. Tạo một project Flutter tạm có platform Windows, thêm `opencv_dart: 1.4.5`, rồi chạy `flutter build windows`. Bước build sẽ tải OpenCV SDK khoảng 100 MB.
2. Lấy thư mục `build\windows\x64\runner\Release`. Thư mục này chứa `dartcv.dll` và các DLL FFmpeg đi kèm.
3. Chạy test:

```powershell
$env:PATH = "<Release>;$env:PATH"; $env:DARTCV_LIB_PATH = "<Release>\dartcv.dll"; flutter test test/crop/corner_detector_test.dart
```

Fixture của test do `scripts/make_crop_fixtures.py` sinh ra. Script này cũng ghi lại kết quả của `src/dewarp.py:find_page_quad`, nên test kiểm được bản Dart có cho cùng kết quả với bản Python hay không.

### Test trên điện thoại thật (`integration_test/crop_latency_test.dart`)

Test này đo SC-005 (độ trễ cập nhật viền ≤ 0,1 s) và SC-006 (hiện ảnh đã cắt ≤ 1 s sau khi bấm chụp). Nó cần camera thật hướng vào một trang giấy:

```powershell
flutter test integration_test/crop_latency_test.dart -d <device-id>
```

Kết quả in ra dòng `F03_LATENCY {...}`. Chép dòng đó vào `outputs/f03/` làm bằng chứng.
