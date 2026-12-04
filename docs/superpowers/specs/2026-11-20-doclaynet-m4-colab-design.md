# Thiết kế Colab fine-tune NAFNet M4 trên DocLayNet

## Mục tiêu

Đóng gói checkpoint NAFNet M4 hiện có và DocLayNet paired LR/HR lên Drive; tạo notebook workflow có thể tiếp tục fine-tune trên Google Colab, lưu checkpoint bền vững vào Drive, và đánh giá trên test split chưa dùng để chọn model.

## Hiện trạng đã xác nhận

- Checkpoint duy nhất đang có trong repo: `models/retrain/m4_nafnet_all/best.pt`, 27.326.783 bytes, NAFNet width 32, 6.816.611 tham số. Có `config.json` cùng run. M4L từng có metric báo cáo tốt hơn, nhưng checkpoint M4L không hiện diện trong workspace/Drive search; dùng M4 làm điểm khởi đầu tái lập được.
- `data/DocLayNet` có 2.800 PNG, xấp xỉ 1.017.054.607 bytes: 1.000 cặp train, 200 cặp val, 200 cặp test. Mỗi split hiện có `HR/` và `LR/`; file names khớp đủ cặp. Ảnh mẫu HR/LR đều 1025×1025 RGB.
- `src/train_restore.py::load_pairs` hiện nhận `root/{train,val}/{inp,gt}` hoặc `root/patches/{train,val}/{esp,scan}`; không nhận trực tiếp `Train Set/LR` và `Train Set/HR`. Notebook prepare phải tạo cấu trúc staging tương thích, không sửa bản gốc.
- DocLayNet trong thư mục này có ảnh paired nhưng không có transcription OCR. Có thể đo PSNR/SSIM/LPIPS; không thể tính CER từ riêng dataset này. Đánh giá OCR cần một bộ Vietnamese/ESP32 có ground-truth text giữ ngoài train.

## Mục tiêu đo được

Trên DocLayNet Test (200 cặp), so checkpoint M4 với fine-tune bằng cùng preprocessing:

- PSNR tăng ít nhất 0,2 dB trên trung bình và không giảm quá 0,2 dB ở từng nhóm trang.
- SSIM tăng hoặc giữ trong 0,002 so với M4.
- LPIPS giảm ít nhất 5% so với M4.
- Báo cáo số đo per-page, mean/median, seed và bootstrap CI; không dùng Test để chọn checkpoint.

Các mục tiêu này là cổng kỳ vọng, không phải cam kết trước khi chạy. Fine-tune chỉ trên DocLayNet không đảm bảo cải thiện CER tiếng Việt; CER phải được đo riêng trên bộ OCR có transcription.

## Phương án

1. **Fine-tune trực tiếp từ cặp DocLayNet LR→HR — khuyến nghị.** Tận dụng 1.000 cặp train và 200 val đã có, giữ độ phân giải/kích thước tương ứng. Bắt đầu với loss ảnh đang dùng (L1 + 0,2 × (1−SSIM)); thử OCR feature loss/edge loss như ablation riêng.
2. **Dùng HR-only và tự sinh suy giảm.** Dùng nếu LR/HR lệch kích thước hoặc không còn căn chỉnh. Bất lợi là mô phỏng suy giảm có thể không khớp pair LR trong thư mục.
3. **Train từ đầu hoặc chuyển sang M4L.** Không chọn lúc đầu: checkpoint M4 là artifact duy nhất sẵn có; train từ đầu tốn dữ liệu/thời gian hơn và M4L chưa có trọng số để nạp.

## Thiết kế notebook

- `00_Prepare_DocLayNet_for_Colab.ipynb`: xác thực Drive API theo folder ID, kiểm tra bundle/checksum, split, basename, kích thước, kênh ảnh và cặp lỗi; giải nén dataset vào `/content`; stage LR→`inp`, HR→`gt` với `train/val/test` canonical layout. Không dùng Test để huấn luyện.
- `01_Finetune_NAFNet_M4_DocLayNet.ipynb`: strict-load M4 width 32 qua `--init-ckpt`; khởi tạo optimizer/scheduler mới; chạy LR sweep `1e-5`, `3e-5`, batch 16, crop 192, 2.000 bước sàng lọc, eval mỗi 250 bước; đồng bộ `last.pt`, `best.pt`, logs và config lên Drive. Chạy ba seed cho LR đã chọn; resume kiểm tra run signature.
- `02_Evaluate_NAFNet_M4_DocLayNet.ipynb`: nạp một checkpoint đã khóa, so với ảnh LR và M4 trên DocLayNet Test; xuất PSNR/SSIM/LPIPS per-image, mean và paired bootstrap. Test chỉ mở sau khi khóa model/config.
- `03_Evaluate_Vietnamese_OCR_Regression.ipynb` (bước OCR riêng): chạy M4 và candidate trên bộ ESP32/Vietnamese có transcript và page-disjoint split; giữ VietOCR cố định, report CER có dấu/bỏ dấu, WER, exact-line accuracy. Không dùng DocLayNet để tuyên bố CER.

## Drive layout

Trong folder đích `PBL6`, tạo `NAFNet_M4_DocLayNet_Finetune/` với `model/`, `source/`, `dataset/`, `plan/`. Upload checkpoint/config, bundle mã nguồn có chọn lọc, và 11 binary shard nối lại thành archive DocLayNet nguyên vẹn (90 MiB mỗi shard, dưới giới hạn 100 MiB/file của connector), cùng README/manifest và kế hoạch notebook. Không ghi đè `vietocr_scan`.

Upstream DocLayNet nêu license CDLA-Permissive-1.0; thư mục local không có license/readme đi kèm, do đó bundle phải giữ attribution/citation link và ghi rõ đây là bản LR/HR tại workspace.

## Rủi ro và điều kiện

- Test leakage: chỉ validation được dùng để xếp hạng checkpoint; test split đóng đến bước notebook đánh giá.
- Pair incompatibility: preflight phải xác nhận tất cả cặp cùng basename/kích thước; lỗi thì dừng, không resize ngầm.
- OCR claim: không có ground-truth text trong DocLayNet; không suy luận OCR tốt hơn từ PSNR/SSIM.
- Khác biệt domain: DocLayNet có dạng tài liệu đa dạng, còn Vietnamese ESP32 camera degradation khác; luôn giữ OCR regression set riêng.

## Tài liệu tham khảo

- [DocLayNet dataset card](https://huggingface.co/datasets/docling-project/DocLayNet): splits và license CDLA-Permissive-1.0.
- [DocLayNet official repository](https://github.com/DS4SD/DocLayNet).
