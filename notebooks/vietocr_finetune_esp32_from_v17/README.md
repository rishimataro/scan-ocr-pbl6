# VietOCR ESP32 fine-tuning từ checkpoint V17

Workflow gồm notebook đóng gói dataset trên Windows, notebook fine-tune/resume trên Colab và notebook đánh giá sau huấn luyện. Không cần tải checkpoint mặc định của VietOCR.

## Artifact cần có trên Drive

Notebook 00 tạo file:

`data/n2_ocr_lines_v1_for_drive.zip`

Tải ZIP lên đúng vị trí:

`MyDrive/PBL6/vietocr_scan/datasets/data_snapshots/esp32_n2_ocr_lines_v1.zip`

Checkpoint Stage 2 V17 tốt nhất phải có sẵn tại:

`MyDrive/PBL6/vietocr_scan/datasets/trained_vietocr/v17_stage2/v17_ft_from_viebookread_e10_v1/`

Notebook sẽ kiểm tra `best_vietocr.pth`, `config_inference.yml`, metrics, run metadata, run config và `v17_validation_pack.zip`. Nếu thiếu hoặc hash không khớp, notebook dừng để tránh dùng nhầm checkpoint.

## Thứ tự chạy

1. Mở `00_Package_n2_ocr_lines.ipynb` trong Jupyter trên máy Windows có dataset ở `E:\SEM7\pbl6-esp32-vn-ocr\document-enhancement\data\n2_ocr_lines`. Chạy các cell, kiểm tra ZIP và SHA-256 được in ở cuối.
2. Tải ZIP vừa tạo lên Drive theo đường dẫn ở trên. Notebook 01 không truy cập được ổ E: của máy Windows.
3. Mở `01_VietOCR_finetune_ESP32_from_V17_Colab.ipynb` trong Colab, bật GPU, kết nối cùng tài khoản Drive và chạy từ đầu. Lần chạy đầu đánh giá baseline V17 trên ESP32 validation rồi fine-tune. Các epoch hoàn tất được lưu trên Drive.
4. Nếu Colab ngắt, mở lại notebook 01 và chạy từ đầu với cùng `RUN_ID = 'esp32_n2_from_v17_v1'`. Notebook xác minh cấu hình/hash rồi tiếp tục từ `checkpoints/latest_training_state.pth`. State được ghi sau mỗi epoch hoàn tất; tiến độ giữa epoch gần nhất có thể phải chạy lại.
5. Sau khi notebook 01 hoàn tất, chạy `02_Evaluate_ESP32_V17_vs_Stage3_Colab.ipynb`. Nó so sánh Stage 2 với checkpoint tốt nhất Stage 3 trên test ESP32 và validation V17.

## Dữ liệu và cách chọn checkpoint

- Dataset gồm 986 train, 185 validation và 317 test dòng gốc; mỗi dòng có ba biến thể ảnh (`esp_1a`, `esp_raw`, `scan`).
- Train dùng 2.958 crops; validation dùng 555 crops. Test có 951 crops nhưng chỉ 317 dòng độc lập. Ba ảnh của cùng dòng có tương quan, vì vậy báo cáo có metric aggregate và từng variant.
- Notebook đóng gói kiểm tra nhãn khớp giữa các biến thể, ảnh tồn tại/đọc được, ID và trang không giao giữa các split, đồng thời lưu SHA-256 từng file.
- Notebook Stage 3 `01` chỉ đọc annotation train/validation và chỉ giải nén ảnh của hai split đó. Cấu hình Stage 3 cũ giới hạn nhãn 120 ký tự; notebook đánh giá `02` vì vậy không bao gồm 10 dòng test dài hơn 120.
- Vocab/kiến trúc được giữ nguyên theo Stage 2. Dataset hiện tại có 0 dòng OOV so với vocab, nên lỗi ký tự bị thiếu là lỗi nhận dạng chứ không cần mở rộng output vocabulary.
- Learning rate khởi đầu `1e-6`, tối đa 8 epoch, batch 8, early stopping sau 2 epoch không giảm validation CER. Đây là điểm khởi đầu bảo thủ cho dataset nhỏ, không phải cam kết đạt chính xác trên 90%.
- `label_check.json` ghi CER 0.0136 trên mẫu được rà soát; nhãn pseudo-GT vẫn có thể còn lỗi. Nên xem lại các lỗi lớn trước khi kết luận chất lượng.

## Artifact được lưu

Training lưu tại:

`MyDrive/PBL6/vietocr_scan/datasets/trained_vietocr/esp32_stage3/esp32_n2_from_v17_v1/`

Bao gồm `checkpoints/epoch_weights/epoch_NNN.pth`, `checkpoints/latest_training_state.pth`, `best_vietocr.pth`, config, log, metrics, validation predictions và metadata. Notebook đánh giá ghi metrics theo variant, CSV dự đoán và CSV các mẫu bị loại vào thư mục `results/` của run Stage 3.

## Stage 4 — fine-tune cho dòng dài và ký tự bị bỏ sót

Sau khi Stage 3 hoàn tất, chạy `03_VietOCR_long_line_finetune_from_Stage3_Colab.ipynb` trên Colab GPU. Notebook này tiếp tục từ đúng `best_vietocr.pth` của Stage 3 và tạo run riêng tại:

`MyDrive/PBL6/vietocr_scan/datasets/trained_vietocr/esp32_stage4/esp32_n2_long_from_stage3_v1/`

Stage 4 đưa toàn bộ nhãn train/validation hiện có vào run (kể cả nhãn trên 120 ký tự), giữ nguyên vocab, tăng giới hạn decode lên 160, và dùng `image_max_width=1408` để giảm co ngang các dòng rộng. Checkpoint epoch, state resume, log và metrics đều được ghi trên Drive. Nếu Colab ngắt, chạy lại notebook 03 từ đầu với cùng `RUN_ID` để resume.

Chạy `04_Evaluate_LongLine_Stage3_vs_Stage4_Colab.ipynb` sau khi train. Notebook so sánh Stage 3 ở decode 128 và 160 với Stage 4 ở width 1408/decode 160, chấm đủ 951 test crops thuộc 317 dòng mà không loại câu dài, rồi kiểm tra V17 validation retention. Metrics và predictions nằm trong thư mục `results/` của Stage 4.

Dataset hiện chỉ có 39 dòng validation dài từ 100 ký tự trở lên và 10 dòng test trên 120 ký tự; xem long-line metrics cùng mẫu lỗi thủ công. Nếu muốn nhận dạng câu dài hơn 140 ký tự, cần bổ sung các crop/nhãn dài hơn vào một dataset mới.
