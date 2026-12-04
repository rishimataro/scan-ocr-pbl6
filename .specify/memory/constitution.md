<!--
Sync Impact Report
- Version change: 1.1.0 → 1.2.0 (MINOR: bỏ điều khoản GPU trả phí vừa thêm ở 1.1.0; không bỏ nguyên tắc nào)
- Modified principles:
  - V. Riêng tư, bảo mật và quyền dữ liệu: bỏ điều kiện gửi ảnh tới máy chủ GPU thuê từ xa
    (người dùng loại bỏ phương án Modal, 2026-12-05); giữ quy tắc token/secret
  - VI. Thực tế tài nguyên: trở lại "MUST NOT tự khởi chạy job trả phí"; bỏ phần GPU trả phí từ xa
  - I. giữ nguyên điều khoản "huấn luyện thêm có giới hạn" của 1.1.0 (người dùng 2026-12-05 tạm bỏ qua
    phương án huấn luyện; điều khoản chỉ cho phép khi có yêu cầu riêng được duyệt)
- Added sections: none
- Removed sections: none (gạch đầu dòng Modal trong Technology & Data Constraints được bỏ)
- Templates checked: .specify/templates/{spec,plan,tasks}-template.md không cần sửa
- Dependent artifacts: specs/003-scan-to-word FR-017 giữ "không fine-tune" cho F03 (không mâu thuẫn)
- Deferred TODOs: người dùng xác nhận yêu cầu đề tài gốc có cấm fine-tune hay không (chưa truy xuất được)
-->
# Constitution — Hệ thống số hóa tài liệu thông minh ứng dụng học sâu (VietOCR + NAFNet_M4)

## Core Principles

### I. Bảo toàn tài sản nghiên cứu

- Checkpoint, dataset, annotation, notebook và kết quả thực nghiệm là read-only. MUST NOT xóa,
  di chuyển hay ghi đè; mọi phiên bản mới là file mới có hash.
- Kiến trúc và trọng số VietOCR và NAFNet_M4 MUST NOT bị thay đổi hay fine-tune trong mọi
  feature, trừ khi có yêu cầu huấn luyện riêng được người dùng phê duyệt rõ ràng.
- Huấn luyện thêm có giới hạn (được người dùng cho phép 2026-12-05) MUST thỏa tất cả:
  - có yêu cầu huấn luyện riêng, được duyệt, ghi mục tiêu, dữ liệu, hạn mức chi phí và tiêu chí nhận;
  - giữ nguyên kiến trúc, bộ ký tự và cấu hình đầu vào của mô hình gốc;
  - trọng số mới là file mới có hash; trọng số gốc (VietOCR Stage 3, NAFNet M4/M4d) giữ nguyên
    và luôn được báo cáo làm mốc so sánh;
  - chỉ thay mô hình đang phục vụ khi đạt tiêu chí nhận trên tập test độc lập đã khóa (Principle III),
    và sau khi spec của feature liên quan được sửa tương ứng;
  - dữ liệu huấn luyện có quyền rõ; dữ liệu chưa rõ quyền chỉ cho ra mô hình dùng nghiên cứu.
- Hệ thống đang phục vụ MUST kiểm SHA-256 trọng số với manifest nghiên cứu và từ chối chạy nếu lệch.
- MUST NOT thay bộ nhận dạng bằng dịch vụ OCR/AI thương mại. Mô hình khác chỉ được dùng để so sánh.

Lý do: đề tài phải chứng minh năng lực của chính mô hình nhóm đã xây dựng.

### II. Bằng chứng và tái lập

- MUST NOT bịa số liệu, cấu hình hay kết quả. Mock chỉ được dùng trong test, không trong mã chạy thật.
- Checkpoint MUST được nạp bằng loader hạn chế (`weights_only=True`, strict).
- Mỗi kết quả MUST ghi hash mô hình, cấu hình, dữ liệu, mã nguồn và môi trường.
- Mọi số liệu nêu trong tài liệu MUST có nguồn tham chiếu hoặc số đo thật kèm điều kiện đo.

### III. Toàn vẹn khoa học

- Dữ liệu MUST được chia theo tài liệu nguồn và gom các bản gần trùng trước khi chia.
- Tập test MUST được khóa trước khi đo, MUST NOT được dùng để chọn mô hình, ngưỡng hay cấu hình.
- Độ chính xác được báo bằng CER/WER toàn trang theo protocol `page-ocr-v1`; trang lỗi hay
  thiếu vẫn được tính. MUST NOT đánh đồng chất lượng ảnh (PSNR/SSIM) với độ chính xác OCR.
- Kết luận "mô hình A tốt hơn B" MUST dựa trên khoảng tin cậy 95% trên tập độc lập.

### IV. Nguồn bất biến và revision

Ảnh và văn bản gốc MUST NOT bị ghi đè. Biến đổi tạo artifact mới. Tài liệu xử lý có revision
với hash; bản xuất gắn đúng revision đã dùng.

### V. Riêng tư, bảo mật và quyền dữ liệu

- Ảnh và văn bản người dùng MUST NOT gửi tới bên thứ ba hay dùng để huấn luyện khi chưa có đồng ý.
- Token và secret của dịch vụ bên ngoài MUST do người dùng tự cấu hình trên máy (CLI hoặc kho secret),
  MUST NOT xuất hiện trong chat, mã nguồn, tài liệu hay log.
- Kết nối MUST được mã hóa. Truy cập MUST kiểm chủ sở hữu.
- Log MUST NOT chứa văn bản OCR, ảnh hay secret.
- Dữ liệu người dùng trên máy chủ MUST bị xóa theo thời hạn đã duyệt.
- Quyền sử dụng của code, dữ liệu và trọng số được theo dõi riêng; dữ liệu chưa rõ quyền
  MUST NOT được phân phối qua Git remote.

### VI. Thực tế tài nguyên

Huấn luyện (khi được phép) MUST chạy được trên Google Colab Free: AMP, tích lũy gradient,
checkpoint/resume đầy đủ, đường dẫn Drive tập trung. MUST NOT tự khởi chạy job trả phí.

### VII. Kiểm chứng trước khi tuyên bố hoàn thành

- Test MUST được viết trước và FAIL trước khi triển khai.
- Coverage core ≥ 80% và có ý nghĩa.
- Một task chỉ được đánh dấu xong khi có log kiểm chứng (lệnh + exit code).
- MUST NOT suy ra "đạt" chỉ từ việc đọc mã nguồn.

### VIII. Kiến trúc tăng dần qua ADR

Giữ mã có giá trị, mở rộng qua adapter. Không xây lại từ đầu. Mọi lệch khỏi đặc tả (stack,
API, schema, Document IR) MUST có ADR hoặc mục Complexity Tracking được người dùng duyệt.

### IX. Kiểm soát phân phối

MUST NOT commit, push, reset hay viết lại lịch sử Git khi người dùng chưa cho phép.
Dữ liệu và trọng số chưa rõ quyền MUST NOT được đưa lên remote.

### X. Số liệu có ngữ cảnh

Mọi con số độ chính xác hay tốc độ MUST đi kèm model hash, split, scorer ID và phần cứng.
Kết quả trên tập val MUST được gắn nhãn "thăm dò".

## Technology & Data Constraints

- Máy chủ: Python + FastAPI + PyTorch; mô hình VietOCR Stage 3 và NAFNet M4/M4d.
- Ứng dụng người dùng: Flutter (quyết định 2026-12-04, thay React trong ADR-001).
- Xử lý mô hình chạy trên máy chủ GPU. Điện thoại chụp, cắt và đánh giá chất lượng.
- Lát F03 dùng hàng đợi trong tiến trình + SQLite theo tên bảng của `schema.sql`;
  PostgreSQL và hàng đợi bền ở F08.
- Dependency mới MUST được người dùng duyệt trước khi cài; phiên bản thực ghi vào lock.

## Development Workflow & Quality Gates

1. Mỗi feature đi theo Spec Kit: specify → clarify → plan → tasks → analyze.
2. Gate trước `speckit-implement`:
   - constitution đã ratify;
   - ledger feature trước khớp bằng chứng;
   - analyze không còn CRITICAL/HIGH;
   - ADR liên quan đã duyệt;
   - người dùng cho phép triển khai rõ ràng.
3. Mỗi feature có `scripts/verify_fNN.py` trả exit code và JSON bằng chứng.
4. Review diff trước khi người dùng commit. Không tick task khi chưa có bằng chứng.

## Governance

- Constitution này ưu tiên hơn mọi hướng dẫn khác trong repo. Xung đột với constitution là
  lỗi CRITICAL trong `speckit-analyze`.
- Sửa đổi MUST qua `speckit-constitution`, kèm Sync Impact Report và sự đồng ý của người dùng.
- Phiên bản theo semver: MAJOR khi bỏ hay định nghĩa lại nguyên tắc; MINOR khi thêm nguyên tắc
  hay mục; PATCH khi chỉnh câu chữ.
- Mỗi plan MUST có mục Constitution Check; mỗi review kiểm tuân thủ.

**Version**: 1.2.0 | **Ratified**: 2026-12-04 | **Last Amended**: 2026-12-05
