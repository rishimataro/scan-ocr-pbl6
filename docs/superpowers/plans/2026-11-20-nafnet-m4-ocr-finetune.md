# Kế hoạch fine-tune NAFNet M4 cho OCR tiếng Việt

> **For agentic workers:** Dùng `superpowers:executing-plans` hoặc `superpowers:subagent-driven-development` khi người dùng yêu cầu thực thi kế hoạch này. Mỗi task bên dưới cần giữ test mới độc lập với train và validation.

**Goal:** Fine-tune NAFNet ENH-M4 để giảm CER tiếng Việt trên ảnh ESP32-CAM, vẫn giữ chất lượng ảnh tài liệu tổng quát.

**Architecture:** Giữ NAFNet width 32 và khởi tạo từ checkpoint M4 tốt nhất. Sàng lọc các loss bằng train/validation hiện có, chọn checkpoint theo CER validation dưới guardrail chất lượng ảnh, rồi xác nhận một lần trên tập trang mới.

**Tech Stack:** PyTorch, OpenCV, NAFNet, VietOCR `vgg_transformer`, `src/train_restore.py`, `src/restore_eval.py`, `src/n2_eval.py`.

**Spec:** `docs/superpowers/specs/2026-11-20-nafnet-m4-ocr-finetune-design.md`

## Global Constraints

- Mốc M4 ESP32 hiện tại: 13,55% CER, 8,70% CER bỏ dấu, chênh lệch 4,85 điểm %; bản scan tham chiếu 2,75%.
- Mốc M4 ảnh: RealDAE 26,49 dB / 0,9679 / 0,0501; DocAligner 20,26 / 0,8633 / 0,1293; ESP32 17,08 / 0,8118.
- Chia dữ liệu theo trang và phiên chụp; test cuối không dùng để chọn checkpoint hoặc tham số.
- Giữ cố định OCR, crop, căn chỉnh ảnh, chuẩn hóa Unicode và công thức metric giữa các model.
- Dùng NAFNet width 32, checkpoint `models/retrain/m4_nafnet_all/best.pt`, và run output mới; không ghi đè checkpoint cũ.
- Không dùng GAN/adversarial hoặc làm sắc nét tự do có thể bịa nét chữ.

## Review Focus

- Trùng trang/ảnh tổng hợp giữa train, validation, test — kiểm tra manifest theo page ID và nguồn trước khi train.
- OCR validation lệch tọa độ crop hoặc Unicode — xác nhận cùng line IDs, bounding boxes và NFC trên baseline/candidate.
- Mất dấu tiếng Việt — theo dõi CER bỏ dấu và audit lỗi dấu trên các trang validation.
- Tối ưu riêng cho VietOCR feature loss — kiểm tra reader cố định thứ hai hoặc audit thủ công.
- Checkpoint bị chọn theo PSNR dù CER validation xấu hơn — chọn bằng CER dưới các ngưỡng ảnh, không theo `best.pt` PSNR đơn lẻ.

---

### Task 1: Đóng băng split và tái lập baseline

**Files:**
- Create: `data/processed/nafnet_m4_ocr/splits.json`
- Create: `reports/results/nafnet_m4_ocr/baseline.json`
- Reuse: `src/restore_eval.py`, `src/n2_eval.py`, `src/eval_sets.py`

**Interfaces:**
- Consumes: cặp ảnh ESP32, RealDAE, DocAligner và checkpoint M4.
- Produces: manifest page-disjoint, metric baseline có checkpoint/OCR hash và CER theo trang.

- [ ] Xác nhận train/validation không giao trang; đánh dấu 10 trang ESP32 test hiện có là development/reference vì đã được dùng trong các báo cáo.
- [ ] Thu ít nhất 10 trang ESP32 mới cho test cuối; mục tiêu ≥20 trang và ≥500 dòng. Nếu chưa thu được, ghi rõ rằng kết luận chỉ là validation/reference, chưa phải test độc lập.
- [ ] Tính lại PSNR/SSIM/LPIPS cho M4 trên từng tập, bổ sung LPIPS ESP32; tính CER, CER bỏ dấu, WER và exact-line accuracy bằng OCR cố định.
- [ ] Lưu manifest file, page ID, OCR checkpoint hash, image checkpoint hash và metric script/config trong `baseline.json`.

### Task 2: Bổ sung chọn checkpoint theo OCR validation

**Files:**
- Create: `src/finetune_restore_eval.py`
- Create: `tests/test_finetune_restore_eval.py`
- Modify: `src/train_restore.py` chỉ khi cần xuất snapshot ổn định theo chu kỳ hiện có.

**Interfaces:**
- Consumes: snapshot checkpoint, validation image pairs, line annotations, VietOCR config.
- Produces: PSNR/SSIM/LPIPS, CER/WER và bảng chọn candidate theo ngưỡng trong design spec.

- [ ] Viết test cho việc đọc manifest, ghép đúng snapshot với page/line IDs, và từ chối split có page overlap.
- [ ] Chạy test để xác nhận các case lỗi bị phát hiện.
- [ ] Tạo evaluator tái sử dụng hàm phục hồi/OCR hiện có; giữ cùng crop, căn chỉnh, NFC và metric với baseline.
- [ ] Xếp hạng candidate theo CER validation thấp nhất trong nhóm đạt guardrail ảnh; lưu delta so với M4 và giải thích nếu không candidate nào đạt.
- [ ] Chạy test evaluator và xác nhận không nạp nhãn test mới trong đường chọn checkpoint.

### Task 3: Sàng lọc fine-tune và loss ablation

**Files:**
- Create: `reports/results/nafnet_m4_ocr/configs/`
- Create: `reports/results/nafnet_m4_ocr/runs/`
- Reuse: `src/train_restore.py`

**Interfaces:**
- Consumes: M4 checkpoint, train/validation splits ở Task 1.
- Produces: các run tái lập, config, log, snapshots mỗi 250 bước và báo cáo validation.

- [ ] Chạy đối chứng không fine-tune và 2 cấu hình learning rate `1e-5`, `3e-5`; khởi tạo bằng `--init-ckpt`, 2.000 bước, warmup 100, crop 192, batch 16.
- [ ] Dùng tỷ trọng lấy mẫu ESP32:RealDAE = 2:1, `--synth 0.15`; chỉ đọc train. Kéo dài tối đa 4.000 bước nếu CER validation còn giảm mà guardrail ảnh đạt.
- [ ] Với LR tốt hơn, chạy ablation loss ảnh thuần; loss ảnh + Sobel (`--edge-w`); loss ảnh + OCR feature (`--ocr-loss` lần lượt 0.01 và 0.03); giữ trọng số SSIM 0.2.
- [ ] Log độ lớn từng thành phần loss, seed, checkpoint nguồn, checksum VietOCR, data weights và lệnh train.
- [ ] Đánh giá snapshot mỗi 250 bước trên validation. Chọn cấu hình theo CER validation dưới guardrail, không theo PSNR `best.pt`.

### Task 4: Xác nhận cấu hình tốt nhất qua nhiều seed

**Files:**
- Create: `reports/results/nafnet_m4_ocr/seed_summary.csv`
- Create: `reports/results/nafnet_m4_ocr/selected_config.json`

**Interfaces:**
- Consumes: cấu hình đứng đầu từ Task 3.
- Produces: ba checkpoint seed, mean ± SD cho metric ảnh/OCR, config đã khóa.

- [ ] Train lại cấu hình tốt nhất bằng 3 seed khác nhau; lưu mọi checkpoint vào thư mục run mới.
- [ ] Đạt cổng tối thiểu validation: CER ≤12,5%, CER bỏ dấu ≤8,70%, chênh lệch full-minus-stripped ≤4,85 điểm %.
- [ ] Mục tiêu OCR: CER ≤10,0%, CER bỏ dấu ≤7,0%, chênh lệch dấu ≤4,0 điểm %.
- [ ] Mục tiêu ảnh: RealDAE ≥26,7 dB / 0,970 / LPIPS ≤0,045; DocAligner ≥20,4 / 0,870 / ≤0,120; ESP32 ≥17,5 / 0,830 và LPIPS giảm ≥10% so với baseline.
- [ ] Không đạt mục tiêu thì báo cáo số đo thực tế; không nới ngưỡng sau khi xem test cuối.

### Task 5: Đánh giá test mới và đóng gói kết quả

**Files:**
- Create: `reports/results/nafnet_m4_ocr/final_report.md`
- Create: `reports/results/nafnet_m4_ocr/test_predictions.csv`
- Create: `reports/results/nafnet_m4_ocr/page_bootstrap.json`

**Interfaces:**
- Consumes: selected checkpoint, test mới chưa dùng, baseline M4, OCR cố định.
- Produces: so sánh paired M4/candidate, độ bất định theo trang và quyết định đạt/không đạt.

- [ ] Khóa checkpoint/config trước khi mở nhãn test; chạy một lần trên test mới.
- [ ] Tính paired delta CER và bootstrap 95% CI theo trang; báo cáo mọi trang, không chỉ trung bình dòng.
- [ ] Báo cáo PSNR/SSIM/LPIPS, CER đầy đủ/bỏ dấu, WER, exact-line accuracy, latency và số trang/dòng.
- [ ] Audit thủ công các lỗi thay đổi dấu và kiểm tra bằng reader cố định thứ hai nếu dùng OCR feature loss.
- [ ] Chấp nhận cho OCR nếu test mới CER ≤10% (hoặc tối thiểu ≤12,5%) và CI paired cải thiện so với M4; đồng thời đạt guardrail ảnh. Nếu test quá nhỏ khiến CI cắt qua 0, kết luận là chưa đủ bằng chứng.

## Tài liệu tham khảo

- [Task-driven single-image super-resolution reconstruction of document scans](https://arxiv.org/abs/2407.08993)
- [Diffusion-based Blind Text Image Super-Resolution, CVPR 2024](https://openaccess.thecvf.com/content/CVPR2024/papers/Zhang_Diffusion-based_Blind_Text_Image_Super-Resolution_CVPR_2024_paper.pdf)
