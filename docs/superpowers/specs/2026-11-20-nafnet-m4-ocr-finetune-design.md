# Thiết kế fine-tune NAFNet M4 hướng tới OCR tiếng Việt

## Ý định

Fine-tune checkpoint NAFNet ENH-M4 đang dùng trong demo để phục hồi ảnh ESP32-CAM, giữ nét mảnh và dấu tiếng Việt, đồng thời không làm giảm đáng kể chất lượng trên ảnh tài liệu khác. Mục tiêu đo bằng cả PSNR/SSIM/LPIPS lẫn CER của cùng một pipeline OCR cố định.

## Hiện trạng đã đo

| Tập | M4 hiện tại | Ghi chú |
|---|---:|---|
| RealDAE | 26,49 dB / 0,9679 SSIM / 0,0501 LPIPS | 150 ảnh test theo báo cáo hiện có |
| DocAligner | 20,26 dB / 0,8633 / 0,1293 | Ảnh tài liệu chụp ngoài ESP32 |
| ESP32 | 17,08 dB / 0,8118 | Báo cáo hiện chưa có LPIPS cho tập này |
| ESP32 OCR | CER 13,55%; CER bỏ dấu 8,70%; chênh lệch 4,85 điểm % | M4 seed 0, 317 dòng trên 10 trang |
| ESP32 OCR, bản scan | CER 2,75% | Mốc tham chiếu, không phải mục tiêu thực tế của ảnh camera |

Model R0 chuyên ESP32 từng đạt CER 12,41% trong đánh giá cũ; M4 có độ tổng quát tốt hơn trên DocAligner. Bộ ESP32 10 trang đã được dùng để so sánh nhiều lần, vì vậy khi triển khai cần thu một tập trang mới để xác nhận kết quả cuối.

## Mục tiêu và ngưỡng

### Mục tiêu chất lượng ảnh

| Tập | M4 hiện tại | Mục tiêu sau fine-tune |
|---|---:|---:|
| RealDAE | 26,49 / 0,9679 / 0,0501 | PSNR ≥ 26,7 dB; SSIM ≥ 0,970; LPIPS ≤ 0,045 |
| DocAligner | 20,26 / 0,8633 / 0,1293 | PSNR ≥ 20,4 dB; SSIM ≥ 0,870; LPIPS ≤ 0,120 |
| ESP32 | 17,08 / 0,8118; LPIPS chưa đo | PSNR ≥ 17,5 dB; SSIM ≥ 0,830; LPIPS giảm ít nhất 10% so với M4 sau khi đo baseline |

Đây là mục tiêu thực nghiệm, không phải bảo đảm trước khi train. Nếu ưu tiên OCR làm một chỉ số ảnh giảm nhẹ, không chấp nhận vượt ngưỡng không suy giảm sau: RealDAE ≥ 26,0 dB / 0,958 SSIM; DocAligner ≥ 19,75 dB / 0,853; ESP32 ≥ 16,6 dB / 0,802. Đo LPIPS cho các tập còn thiếu trước khi áp dụng guardrail LPIPS.

### Mục tiêu OCR

- Mốc cải thiện tối thiểu trên test mới: accent-sensitive CER ≤ 12,5% (so với M4 13,55%).
- Mục tiêu OCR sử dụng được: CER ≤ 10,0%, CER bỏ dấu ≤ 7,0%, và chênh lệch full CER với CER bỏ dấu ≤ 4,0 điểm phần trăm.
- Mục tiêu kéo giãn: CER ≤ 5,0%; chỉ xem là mục tiêu tham vọng, không hứa đạt bằng phục hồi ảnh đơn lẻ.
- Đọc bằng đúng một checkpoint VietOCR cố định, cùng crop dòng, căn chỉnh, chuẩn hóa Unicode NFC và quy tắc tính CER. Báo cáo thêm WER, exact-line accuracy, CER theo trang, và lỗi dấu được kiểm tra trên các dòng gán nhãn.

### Chia dữ liệu và kết luận

- Train/validation/test phải tách theo trang và phiên chụp; không để patch hoặc ảnh tổng hợp từ cùng trang lọt sang split khác.
- Tập ESP32 hiện tại trở thành development/reference set. Thu ít nhất 10 trang mới (khuyến nghị ≥20 trang và ≥500 dòng) cho test cuối, giữ nhãn ngoài vòng chọn checkpoint.
- Chọn checkpoint trên validation theo CER dưới các guardrail chất lượng ảnh; không chọn chỉ theo PSNR. Báo cáo paired delta CER và bootstrap theo trang 95% CI trên test mới.
- Dùng ít nhất 3 seed cho cấu hình cuối. Khi dùng OCR feature loss, kiểm tra thêm bằng reader cố định thứ hai hoặc audit thủ công các lỗi dấu để tránh tối ưu riêng cho VietOCR.

## Phương án

1. **Fine-tune M4 hiện có, ưu tiên OCR và giữ guardrail ảnh — khuyến nghị.** Dùng `models/retrain/m4_nafnet_all/best.pt`, tăng trọng số mẫu ESP32, thử loss nét mảnh và OCR feature loss nhỏ. Giữ kiến trúc NAFNet width 32, chi phí inference hiện tại và khả năng tổng quát của M4.
2. **Fine-tune M4L width 64.** Có điểm PSNR/SSIM/LPIPS cao hơn trên một số báo cáo RealDAE và synthetic, nhưng tốn tài nguyên hơn và chưa có bằng chứng CER ESP32 tốt hơn.
3. **Đổi sang mô hình tạo sinh/SR.** Có thể làm chữ trông sắc hơn khi thiếu thông tin, nhưng có rủi ro tạo nét hoặc dấu không có trong ảnh; cũng tăng độ trễ và thay đổi lớn hơn phạm vi fine-tune.

Chọn phương án 1 vì mục tiêu hiện tại là cải thiện M4 đang dùng, với CER là tiêu chí chính và các chỉ số ảnh là ràng buộc/đồng mục tiêu.

## Thiết kế đề xuất

- Khởi tạo run mới từ M4 bằng `--init-ckpt`, không dùng `--resume`; fine-tune với AdamW, learning rate thử `1e-5` và `3e-5`, crop 192, batch 16, 2.000 bước sàng lọc, warmup 100, đánh giá mỗi 250 bước. Chỉ kéo dài tối đa 4.000 bước nếu validation còn cải thiện.
- Bắt đầu từ loss hiện có `L1 + 0,2 × (1 − SSIM)`. Ablation riêng: thêm Sobel edge loss; thêm OCR feature loss của VietOCR với trọng số nhỏ (`0,01` và `0,03`). Giữ run loss ảnh thuần làm đối chứng.
- Thử tỷ trọng lấy mẫu ESP32:RealDAE = 2:1 và xác suất suy biến tổng hợp `0,15`; chỉ train từ split train. So sánh trên validation theo các mức blur, noise, low-light và mixed degradation.
- Script hiện có lưu checkpoint tốt nhất theo PSNR; khi fine-tune cần đánh giá các snapshot trên OCR validation và chọn checkpoint theo CER với guardrail PSNR/SSIM/LPIPS. `OCRFeatureLoss` hiện là L1 khoảng cách feature VGG19 của VietOCR giữa ảnh ra và ảnh chuẩn; nó không trực tiếp đảm bảo chuỗi ký tự đúng.

## Ngoài phạm vi

- Không fine-tune VietOCR trong cùng thí nghiệm.
- Không thay đổi pipeline nắn trang, crop dòng hay OCR khi so sánh model phục hồi.
- Không thêm GAN/adversarial hoặc mục tiêu làm nét thuần thị giác.
- Không dùng kết quả test hiện có để chọn loss, hyperparameter hoặc checkpoint.

## Tài liệu tham khảo

- Zyrek & Kawulok, [Task-driven single-image super-resolution reconstruction of document scans](https://arxiv.org/abs/2407.08993): kết hợp loss tương đồng ảnh và mục tiêu liên quan nhận dạng; hiệu quả tác vụ có thể cải thiện dù PSNR không phải chỉ số duy nhất.
- Zhang et al., [Diffusion-based Blind Text Image Super-Resolution](https://openaccess.thecvf.com/content/CVPR2024/papers/Zhang_Diffusion-based_Blind_Text_Image_Super-Resolution_CVPR_2024_paper.pdf): đánh giá text fidelity bằng metric nhận dạng bên cạnh PSNR/LPIPS.
