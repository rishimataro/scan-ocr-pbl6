# PBL6 — Fine-tune VietOCR trên V17 và so sánh checkpoint

## Notebook

- `01_VietOCR_continue_V17_Colab.ipynb`: fine-tune tiếp từ checkpoint VieBookRead trên tập train V17, đánh giá trong quá trình train trên V17 validation, rồi lưu artifacts Stage 2 vào Drive.
- `02_Compare_VietOCR_stages_Colab.ipynb`: inference-only comparison giữa checkpoint VieBookRead và checkpoint V17 trên toàn bộ V17 validation pack, cùng toàn bộ VieBookRead validation nếu ZIP đó có sẵn. Notebook lưu `cross_domain_metrics.csv` và `cross_domain_predictions.csv` trong thư mục Stage 2.

## Cấu trúc Drive cần có

Drive root trong Colab:

`/content/drive/MyDrive/PBL6/vietocr_scan/datasets`

Checkpoint Stage 1 được notebook so sánh dùng cố định:

`trained_vietocr/viebookread_cont_from_epoch008_v1/`

- `config_inference.yml`
- `best_vietocr.pth`

Output Stage 2 mà notebook so sánh yêu cầu:

`trained_vietocr/v17_stage2/v17_ft_from_viebookread_e10_v1/`

- `config_inference.yml`
- `best_vietocr.pth`
- `v17_validation_pack.zip`
- `run_metadata.json`

Notebook 02 kiểm tra các artifacts trên và xác nhận metadata Stage 2 trỏ tới checkpoint Stage 1 dự kiến (bao gồm SHA-256 nếu metadata có trường này). Nếu thiếu file hoặc checkpoint nguồn không khớp, notebook dừng và báo đường dẫn/vấn đề.

Để đánh giá giữ kiến thức trên miền sách, có thể thêm ZIP tại:

`/content/drive/MyDrive/PBL6/vietocr_scan/datasets/vietocr_line_data.zip`

ZIP cần có `val_annotation.txt` và các ảnh tương ứng. Notebook chỉ dùng annotation và ảnh validation; không sử dụng train split để chấm. Nếu ZIP không tồn tại hoặc thiếu validation annotation, notebook vẫn đánh giá V17 và bỏ qua miền sách.

Notebook 01 còn lưu các artifact phục vụ resume và audit trong thư mục Stage 2:

- checkpoints/epoch_weights/epoch_NNN.pth: weights sau từng epoch
- checkpoints/latest_training_state.pth: model, optimizer, scheduler và RNG sau epoch gần nhất
- logs/train.log, epoch_metrics.jsonl: log và metric theo epoch
- config_training.yml, config_inference.yml, run_config.json
- baseline_validation_metrics.json, best_validation_metrics.json và prediction CSV

Toàn bộ snapshot ảnh và nhãn gốc V17 được giữ tại data_snapshots/v17-fca3a0b7.zip; cache Hugging Face cũng nằm trong PBL6/vietocr_scan/datasets/.huggingface_cache. Sau khi Colab ngắt, mount lại Drive và chạy notebook từ đầu, giữ nguyên RUN_ID và cấu hình để tiếp tục từ epoch hoàn tất gần nhất. Snapshot V17 được pin tại commit fca3a0b7b401653328aad96fa7f414f1e3dbcd47.

## Quy trình

1. Chạy Notebook 01 trên Colab để fine-tune V17 và lưu run vào thư mục Stage 2 ở trên.
2. Xác nhận đủ bốn artifacts trong thư mục Stage 2.
3. Chạy Notebook 02 để tính CER/WER trên mọi dòng validation và xuất các file CSV.
4. So sánh hai mô hình theo từng miền. V17 validation đo miền chứng từ; VieBookRead validation theo dõi xu hướng giữ khả năng đọc sách.

Notebook 02 không huấn luyện model. Không dùng train split cho đánh giá. VieBookRead có pseudo-label nên điểm CER/WER ở miền sách chỉ mang tính tham khảo; đánh giá mục tiêu cuối của PBL6 cần một test set ESP32-CAM tách riêng với nhãn được kiểm tra thủ công. Các tập validation không bảo đảm đạt độ chính xác trên 90% ở dữ liệu triển khai.

## Dataset và giấy phép

V17 có thể được dùng trong fine-tuning theo notebook 01, nhưng tập validation của nó chỉ dùng để chọn/đánh giá model. Trước khi chia sẻ dữ liệu, nhãn, checkpoint hoặc sản phẩm phái sinh, hãy đọc điều khoản giấy phép của dataset liên quan. Trường giấy phép `other` không đồng nghĩa với quyền phân phối lại; chỉ chia sẻ nếu điều khoản gốc cho phép.
