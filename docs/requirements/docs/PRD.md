# CHƯƠNG 1. TỔNG QUAN ĐỀ TÀI VÀ ĐỊNH HƯỚNG NGHIÊN CỨU
## 1.1. Bối cảnh và phát biểu bài toán
Số hóa bằng máy quét hoặc camera giúp chuyển tài liệu giấy thành dữ liệu số, nhưng ảnh thu được thường khó tìm kiếm, sao chép hoặc chỉnh sửa. Camera còn tạo ra nhiễu, bóng, nhòe, độ nghiêng và biến dạng phối cảnh; tiếng Việt có nhiều dấu nhỏ dễ mất khi giảm độ phân giải. Các công cụ OCR đơn lẻ thường cho chuỗi ký tự mà không giữ được quan hệ giữa cột, bảng, hình và chú thích. Do đó, bài toán không dừng ở OCR mà là chuyển một tập ảnh tài liệu thành một tài liệu có cấu trúc, có thể kiểm tra, sửa và xuất lại.
Đầu vào D = {I₁,…,Iₙ} gồm các trang theo thứ tự người dùng xác định. Đầu ra gồm bản ghi chất lượng, ảnh xử lý, các vùng văn bản và bố cục, nội dung tiếng Việt, cấu trúc bảng, thứ tự đọc, Document IR có phiên bản và tệp DOCX/PDF. Tất cả thành phần phải truy xuất ngược về trang nguồn. Với đầu vào thiếu thông tin thực sự (ví dụ nét chữ biến mất do lóa), hệ thống không được suy diễn chữ thành sự thật mà phải cảnh báo, yêu cầu ảnh tốt hơn hoặc để người dùng xác minh.
## 1.2. Mục tiêu và phạm vi
Mục tiêu tổng quát: xây dựng hệ thống chạy local hoặc máy chủ nghiên cứu, đánh giá được tác động của enhancement và OCR tùy chỉnh, tạo tài liệu chỉnh sửa được từ hình ảnh tiếng Việt. Mục tiêu cụ thể: (i) tiếp nhận, kiểm tra, chuẩn hóa nhiều trang; (ii) định tuyến xử lý ảnh thích ứng; (iii) phát hiện dòng và nhận dạng tiếng Việt bằng VietOCR đã huấn luyện; (iv) nhận diện bố cục, bảng, hình và thứ tự đọc; (v) mô hình hóa kết quả thành IR; (vi) cho người dùng sửa và xuất DOCX/PDF; (vii) đo lường trên dữ liệu độc lập, tái lập kết quả và lưu provenance.
Phạm vi MVP: văn bản in tiếng Việt hiện đại, tài liệu A4 hoặc trang sách, một/hai cột, bảng chữ nhật có ô gộp cơ bản, JPG/PNG và PDF scan do người dùng tải lên; webcam/camera qua trình duyệt. PDF nhập là mở rộng có kiểm soát: raster từng trang, không thực thi nội dung nhúng. Máy quét nhập gián tiếp qua tệp scan; tích hợp TWAIN/WIA/SANE trực tiếp không thuộc MVP. Không cam kết chữ viết tay, công thức toán phức tạp, con dấu/chữ ký được xác thực, tài liệu ba chiều biến dạng nặng hoặc định dạng Word giống từng pixel. Thiết bị khác có thể là nguồn ảnh tương lai; không phụ thuộc thiết bị camera riêng.
## 1.3. Câu hỏi và giả thuyết nghiên cứu
| ID | Câu hỏi / giả thuyết có thể bác bỏ | Thực nghiệm và tiêu chí |
| RQ01 | H1: NAFNet_M4 làm giảm CER so với ảnh gốc khi ảnh suy giảm vừa/nặng. | E01, cùng crop và cùng VietOCR; ΔCER = CER(M4) − CER(raw), CI theo tài liệu. |
| RQ02 | H2: Không có một phép enhancement tối ưu cho mọi dạng suy giảm; adaptive giảm CER hoặc chi phí so với luôn chạy M4. | E02/E05, theo loại và mức suy giảm, tỷ lệ fallback và thời gian. |
| RQ03 | H3: VietOCR tùy chỉnh nhận dạng dấu tiếng Việt tốt hơn checkpoint pretrained tương thích. | E03, cùng detector/crop; CER, lỗi dấu, WER. |
| RQ04 | H4: enhancement tác động đến phát hiện chữ và layout; tăng PSNR chưa chắc tăng OCR. | E04, AP/F1, CER, tương quan Spearman trên cặp ảnh. |
| RQ05 | H5: layout + reading order + IR làm tăng fidelity so với xếp dòng theo y đơn giản. | E06, pairwise order, cấu trúc bảng, CER trang, editability. |
| RQ06 | H6: batching/tiling và policy đã hiệu chuẩn giảm p95 mà không làm CER tăng quá biên dung sai. | E07, cùng test, phần cứng và cấu hình; CER và tài nguyên. |
Giả thuyết được đăng ký trước khi mở tập test. Kết quả không có ý nghĩa thống kê, kết quả trái giả thuyết và thất bại phải được báo cáo. Chỉ công bố đóng góp kiến trúc mới nếu mã nguồn và ablation chứng minh; fine-tuning là đóng góp huấn luyện/domain adaptation, không phải phát minh kiến trúc.
## 1.4. Hiện trạng và bằng chứng cần kiểm tra
| Tài sản | Trạng thái | Việc còn thiếu / cổng xác minh |
| VietOCR tùy chỉnh | Implemented theo khai báo; Unknown về cấu hình và độ chính xác | Repo/commit, YAML, vocab, backbone, decoder, checkpoint SHA-256, training log, manifest split, kết quả baseline. |
| NAFNet_M4 | Implemented theo khai báo; Unknown về kiến trúc M4 | Mã định nghĩa lớp, tensor, số tham số, data pairs, normalization, weights, loss, optimizer, log, benchmark. Không suy diễn hậu tố M4. |
| Dataset tự chuẩn bị, VieBookRead, OCR Aggregated | Được báo cáo đã dùng; chưa xác minh bản dữ liệu cục bộ | Đường dẫn, hash, giấy phép, crop/label, nguồn gốc tài liệu, trùng lặp, quyền dùng mô hình. |
| Hand-Picked DocLayNet subset | Được báo cáo đã dùng; nguồn công khai Verified [5] | Kiểm tra version, kích thước LR/HR, split theo tài liệu và chồng lấn với DocLayNet. |
| Detection, layout, bảng, IR, editor, export | Proposed; chưa có bằng chứng triển khai | Adapter, benchmark, mẫu output, test case, giao diện và export có cấu trúc. |
| Độ chính xác >90% | Planned, chưa đạt được xác nhận | Đánh giá micro CER end-to-end trên test độc lập trước sửa tay. |
Cổng G0: tuyệt đối không thay thế hoặc ghi đè checkpoint đang có. Tạo nhánh audit và manifest bất biến; kiểm tra load weights strict, input/output, một mẫu smoke test có kỳ vọng, kiểm tra nguồn dữ liệu và tái chạy ít nhất baseline. Cấu hình thiếu phải được ghi UNKNOWN và chặn tuyên bố kết quả; có thể dùng mock chỉ trong test hợp đồng, không hiển thị như inference thật.
## 1.5. Giá trị khoa học, thực tiễn và tiêu chí thành công
Giá trị khoa học dự kiến gồm bộ dữ liệu đánh giá tiếng Việt theo suy giảm, so sánh có đối chứng giữa truyền thống và học sâu, nghiên cứu bảo toàn dấu, policy lựa chọn ảnh dựa trên tín hiệu chất lượng và confidence, đánh giá liên kết ảnh → OCR → layout → DOCX. Đây là đóng góp thực nghiệm và tích hợp có thể kiểm chứng; không tuyên bố chưa ai từng nghiên cứu. Giá trị thực tiễn là giảm công nhập liệu, bảo toàn nguồn chứng cứ, có thể chỉnh sửa đoạn và bảng, triển khai cục bộ cho tài liệu nhạy cảm.
Tiêu chí chính: 1 − micro CER > 0,90 (CER < 0,10) trên test thực độc lập, end-to-end, trước sửa người dùng, với văn bản đủ dấu; công bố CI và strata. Các mục tiêu phụ dự kiến: detector F1 ≥ 0,85 (IoU ≥ 0,5 theo dòng), layout mAP@50 ≥ 0,80, order ≥ 0,90 trên cặp phần tử ghép được kèm coverage, GriTS topology ≥ 0,80 trên bảng trong phạm vi, content fidelity và cấu trúc đối tượng DOCX. Không dùng một điểm tổng hợp để đánh tráo metric. Các mức phụ phải khóa trên validation trước test.
## 1.6. Hạn chế và nguyên tắc ra quyết định
Rủi ro chính là dữ liệu huấn luyện không đại diện camera, pseudo ground truth lỗi dấu, nguồn sách trùng split, enhancement tạo nét giả, OCR bỏ sót dòng, table topology sai, Word reflow khác nguồn, chi phí VRAM và quyền dữ liệu. Hệ thống phải ghi WARN/REVIEW thay vì che giấu lỗi; mọi quyết định thay model cần ADR, benchmark trên validation và phê duyệt. Ưu tiên một vertical slice hoạt động, sau đó mở rộng chức năng theo chỉ số; không xây toàn bộ UI trước khi kiểm chứng các mô hình.

# CHƯƠNG 3. PRODUCT REQUIREMENTS DOCUMENT
## 3.1. Product vision, mission và giá trị
Vision: biến ảnh tài liệu giấy tiếng Việt thành tài liệu số chỉnh sửa được, minh bạch về độ tin cậy. Mission: cung cấp workspace từ chụp ảnh đến xuất tài liệu, đồng thời là nền tảng thực nghiệm lặp lại được. Giá trị khác biệt dự kiến là mô hình huấn luyện theo domain, xử lý thích ứng, giữ vùng ảnh tương ứng với chữ, sửa nội dung/cấu trúc trước xuất và tách đánh giá tự động khỏi sửa người dùng. Không yêu cầu kết nối AI cloud, không gửi nội dung ra ngoài mặc định.
| Persona | Vấn đề / nhu cầu | Luồng thành công |
| Sinh viên | Chụp giáo trình, cần ghi chú/chỉnh sửa; ảnh điện thoại thiếu sáng | Tải nhiều ảnh, xem ảnh cải thiện, sửa đoạn lỗi, Word |
| Nhân viên hành chính | Văn bản giấy, bảng biểu, thông tin nhạy cảm | Scan cục bộ, kiểm tra thứ tự, bảng native, xóa dữ liệu |
| Giảng viên / cán bộ thư viện | Số hóa tài liệu học tập có bố cục | Lịch sử, xem trước nhiều trang, cảnh báo thiếu chữ |
| Nhà nghiên cứu | So sánh model/checkpoint, lưu benchmark | Cấu hình cố định, đánh giá test, xuất report không lẫn sửa tay |
## 3.2. User journey và scope
Journey chuẩn: tạo tài liệu → thêm ảnh/PDF/chụp → sắp thứ tự, xoay hoặc chọn góc → kiểm tra chất lượng, chọn Auto/Raw/Traditional/M4 → chạy job nền → xem tiến độ theo trang → Workspace đồng bộ ảnh và văn bản → sửa chữ, thứ tự, loại vùng/bảng → preview → xuất Word hoặc PDF → tải và xóa/lưu lịch sử. Journey nghiên cứu: admin nhập manifest, đăng ký model version, chọn profile, chạy validation/test khóa, xem chỉ số theo strata và xuất artifacts có hash. Nếu đầu vào bị lỗi, giải thích trang nào và cho sửa/chạy lại; trang thành công không bị mất.
| MoSCoW | Tính năng | Tiêu chí scope |
| Must | Upload/camera, nhập scan gián tiếp, reorder/crop/rotate, quality warning, raw/traditional/M4, detection+VietOCR, layout, table cơ bản, IR, review, DOCX/PDF searchable, history, job progress/cancel, benchmark offline | Vertical slice ≥1 trang và nhiều trang; không fake OCR; lưu source và revision |
| Should | Overlay confidence, retry từng trang, hai cột, chỉnh merged cells, compare before/after, profile quản lý, dashboard nghiên cứu, auth nhiều người | Bật sau cổng dữ liệu/model và core editor |
| Could | High-fidelity advanced, dewarp cong, ONNX, tích hợp scanner trực tiếp, collaborative editing, batch nhiều tài liệu | Chỉ sau khi có benchmark và effort |
| Won't | OCR cloud thay VietOCR, sinh lại nội dung bằng LLM, handwriting/formula đầy đủ, pixel-perfect Word, xử lý văn bản mật ngoài local | Nêu rõ trong onboarding và export warnings |
## 3.3. Phiên bản và tiêu chí nghiệm thu sản phẩm
MVP-A (research vertical slice): CLI và notebook/runner xử lý ảnh, model registry, corpus manifest, xuất IR; không phụ thuộc UI. MVP-B (product): ứng dụng web local, upload đến native DOCX, editable mode, bảng đơn giản, preview và review; PDF từ Word hoặc raster rõ loại. Research release: frozen independent test, report JSON/CSV, script reproducible và baseline đầy đủ. Product v1: multi-page, two-column, high-fidelity trong phạm vi, retention, auth, security gates và deployment. Không lấy giao diện bắt mắt thay cho cổng benchmark.
| Metric | Cách đo | Mục tiêu dự kiến |
| OCR chính | Micro CER trang trước review | <0,10, CI báo cáo |
| Chất lượng trải nghiệm | Hoàn thành luồng upload→export trên bộ test sản phẩm | ≥95% job hợp lệ, loại lỗi đầu vào có lý do |
| Editability | Phần tử đủ điều kiện có text/table native theo GT | ≥90%; không tính ảnh toàn trang là editable |
| Hiệu năng | p95 elapsed/job trang A4 ≤ 8 MP trên máy chuẩn được công bố | GPU ≤30 s/trang, CPU ≤120 s/trang, cần đo |
| UX | 5 người dùng thử, thời gian và lỗi thao tác; không tuyên bố thống kê rộng | 4/5 hoàn thành kịch bản trong 5 phút (không tính inference) |
| Bảo mật | Kiểm thử owner isolation, upload, xóa, offline | Không lỗi nghiêm trọng còn mở |
Các ngưỡng đều Proposed, chưa có số đo. Hiệu năng phải nêu CPU/GPU, RAM/VRAM, model, số dòng, page pixels, concurrency và warm/cold; không so số liệu từ thiết bị khác. Nếu model không đạt ngưỡng OCR thì release chỉ là bản nghiên cứu, không quảng cáo đạt 90%.
## 3.4. Phân vai, quyền hạn và policy
Owner có quyền trên tài liệu, trang, revisions, jobs, exports của mình; researcher có quyền tạo evaluation từ bộ dataset đã được cấp phép, không xem tài liệu người khác; admin quản lý model và thông số hệ thống, không mặc nhiên truy cập nội dung. MVP local tạo tài khoản chủ sở hữu duy nhất nhưng giữ trường owner_id và kiểm tra scope từ đầu. Khi mở mạng, auth bắt buộc, không cho anonymous xử lý tài liệu. Không dùng ảnh sửa tay để huấn luyện mặc định; opt-in dataset riêng và kiểm tra quyền sử dụng. Số trang giới hạn, hỗ trợ PNG/JPG/PDF, dung lượng và số pixel có thể cấu hình; xem Chương 4 và 12.

