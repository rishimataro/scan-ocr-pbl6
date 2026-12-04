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
# CHƯƠNG 2. CƠ SỞ LÝ THUYẾT VÀ NGHIÊN CỨU LIÊN QUAN
## 2.1. Mô hình suy giảm ảnh và xử lý hình học
Ảnh quan sát y có thể mô tả y = Q(D(K * W(x) · L + n)), với x là ảnh sạch, W là phép biến dạng, K là kernel mờ, L là trường chiếu sáng, n là nhiễu, D là lấy mẫu xuống, Q là nén/lượng tử hóa. Mô hình không đồng nhất trong không gian vì bóng và nhòe thay đổi theo vùng. Nhiệm vụ restoration là ước lượng x từ y; đây là bài toán không chỉnh, nên cần bảo toàn thông tin và đo lỗi chữ thay vì chỉ thẩm mỹ.
Perspective correction: xác định tứ giác biên trang, sắp thứ tự điểm trên trái, trên phải, dưới phải, dưới trái; ước lượng homography H bằng bốn cặp điểm. Điểm chuẩn p′ ∼ H p; lưu H và H⁻¹ để overlay chính xác. Deskew dựa trên góc đường cơ sở hoặc Hough; xoay một lần kết hợp transform tránh resample nhiều. Nếu trang cong, homography không đủ; DocTr [8] nghiên cứu unwarping và hiệu chỉnh chiếu sáng; chỉ đánh giá sau MVP vì cần displacement map và giấy phép. Chất lượng vùng biên phụ thuộc cắt crop; khi không chắc, cho người dùng chọn bốn góc hoặc giữ nguyên.
## 2.2. Các phép xử lý truyền thống
| Phương pháp | Nguyên lý / tác dụng | Rủi ro đối với ký tự | Vai trò |
| Grayscale | Luminance, giảm số kênh | Mất màu có ý nghĩa, dấu nhạt | Baseline, không thay ảnh xuất |
| Otsu / threshold toàn cục | Tách mức sáng tối bằng ngưỡng | Bóng, nền loang, chữ mảnh | Ảnh đồng đều, nghiên cứu |
| Adaptive threshold | Ngưỡng địa phương theo cửa sổ | Nhiễu, nét đứt, dấu biến mất | Thử nghiệm với nhiều block size |
| CLAHE | Histogram cục bộ có giới hạn | Tăng nhiễu vùng tối | Ứng viên ảnh tương phản thấp |
| Gaussian / bilateral | Lọc nhiễu; bilateral giữ biên | Làm mờ dấu nhỏ, chậm | Nhiễu nhẹ, tune trên validation |
| Sharpening | Unsharp mask / Laplacian | Halo và nét giả | Mờ nhẹ, giới hạn cường độ |
| Morphology | Erode/dilate/open/close | Dính dòng, mất dấu | Bảng có kẻ, không mặc định cho OCR |
Không trộn nhiều phương pháp thành một pipeline mặc định trước khi thực nghiệm. Chọn tham số trên validation; công bố từng phép riêng và tổ hợp tối ưu. Tính contrast, entropy, Laplacian variance là tín hiệu tham chiếu, không phải ground truth chất lượng.
## 2.3. Image Restoration bằng học sâu
NAFNet gốc (Chen và cộng sự, ECCV 2022 [1]) là mạng phục hồi ảnh encoder–decoder dạng phân cấp, dùng skip connections, các khối NAFBlock và phép nhân thay cho nhiều hàm kích hoạt phi tuyến thông dụng. Khối gốc dùng tích chập, SimpleGate và simplified channel attention; thiết kế nhằm giữ hiệu quả tính toán. Điều này chỉ mô tả kiến trúc nguồn, không chứng minh NAFNet_M4 có cùng số tầng, chiều rộng, tensor, loss hoặc cấu hình. Repository gốc công bố mã MIT [1].
Restormer [2] xử lý ảnh độ phân giải cao với cơ chế attention được thiết kế để giảm chi phí theo không gian; là đối chứng tiềm năng nếu GPU đáp ứng. U-Net là lựa chọn kiến trúc encoder–decoder phổ biến có skip, dễ làm baseline train từ đầu, nhưng không ưu tiên vì dự án đã sở hữu M4. Super-resolution không giống denoising: mô hình có thể tạo chi tiết giả khi thiếu thông tin, cần đánh giá ký tự. Dữ liệu HR/LR công khai [5] hỗ trợ nghiên cứu SR, không chứng minh M4 đã được huấn luyện đúng dạng mọi suy giảm. Nghiên cứu shadow removal/dewarp riêng nếu benchmark cho thấy lợi ích.
## 2.4. OCR: phát hiện và nhận dạng là hai bài toán riêng
Text detection dự đoán vị trí dòng/từ từ ảnh trang. DBNet [9] học bản đồ xác suất vùng chữ và ngưỡng nhị phân khả vi, sau đó dựng polygon. CRAFT dựa trên vùng ký tự và liên kết giữa ký tự; hữu ích với hình dạng đa dạng nhưng cần nhóm ký tự. Detection phải phát hiện dấu và dòng không bị cắt; crop polygon chỉnh thẳng, padding hợp lý, rồi mới recognition. Text recognition nhận ảnh dòng đã crop và sinh chuỗi. VietOCR gốc [3] cung cấp biến thể CNN + Transformer và attention seq2seq; cấu hình hiện có chưa được kiểm chứng. CRNN + CTC là đối chứng nhận dạng tuần tự; không mặc định phù hợp hơn VietOCR đã fine-tune.
Tiếng Việt đòi hỏi dấu thanh và dấu phụ, Unicode NFC, ký tự tổ hợp, ă/â/ê/ô/ơ/ư/đ, chữ hoa, số, dấu câu; không chuyển không dấu trong pipeline. Cần phân biệt lỗi “a” với “á”, “o” với “ơ” và chữ tương tự “l/1/I”. Confidence token không phải xác suất đúng đã hiệu chuẩn. Hậu xử lý chỉ sửa có kiểm chứng, giữ nguyên raw text; không cho LLM viết lại tài liệu thay OCR.
## 2.5. Layout, bảng và tái tạo
Object detector trên toàn trang nhận vùng ngữ nghĩa; các vùng text là block, khác polygon dòng của detector chữ. Layout model dựa vào đặc trưng ảnh, nên có thể hỗ trợ nhiều ngôn ngữ nhưng cần dữ liệu tài liệu Việt để đo domain shift. DocLayNet [6] có 80.863 trang/11 nhãn, đa loại nguồn; PubLayNet [7] lớn hơn nhưng thiên về bài báo khoa học. PP-StructureV3 [10] cung cấp layout detection, OCR, bảng và reading order như các thành phần có thể sử dụng riêng; không dùng OCR tích hợp để lấn át VietOCR trong pipeline chính. DocLayout-YOLO [11] là lựa chọn đối chứng detector bố cục, nhưng mã AGPL-3.0 cần đánh giá nghĩa vụ phân phối. LayoutLMv3 [12] kết hợp text, ảnh và masking, phù hợp nghiên cứu hiểu tài liệu; nặng hơn và không cần cho MVP tập trung bố cục hình học. Docling [13] có cấu trúc tài liệu trung gian và công cụ parse; dùng đối chứng khôi phục, không coi Markdown do parser xuất ra là DOCX chỉnh sửa đầy đủ.
Bảng cần phân biệt vùng bảng với topology hàng/cột/ô; TATR [14] dựa trên DETR để phát hiện các thành phần bảng, cung cấp PubTables-1M và GriTS. Với bảng kẻ rõ, OpenCV morphology + giao đường lưới là baseline tốt. Bảng không viền cần cấu trúc thị giác/hình học hoặc mô hình; cell spans phải hợp lệ. Nội dung chữ trong ô vẫn qua VietOCR. Reading order là đồ thị quan hệ trước-sau; sort y,x đơn thuần sai với hai cột, heading trải rộng, hình và caption. IR có thứ tự, quan hệ cha-con và tọa độ là hợp đồng để renderer không phải chạy OCR lại.
## 2.6. So sánh và lựa chọn công nghệ AI
| Module | Phương án và chi phí tương đối | Quyết định Proposed | Kiểm chứng / giấy phép |
| Enhancement | OpenCV nhẹ; M4 đã có; Restormer attention tốn GPU; U-Net cần train | M4 + OpenCV + raw | CER, latency, stroke recall; M4 audit; NAFNet MIT; Restormer kiểm tra weights/license. |
| Geometric | Homography CPU; DocTr dense warp cần model | OpenCV, góc tay fallback; DocTr sau MVP | IoU biên; lỗi góc; quyền DocTr cần audit. |
| Detection | DB/PP-OCR detector nhẹ; CRAFT nhóm ký tự | DB detector standalone PaddleOCR | F1 dòng và coverage; Apache-2.0 mã [10], weights audit. |
| Recognition | VietOCR tùy chỉnh, pretrained cùng config; CRNN đối chứng | VietOCR tùy chỉnh bắt buộc | CER/WER, lỗi dấu; mã Apache-2.0; dữ liệu hạn chế. |
| Layout | PP-DocLayout; DocLayout-YOLO; LayoutLMv3 | PP-DocLayout standalone, chọn bản nhẹ qua validation | AP theo lớp; giấy phép checkpoint; YOLO AGPL. |
| Table | Rule-grid CPU; TATR GPU/CPU; PP-Structure table | OpenCV grid + TATR fallback | GriTS, cell F1; TATR code MIT, repo read-only từ 2026 [14]. |
| Reading order | Rule/graph, learned order | Graph dựa hình học + review | Pairwise accuracy, coverage. |
| Export | python-docx/OOXML; HTML→PDF; Docling đối chứng | python-docx + LibreOffice headless | Cấu trúc, reflow, lỗi chuyển đổi; font và license. |
Chi phí là phân tích định tính, chưa benchmark phần cứng dự án. PP-DocLayout và DB được cô lập dependency Paddle; PyTorch giữ hai model chính. Nếu Paddle và PyTorch có xung đột CUDA hoặc memory, chạy process worker riêng theo môi trường khóa phiên bản, không bắt buộc microservice mạng. TATR chỉ được chọn nếu license, domain và topology thực nghiệm chấp nhận; pin revision vì repo đã archived. Không cam kết performance từ số liệu paper trên dữ liệu dự án.
## 2.7. Khoảng trống nghiên cứu và cách xác định đóng góp
Các nghiên cứu công bố thường tối ưu từng nhiệm vụ hoặc trên benchmark riêng. Hệ thống này cần đánh giá một chuỗi có điều kiện thực tế tiếng Việt, bao gồm dấu nhỏ, ảnh suy giảm, layout và Word chỉnh sửa. Khoảng trống làm việc là thiếu số liệu riêng cho domain của nhóm; không khẳng định thiếu trên toàn thế giới. Thiết kế cặp đối chứng raw/traditional/M4/adaptive và pretrained/custom OCR cho phép phân tách đóng góp. Tài liệu tham khảo [1]–[17] ở phụ lục; nguồn công khai kiểm tra ngày 26/11/2026, cần pin phiên bản khi thực thi.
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

# CHƯƠNG 4. SOFTWARE REQUIREMENTS SPECIFICATION
## 4.1. Quy ước và các actor
FR là yêu cầu chức năng; NFR là yêu cầu phi chức năng; TC là mã kiểm thử; AC là điều kiện nghiệm thu. Actor U = owner/người dùng; R = researcher; A = admin; W = worker nội bộ. Mọi thao tác có tài nguyên phải xác thực owner, hoặc scope nghiên cứu/admin chuyên biệt. Mọi timestamp lưu UTC ISO 8601, ID UUID, lỗi theo mã thống nhất. Trạng thái chức năng dưới đây là Proposed. Tài nguyên bất biến gồm source file, output stage, revision và export; mọi thay đổi tạo phiên bản hoặc tombstone, không ghi đè bằng kết quả mới.
## 4.2. Đặc tả chức năng theo mã FR
### FR01. Xác thực và quyền tài liệu
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | U/R/A; Must |
| Trigger / Preconditions | Mở ứng dụng; local owner seeded hoặc remote tài khoản hợp lệ |
| Input | Email/password hoặc session cookie |
| Main flow | Xác thực → session → kiểm tra quyền theo scope/owner từng route |
| Alternative flow | Local mode chỉ localhost; hết hạn yêu cầu đăng nhập lại |
| Exception flow | 401 sai/hết hạn; 404 cross-owner; 429 brute force |
| Output / Business rules | Session/token metadata; không trả password hash |
| Acceptance criteria | Hai owner không đọc được tài liệu của nhau; session revoke được |
| Dependencies / test | NFR06, DB Users; TC-S02 |

### FR02. Tạo và quản lý tài liệu
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | U; Must |
| Trigger / Preconditions | Bấm Tạo mới; đã đăng nhập |
| Input | title, locale=vi-VN |
| Main flow | Validate → create DRAFT → return document_id |
| Alternative flow | Đổi title/archived qua PATCH |
| Exception flow | 422 title quá dài; 404 không thuộc owner |
| Output / Business rules | Document metadata; title ≤200 ký tự |
| Acceptance criteria | Create/list/get/update chỉ owner; không có revision giả |
| Dependencies / test | FR01; TC-U01 |

### FR03. Tải ảnh hoặc PDF scan
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | U; Must |
| Trigger / Preconditions | Thêm tệp; doc chưa deleting |
| Input | Multipart JPG/PNG/PDF, nhiều tệp |
| Main flow | Stream, kiểm MIME/magic, decode limit, hash, lưu source và page artifacts theo thứ tự |
| Alternative flow | Nhập file scanner, duplicate trong doc cảnh báo; PDF raster bounded |
| Exception flow | 413 size/pixel, 415 type, 422 decode; không commit trang lỗi |
| Output / Business rules | Source/page refs; ≤25 MiB/file, ≤40 pages/doc, ≤25 MP/page |
| Acceptance criteria | Upload ảnh/PDF hợp lệ, sai magic reject, pixel bomb reject, rollback |
| Dependencies / test | FR02, ST01; TC-S01, TC-U01 |

### FR04. Chụp ảnh camera/webcam
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | U; Must |
| Trigger / Preconditions | Mở Capture; browser HTTPS/localhost, permission |
| Input | MediaDevices stream, captured JPEG/PNG |
| Main flow | Preview → focus/lighting hints → capture → confirm → FR03 |
| Alternative flow | Permission denied/file fallback; retake |
| Exception flow | Camera unavailable, not supported, stream stop when leave |
| Output / Business rules | Page uploaded, no capture without action; stop tracks |
| Acceptance criteria | Chụp và retake, denied permission fallback; không tự gửi ảnh |
| Dependencies / test | FR03; TC-UI02 |

### FR05. Chuẩn bị trang, xoay/crop/reorder
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | U; Must |
| Trigger / Preconditions | Mở Prepare; doc có pages |
| Input | page IDs, corner points, orientation |
| Main flow | Drag/reorder, crop corners, rotate, validate and save input snapshot |
| Alternative flow | Reset to original; scanner image already aligned |
| Exception flow | 422 invalid polygon/order, 409 doc deleting |
| Output / Business rules | Page preparation metadata; source immutable, job snapshot unchanged |
| Acceptance criteria | Thay thứ tự 3 trang; transform roundtrip ≤1 px trên fixture; current job snapshot giữ nguyên |
| Dependencies / test | FR03; TC-G01, TC-U01 |

### FR06. Đánh giá chất lượng ảnh
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | U/W; Must |
| Trigger / Preconditions | Prepare hoặc ST02; decode hợp lệ |
| Input | Image ref and quality profile |
| Main flow | Tính features, severity, flags; hiển thị recapture suggestions |
| Alternative flow | Unknown/uncertain confidence, manual corners |
| Exception flow | Decode invalid fail; feature unavailable nullable |
| Output / Business rules | QualityReport with reasons, no true CER claim |
| Acceptance criteria | Ảnh mờ fixture có flag theo config; clean bypass candidate; report hash |
| Dependencies / test | FR03, ST02; TC-AI03 |

### FR07. Tạo job xử lý và theo dõi
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | U/W; Must |
| Trigger / Preconditions | Bấm Xử lý; pages hợp lệ |
| Input | profile_id, page_ids, strict, idem key |
| Main flow | Validate → snapshot → enqueue → stage updates SSE/poll → terminal |
| Alternative flow | SSE mất kết nối polling; partial list pages; cancel/retry |
| Exception flow | 409 active/idem conflict; 429 quota; 503 unavailable |
| Output / Business rules | Job durable; no request-thread inference |
| Acceptance criteria | Duplicate key same response, crash/retry idempotent, cancel no final revision |
| Dependencies / test | FR05, FR06, ST01–ST11; TC-J01, TC-J02 |

### FR08. Hiệu chỉnh hình học và enhancement
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | W/U; Must |
| Trigger / Preconditions | Worker ST03/04/05; job snapshot pinned |
| Input | Canonical image, profile, model refs |
| Main flow | Rectify → raw candidate → OpenCV/M4 → validate/score → select |
| Alternative flow | Force mode; raw fallback warning; user corners |
| Exception flow | OOM/timeout reduced tile then fallback; strict eval fail |
| Output / Business rules | Selected image, transform, decision provenance; original immutable |
| Acceptance criteria | Load M4 strict, finite outputs; fallback recorded, no silent mock |
| Dependencies / test | FR07, ST03–05; TC-G01, TC-AI03 |

### FR09. So sánh ảnh trước/sau
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | U; Should |
| Trigger / Preconditions | Job có canonical/selected refs |
| Input | page_id, candidate artifact IDs |
| Main flow | Toggle raw/selected/original; zoom sync; show selected reason |
| Alternative flow | Candidate expired show unavailable; compare side-by-side |
| Exception flow | 404 unauthorized/missing, no broken UI |
| Output / Business rules | Visual compare linked canonical; no image content log |
| Acceptance criteria | Original SHA unchanged, synchronized zoom and correct overlay |
| Dependencies / test | FR08; TC-UI01 |

### FR10. Phát hiện vùng chữ
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | W; Must |
| Trigger / Preconditions | ST06; selected image valid |
| Input | PageImageRef, detector profile |
| Main flow | DB polygon detection → inverse resize/pad → line merge/crop |
| Alternative flow | Raw retry if severe coverage suspicion; blank warning |
| Exception flow | Invalid polygon quarantined; detector fail page partial |
| Output / Business rules | Line polygons/confidence, canonical coords; no recognition in detector |
| Acceptance criteria | Fixture bounds, matching F1 on validation; missed lines counted |
| Dependencies / test | FR08, ST06; TC-AI04, TC-G01 |

### FR11. OCR tiếng Việt
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | W; Must |
| Trigger / Preconditions | ST08; line crops from detector |
| Input | CropRef, pinned VietOCR checkpoint/vocab |
| Main flow | Batch widths → inference → raw/NFC → confidence nullable → errors |
| Alternative flow | Long crop split at gap; post-process suggestion; low score flag |
| Exception flow | Vocab/checkpoint mismatch fail; OOM reduce batch; no cloud fallback |
| Output / Business rules | RecognitionResult; keep dấu, text_raw immutable |
| Acceptance criteria | Strict load; NFC test, real eval CER <0.10 e2e criterion measured |
| Dependencies / test | FR10, ST08; TC-AI01, TC-AI02 |

### FR12. Phân tích layout và thứ tự đọc
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | W; Must |
| Trigger / Preconditions | ST07/10; canonical/lines ready |
| Input | Image + region/line outputs |
| Main flow | Detect classes → assign lines → order graph/toposort → orphan preserve |
| Alternative flow | Layout failed text-only provisional; uncertain review |
| Exception flow | Cycle resolve flagged; invalid IR fail |
| Output / Business rules | Typed elements/order, warnings; no dropped lines |
| Acceptance criteria | Two-column fixture correct order, no duplicate ID; layout AP and coverage reported |
| Dependencies / test | FR10, FR11, ST07/10; TC-IR01, TC-AI04 |

### FR13. Nhận dạng và sửa cấu trúc bảng
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | W/U; Must |
| Trigger / Preconditions | Layout table region or user class; table inspector |
| Input | Table crop, polygons, OCR, replacement grid |
| Main flow | Grid rule→TATR fallback→assign cells→validate→review edits |
| Alternative flow | Borderless/merged fallback; invalid grid user fixes |
| Exception flow | Overlapping/out of bounds spans 422; no fake topology |
| Output / Business rules | TableGrid, row/col spans, blank cells; OCR via VietOCR |
| Acceptance criteria | 2×3 grid with merged anchor native; overlap rejected; GriTS report |
| Dependencies / test | FR11, FR12, ST09; TC-T01, TC-X01 |

### FR14. Tạo Document IR và workspace review
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | W/U; Must |
| Trigger / Preconditions | Pages processed; open revision |
| Input | Stage results, IR revision, page ID |
| Main flow | Fuse → validate → persist immutable revision → display bbox/lines/low score |
| Alternative flow | Partial page flags, text-only layout warning |
| Exception flow | Invalid transform/schema fail; missing artifact warning |
| Output / Business rules | IR version, provenance, review status and links |
| Acceptance criteria | Schema/semantic checks pass; selected bbox links correct text; missing page visible |
| Dependencies / test | FR08–13, ST11; TC-IR01, TC-UI01 |

### FR15. Chỉnh sửa OCR/layout/order
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | U; Must |
| Trigger / Preconditions | Review revision, base matches current |
| Input | If-Match, base_revision_id, operations |
| Main flow | Validate ops → clone IR → apply corrected fields → new revision/audit |
| Alternative flow | Manual bbox/order/class/style, mark reviewed; conflict reload draft |
| Exception flow | 412 etag, 422 invalid grid/IDs; no last-write-wins |
| Output / Business rules | New revision/etag, raw untouched; correction history |
| Acceptance criteria | Change dấu preserves raw/score, two-tab conflict; old export unchanged |
| Dependencies / test | FR14; TC-E01, TC-T01 |

### FR16. Tái tạo và xuất Word/PDF
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | U/W; Must |
| Trigger / Preconditions | Select revision; confirm partial/unreviewed |
| Input | format, mode, pdf_kind, revision_id, flags |
| Main flow | Enqueue export → native Word → optional PDF convert → validation/download |
| Alternative flow | High-fidelity reflow warnings; image PDF explicit; DOCX retained on PDF fail |
| Exception flow | 422 invalid revision, converter timeout, missing assets |
| Output / Business rules | Export artifact/hash/diagnostics, immutable revision pointer |
| Acceptance criteria | OOXML native paragraphs/table spans, no full-page screenshot; PDF searchable test |
| Dependencies / test | FR14, FR15, ST12; TC-X01, TC-X02 |

### FR17. Lịch sử, xóa và quản lý profile
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | U/A; Must |
| Trigger / Preconditions | Open history/settings; owned doc or admin scope |
| Input | filters, document_id, profile config/version |
| Main flow | List versions/jobs/exports → select; archive/delete; admin register validated profile |
| Alternative flow | Retry failed job, restore archived (not deleted) |
| Exception flow | 404 cross-owner; 409 profile invalid/in use; deleting blocks new job |
| Output / Business rules | Tombstone, purge job, immutable profile snapshots |
| Acceptance criteria | Delete revokes downloads; purge ≤24h test; profile pin unchanged in running job |
| Dependencies / test | FR01, FR07, FR16; TC-S03, TC-J02 |

### FR18. Đánh giá mô hình và nghiên cứu
| Trường | Đặc tả |
| --- | --- |
| Actor / Priority | R/A; Should |
| Trigger / Preconditions | Research dashboard/CLI; approved frozen manifest |
| Input | dataset_version, run_config, model refs, protocol |
| Main flow | Create run → evaluate baseline → persist metrics/artifacts → export report |
| Alternative flow | Missing paired ref metric N/A; fail run strict; validation vs locked test |
| Exception flow | 403 scope, 422 dataset/model rights, no test tune |
| Output / Business rules | EvaluationRun, metrics, hashes, charts only actual data |
| Acceptance criteria | Run reproducible on fixture; leakage check fails invalid split; results blank until actual run |
| Dependencies / test | FR07, FR14, model registry; TC-AI01, TC-AI02, TC-D01 |


## 4.3. Yêu cầu phi chức năng (NFR)
| ID | Yêu cầu / ngưỡng Proposed | Phương pháp kiểm tra |
| NFR01 | CER <0,10 trên test độc lập trước review; không bỏ vùng missed | E01–E07, TC-AI01, báo cáo CI |
| NFR02 | GPU p95 ≤30 s/trang, CPU ≤120 s/trang; trang ≤8 MP; một job active/GPU, cấu hình phần cứng ghi log | TC-P01: ≥30 trang, warm/cold, p50/p95, VRAM |
| NFR03 | API metadata p95 ≤500 ms trên local 5 người đồng thời, không bao gồm upload/inference | Locust/k6, 5 phút, error rate <1% |
| NFR04 | File ≤25 MiB, ≤40 trang/tài liệu, ≤25 MP/trang sau decode; giới hạn config và từ chối sớm | TC-S01, kích thước compressed/decoded, PDF bomb |
| NFR05 | Job durable: retry sau crash không sinh duplicate IR/artifact; progress monotonic trong attempt; hủy hợp tác | TC-J02, kill worker, broker redelivery |
| NFR06 | Không cross-owner, signed URL ngắn hạn, TLS khi remote, secret không vào Git/log | TC-S02, IDOR, credential scan |
| NFR07 | Quyền riêng tư local-first, không cloud mặc định; retention mặc định 30 ngày có cấu hình; xóa DB metadata phù hợp và blobs trong 24h | TC-S03, purge/backup rotation audit |
| NFR08 | Maintainability: schema/version pin, adapter độc lập; lint/typecheck, review PR, coverage ≥80% core logic (không phải metric duy nhất) | CI, contract tests, ADR |
| NFR09 | Khả năng phục hồi: backup DB hằng ngày khi staging/production, restore thử mỗi release; RPO 24h, RTO 4h dự kiến | TC-O01: restore DB + object manifest |
| NFR10 | Desktop 1280px trở lên tối ưu workspace, tablet/mobile hỗ trợ capture/review đơn giản, keyboard navigation và WCAG AA contrast | TC-UI02, Chrome/Edge/Firefox, Safari mobile nếu có |
| NFR11 | Reproducibility: dataset/model/config hash, seed, env, hardware; kết quả và GT lưu versioned; eval không có sửa tay | TC-AI02, rerun run_id mới |
| NFR12 | Tương thích Word DOCX native và PDF có text selectable; font fallback được báo cáo | TC-X01, kiểm tra OOXML + Word/LibreOffice |
| NFR13 | Khả năng mở rộng: worker concurrency configurable; queue backpressure, CPU/GPU profiles; không gắn model vào web request thread | TC-P02, 20 job queued, memory budget |
| NFR14 | Bảo toàn chứng cứ: raw text, ảnh gốc và tọa độ không bị mất khi sửa; truy hồi bản chỉnh sửa đúng revision | TC-IR01, TC-E01, compare hash |
## 4.4. Trạng thái tài liệu và job
Document state được suy ra từ revision và job: DRAFT khi chưa có revision; PROCESSING nếu có job xử lý; REVIEW_READY nếu revision đã hợp lệ nhưng chưa xác nhận; REVIEWED nếu người dùng xác nhận revision cụ thể; ARCHIVED nếu user lưu trữ; DELETING/DELETED là trạng thái lifecycle. Export job không làm mất trạng thái review. Processing job state: QUEUED → RUNNING → SUCCEEDED hoặc PARTIAL hoặc FAILED hoặc CANCELLED; RUNNING → CANCEL_REQUESTED → CANCELLED (worker kiểm tra giữa các stage). QUEUED có thể hủy trực tiếp. Không quay ngược trạng thái terminal; retry tạo job mới, liên kết parent_job_id, snapshot version/model/profile. Nếu một trang lỗi, PARTIAL và danh sách trang lỗi; export từ partial chỉ khi người dùng xác nhận rõ trang thiếu, không mặc định loại bỏ. Khi processing mới hoàn thành không tự ghi đè revision đã sửa; tạo revision candidate và người dùng chọn base.
![Vòng đời job](diagrams/job.png)

*Sơ đồ: Vòng đời job.*
## 4.5. Quy tắc nghiệp vụ xuyên module
Một tài liệu gồm danh sách page_id duy nhất, page_index bắt đầu 0, thứ tự được ghi trong snapshot job. Sửa reorder/crop/rotate khi đang xử lý tạo bản nháp mới, không ảnh hưởng job đang chạy. Mỗi job pin model version theo profile và input hash ngay lúc tạo. OCR raw và corrected_text tách biệt; mỗi correction ghi editor, timestamp, target element, old/new hash và lý do. Confidence không được đổi thành 1.0 sau sửa tay; review_status tách riêng. Mọi export trỏ revision bất biến. Các API idempotent áp dụng Idempotency-Key theo actor + route + key + request hash, xung đột trả 409. Cập nhật revision dùng If-Match và base_revision_id; xung đột trả 412/409 theo hợp đồng. Không có endpoint trực tiếp cho user tùy ý tải weights hoặc thực thi mã.
# CHƯƠNG 5. THIẾT KẾ UI/UX VÀ TRẢI NGHIỆM NGƯỜI DÙNG
## 5.1. Design system
Thiết kế giao diện ưu tiên đọc tài liệu, giảm phân tán. Nền #F8FAFC, surface #FFFFFF, chữ #172033, primary #1D4ED8, focus #2563EB, warning #9A3412, error #B91C1C, success #166534. Không dùng màu làm tín hiệu duy nhất; có icon và nhãn text. Font Inter hoặc system font hỗ trợ tiếng Việt, cỡ body 14–16px; heading 24/20/16px; line-height 1,5; grid 8px, radius 8px, border #CBD5E1. Contrast kiểm tra WCAG AA; focus ring 2px, hit target ≥44px mobile, keyboard accessible. Bounding box mặc định xanh dương; title tím, table teal, figure amber; low confidence nét đứt + nhãn “Cần kiểm tra”; selection rõ và không che chữ. Image canvas có zoom 25–400%, pan, fit page, fit width, overlay toggle, page navigator. Không dùng hình minh họa giả làm kết quả model.
## 5.2. Sitemap, user flow
![Sitemap và luồng người dùng](diagrams/ui.png)

*Sơ đồ: Sitemap và luồng người dùng.*
Trang /documents là điểm vào; /documents/new cho capture/upload; /documents/:id/prepare để reorder, crop/rotate; /documents/:id/jobs/:jobId cho progress; /documents/:id/workspace?revision=...&page=... là nơi review; /documents/:id/export cho xuất; /settings cho profile; /research (scope R) và /admin/models (scope A). Topbar hiển thị tên tài liệu, trạng thái, breadcrumb, hành động Save/Export. Sidebar gồm danh sách trang và icon status. Không tự gửi yêu cầu xử lý ngay khi camera chụp; người dùng xem preview, xác nhận, rồi submit job.
## 5.3. Đặc tả màn hình
| Màn hình / route | Bố cục và component | Tương tác, API và states | Responsive / accessibility |
| --- | --- | --- | --- |
| Dashboard /documents | List cards/table, search title, status filter, create button, quota | GET /documents, create, open; loading skeleton, empty CTA, retry | Desktop table; mobile cards; show status text and last update |
| New Upload /documents/new | Drop zone, file list, scan hint, capture switch, size limit, preview | Create doc then multipart; per-file progress, remove pending, validation errors | Keyboard file input, mobile picker; no automatic upload until confirm |
| Capture /documents/new?capture=1 | Live view, capture/retake, camera selector, crop hint, permission banner | getUserMedia, stop tracks, confirm and upload; fallback file if denied | Mobile portrait, flash only browser capability; accessible labels |
| Prepare /documents/:id/prepare | Page rail, thumbnails, rotate/corners, drag reorder, quality warnings, profile selector | PATCH pages/order and prep, GET quality, create job; preserve unsaved draft | Canvas pointer/keyboard corner move; warn before leaving unsaved |
| Quality panel | Features summary, flags, recommended retake, original preview | QualityReport per page; cannot show estimated CER as actual; retry assessment after crop | Color plus text; uncertain state, manual override |
| Processing /documents/:id/jobs/:jobId | Stage timeline, per-page statuses, progress, cancel button | SSE event id, fallback polling, cancel/retry, open partial result; no fake spinner completion | Live region with limited announcements; retry individual failures |
| Before/After workspace tab | Synced zoom, compare slider, original/canonical/selected toggle, metadata | GET artifacts refs; align canonical; expired candidate message, fallback raw reason | Split desktop; swipe/toggle mobile; keyboard slider |
| Layout overlay workspace | Canvas, legend, bounding box toggles, class and order labels | IR bbox transform; selection sync; manual class/reorder ops; warning orphan | SVG hit areas, non-color labels, reset zoom |
| OCR editor workspace | Text blocks, line refs, raw/corrected, low-confidence filter, next/prev | PATCH revision with If-Match, autosave/manual save, conflict and draft reload | Plain text editor with Vietnamese IME, keyboard navigation |
| Table editor workspace | Grid, source crop, merge/split, cell text, row/col ops, warning | replace_table validated spans; preserve text; invalid grid error cell focus | Horizontal scroll; mobile modal; do not merge noncontiguous selection |
| Reconstruction preview | Rendered PDF pages, editable/high_fidelity toggle, warnings, compare source | Export preview CPU job pinned revision; stale badge after edit, refresh | Fit width, zoom, page count mismatch explicit |
| Export /documents/:id/export | Format, mode, searchable/image PDF, partial/unreviewed confirmation, button | POST exports → job status → download; errors allow retry, preserve DOCX | Do not preselect image PDF as searchable; accessible dialog |
| History /documents/:id/history | Revisions, jobs, exports, model versions, correction counts, archive/delete | GET revisions/jobs/exports; select immutable version; confirmation delete | Filter by type/date; no content in summary log |
| Settings /settings | Profile list, local storage quota, retention, privacy, admin model status | GET profiles; admin PATCH/activate only; config invalid show field errors | Show actual mode and offline; no secrets displayed |
| Research /research | Dataset/model versions, baseline matrix, run config, metrics/CI, charts, errors | POST evaluation scoped; results empty until completed; export JSON/CSV; no test tune | Wide tables; stratified filters; charts use measured data only |

## 5.4. Wireframe Document Workspace (desktop)
![Wireframe Workspace desktop (sơ đồ bố cục)](diagrams/workspace.png)

*Sơ đồ: Wireframe Workspace desktop (sơ đồ bố cục).*
Bố cục ba vùng: rail trang 180–220px; vùng ảnh 45–55% không gian còn lại; inspector/editor 40–50%. Splitter kéo được, min panel 320px. Toolbar trên canvas gồm Original/Rectified/Selected, Compare slider, zoom, overlays và page status. Chọn bbox -> scroll editor tới element_id, highlight tương ứng; chọn paragraph -> focus polygon, không reset zoom; chọn text con highlight dòng được liên kết. Bbox từ IR canonical chuyển sang view bằng transform affine (scale + translate), không lưu tọa độ screen. Nếu original, áp H⁻¹ trước view; nếu warp phi tuyến chưa hỗ trợ, vô hiệu original overlay với giải thích.
Inspector có tabs Text, Layout, Table, Provenance. Text editor lưu plain text và style có whitelist; debounce local draft, submit patch explicit Save hoặc autosave 800ms nếu không có xung đột. Không gửi rich-text HTML tùy ý lên backend. Low-confidence list lọc và điều hướng Next/Previous; trạng thái reviewed do người dùng đánh dấu độc lập. Layout panel có reorder bằng drag và nút ↑/↓; cảnh báo chu trình/thiếu phần tử; Table panel grid với row/col labels, merge/split, thêm hàng/cột chỉ khi không phá topology, nội dung ô qua editor. Đối với bảng lỗi, hiển thị crop tham chiếu và dựng lại grid tay, đánh dấu chưa xác minh.
## 5.5. Component hierarchy và state
AppShell → DocumentNav → PageList, CanvasViewport (ImageLayer, PolygonOverlay, InteractionLayer), ReviewPanel (TextBlockEditor, LowConfidenceQueue, LayoutInspector, TableEditor, ProvenancePanel), JobProgressBanner, ExportDialog. Query cache server state (TanStack Query); local Zustand/React context giữ selection, zoom, draft patch, current page; không lưu ảnh nhạy cảm vào localStorage. API types generated từ OpenAPI, validation runtime Zod tương ứng; editor nhận IR, gửi PATCH ops; sau server response cập nhật revision/etag. Cancel in-flight request khi đổi page; stream SSE reconnect bằng event_id; fallback polling 2–5 s. URL giữ page/revision nhưng không chứa text OCR.
Responsive ≥1280px 3 panel; 768–1279px page rail thu gọn và inspector toggle; <768px capture/review một panel, tab Ảnh/Văn bản/Bảng, không ép canvas thu nhỏ. Trạng thái loading skeleton theo trang, empty CTA “Thêm ảnh”, success revision, partial banner với danh sách trang, error actionable gồm retry/crop/re-upload, offline banner không làm mất draft đang chỉnh, confirmation khi rời page chưa lưu. Preview Word render từ revision cụ thể (PDF preview) kèm cảnh báo reflow. Không yêu cầu frontend giả lập AI thành công.
## 5.6. Kịch bản kiểm thử UX và khả năng tiếp cận
U1: sinh viên upload 3 ảnh, đổi thứ tự, xác nhận trang mờ, xem Before/After, sửa một dấu, xuất DOCX; TC-UI01 ghi thao tác, lỗi, thời gian không tính inference. U2: nhân viên scan tài liệu có bảng gộp, sửa ô và đọc preview; TC-X01 kiểm tra native table. U3: job partial và retry page, revision không mất corrections. U4: người dùng keyboard Tab/Enter, zoom/overlay và reorder bằng phím; không trap focus; modal có Escape, aria-live báo progress với mức vừa phải. U5: hai tab chỉnh cùng base revision, tab thứ hai thấy conflict, cho reload hoặc sao chép draft để áp lại; không last-write-wins. U6: mobile camera permission denied hiển thị file input fallback. Không ghi telemetry nội dung ảnh/chữ; chỉ event loại, thời lượng và mã lỗi.
# CHƯƠNG 6. KIẾN TRÚC PHẦN MỀM TỔNG THỂ
## 6.1. Quyết định kiến trúc
| Phương án | Ưu | Nhược / điều kiện | Quyết định |
| Modular monolith | Dễ debug, transactional metadata, ít overhead | Worker không nên chạy trong API process | Chọn domain modules + worker riêng |
| Microservices đầy đủ | Scale từng service, team độc lập | Network, auth service, tracing, deployment phức tạp | Không chọn MVP; tách khi có đo bottleneck |
| SOA | Hợp đồng tái dùng, integration tốt | Quản trị dịch vụ, broker phức tạp | Áp dụng nguyên tắc contract, không ESB |
| AI inference service riêng | Tách dependencies, GPU isolation | RPC/serialize ảnh, vận hành thêm | Worker process/env riêng; optional internal RPC nếu xung đột |
| Event-driven | Queue, decouple long job | At-least-once, idempotency, eventual consistency | Chọn Celery + Redis broker, DB authoritative |
ADR-001: Python modular backend + React SPA, PostgreSQL metadata và local object storage abstraction, Celery/Redis xử lý nền. Một deployable API + worker AI (có CPU worker cho I/O/export), không phải microservices đầy đủ. Số module logic không đồng nghĩa số container. Worker có package inference tách dependency và model registry; nếu Paddle/PyTorch xung đột thì subprocess hoặc worker pool tách, giao tiếp artifact refs và JSON. Transactional outbox đảm bảo tạo job/dispatch nhất quán; Redis chỉ broker, không authoritative. UI và API cùng origin qua reverse proxy; không đưa object store public.
## 6.2. System context và containers
![C4 System Context](diagrams/context.png)

*Sơ đồ: C4 System Context.*
![C4 Container Diagram](diagrams/container.png)

*Sơ đồ: C4 Container Diagram.*
Context: User sử dụng browser/camera, Researcher sử dụng dashboard/CLI, Admin quản lý model. Nguồn model/dataset chỉ tải trong môi trường audit có phép, không gửi tài liệu sang dịch vụ bên ngoài. Containers: React static app, FastAPI, PostgreSQL, Redis broker, AI worker, export worker với LibreOffice sandbox, object storage local volume hoặc S3-compatible khi production. Worker không cần mở cổng public. Dịch vụ chỉ dùng file refs ngắn hạn hoặc internal mount có ACL; API kiểm tra quyền. MLflow/DVC tùy chọn nghiên cứu, không critical path inference.
## 6.3. Component responsibilities
![Module boundaries và phụ thuộc](diagrams/component.png)

*Sơ đồ: Module boundaries và phụ thuộc.*
| Component | Trách nhiệm và boundary | Hợp đồng / lỗi |
| Web SPA | Capture, upload, state, review, preview; không chạy model thật | REST/SSE, ETag, generated types |
| API auth/documents | Scope, validation, metadata, revision, signed downloads | UUID, ProblemDetails, 401/403/404/422 |
| Orchestrator | Job snapshot, outbox, scheduler, stage DAG, retry/cancel | JobSpec, StageResult, idempotent persistence |
| Quality/geometry | EXIF orientation, metrics, crop/warp, map coordinate | PageImageRef, Transform, review flags |
| Enhancement adapters | Raw, OpenCV, NAFNet_M4; candidates/fallback | CandidateResult, model_ref, error OOM |
| Detection adapters | Line polygon, layout blocks; no recognition | Polygon[], LayoutRegion[] canonical |
| VietOCR adapter | Crop recognition, confidence, vocab, text normalization | RecognitionResult, model/version |
| Table adapter | Grid detection, spans, assignment of lines | TableGrid, topology validation |
| Fusion/IR | Reading order, text grouping, provenance, schema validator | DocumentIR v1, immutable revision |
| Export | Native Word generation, PDF conversion, diagnostics | ExportSpec, output ref, warnings |
| Research | Manifest, metric runner, reports, snapshots; no user corrections | EvaluationRun, immutable dataset split |
| Storage | Object get/put atomic, sha256, quotas, lifecycle | ArtifactRef, signed URL, checksum |
| Observability | Log structured metadata, metrics, traces and audit | correlation_id, duration, no OCR text |
## 6.4. Sequence, activity, data flow và deployment
![Sequence xử lý job và lưu revision](diagrams/sequence.png)

*Sơ đồ: Sequence xử lý job và lưu revision.*
Job creation giao dịch: lock document → validate snapshot → insert job & outbox row → commit → dispatcher gửi message job_id → worker lock/lease, check terminal → lưu stage attempt/artifact → finalize candidate revision transaction. Broker delivery at least once; unique(stage_key), lease heartbeat và CAS state; duplicate delivery không tạo revision mới. Khi worker chết sau blob put trước DB commit, orphan cleanup theo TTL; khi crash sau commit trước ACK, stage key đã có nên tái sử dụng. Export job tách queue, không phụ thuộc GPU; cancel không rollback source/revision đã commit.
![Activity diagram: xử lý trang](diagrams/activity.png)

*Sơ đồ: Activity diagram: xử lý trang.*
![Data flow: source, intermediate và output](diagrams/dfd.png)

*Sơ đồ: Data flow: source, intermediate và output.*
![Deployment local / staging](diagrams/deployment.png)

*Sơ đồ: Deployment local / staging.*
## 6.5. Tech stack thống nhất và tương thích
| Layer | Chọn MVP | Phương án khác / lý do | License/kiểm soát |
| Frontend | React + TypeScript + Vite, Tailwind, TanStack Query; SVG/canvas overlay; editor custom text/table | Next.js SSR không cần vì app private; TipTap tùy chọn | MIT phần lớn; audit packages lock |
| Backend | Python 3.11 ứng viên, FastAPI/Pydantic, SQLAlchemy, Alembic | Django admin mạnh nhưng ít cần; Spring Boot tăng JVM/Python integration | FastAPI MIT; pin phiên bản sau smoke test |
| DB | PostgreSQL, JSONB cho IR snapshot | SQLite phù hợp CLI đơn người; PostgreSQL cho concurrency/constraints | PostgreSQL license; migration Alembic |
| Queue | Celery + Redis, outbox | RQ đơn giản nhưng cần retry/cancel/queue routing; Kafka quá nặng | Celery BSD; Redis phiên bản/giấy phép phải audit, có thể Valkey BSD |
| Object storage | Filesystem adapter atomic với volume; S3-compatible tùy chọn | MinIO hoặc tương đương cần license/operations audit | Không lưu blob lớn trong DB |
| AI | PyTorch + OpenCV + VietOCR + NAFNet; Paddle detection/layout; TATR khi cần | ONNX/quantization sau benchmark parity | Model code/weights/data audit riêng |
| Export | python-docx, LibreOffice headless, OOXML; PDF renderer/poppler/PDFium | PyMuPDF tùy chọn cần kiểm tra AGPL/commercial; không dùng để tránh bất ngờ license | python-docx MIT; LibreOffice MPL/LGPL thành phần; font quyền nhúng |
| Research/MLOps | JSON/CSV manifests, DVC (remote), MLflow local tùy chọn | WandB cloud không mặc định; K8s không cần | Pin image digests; không log dữ liệu nhạy cảm |
| CI/deployment | Docker Compose, GitHub Actions, pytest, Playwright, Ruff, mypy/pyright, ESLint | K8s chỉ khi scale | SBOM, scan dependency, secrets |
Không đóng đinh phiên bản library/CUDA khi checkpoint chưa được kiểm tra. G0 tạo requirements lock CPU/GPU riêng, kiểm tra import, load checkpoint, inference một trang, parity CPU/GPU. Nếu checkpoint cần Python cũ, giữ môi trường inference riêng, API contract không đổi. Chọn cấu hình sau kiểm tra license và compatibility. Phần cứng mục tiêu đề xuất: laptop CPU 4–8 core/16 GB RAM để demo nhỏ; GPU NVIDIA 8–12 GB VRAM nếu có để inference và fine-tune nhỏ; training dài có thể dùng GPU trường/lab đã được cấp quyền. Không bảo đảm batch size trước đo peak VRAM.
## 6.6. Kiến trúc lỗi, observability và ADR
Mỗi stage sinh event có job_id, page_id, stage, attempt, elapsed_ms, model_ref, status, error_code; không chứa source name nếu nhạy cảm và không text OCR. GPU memory metrics, queue depth, p95 stage latency, retry/cancel rates, artifact size, model load failure. Health /healthz liveness không load model; /readyz checks DB/broker/storage và readiness worker qua heartbeat riêng. Mỗi thay đổi kiến trúc cần ADR gồm context, decision, alternatives, consequences, benchmark, reviewer. ADR-002: IR canonical pixel + transform; ADR-003: raw không bị sửa, corrections revision; ADR-004: recognition bắt buộc VietOCR; ADR-005: metrics độc lập và frozen test; ADR-006: high-fidelity không raster-only; ADR-007: xử lý local và no external OCR by default. Các ADR đều Proposed, kiểm tra lại ở G0/G2.

# CHƯƠNG 7. DATASET ENGINEERING VÀ QUẢN LÝ DỮ LIỆU AI
## 7.1. Dataset inventory và quyền sử dụng
Bảng sau phân biệt thông tin trên nguồn công khai với bản cục bộ đã dùng. Không đồng nhất license mã nguồn, license dataset và quyền nội dung tài liệu; bản sao, ảnh gốc, nhãn, pretrained weights và model fine-tune phải có record riêng. Dữ liệu không có quyền rõ ràng đưa vào quarantine, không xuất checkpoint thương mại hoặc tái phân phối dataset.
| Dataset / nguồn (tham chiếu cuối tài liệu) | Quy mô, định dạng và annotation Verified công khai | License / giới hạn và cách dùng |
| Dataset tiếng Việt tự chuẩn bị | Unknown; yêu cầu manifest, ảnh, text line/page, source_doc_id, thiết bị | Quyền tự thu thập/được cấp phép, consent; không dùng dữ liệu cá nhân chưa được phép |
| thaodd11/VieBookRead [4] | Sách quét khoảng 1850–2003; Vietnamese/French/English; page images, OCR JSON, EPUB, pseudo-GT ZIP; số dòng chưa xác minh | Card hiển thị AFL-3.0 nhưng body CC BY-NC-4.0 và điều kiện cấm thương mại sách/phần mềm OCR; xử lý research-only, xác nhận quyền weights với chủ dữ liệu |
| iAmHieu2012/vietnamese-ocr-dataset-aggregated [15] | 3.516 hàng train, image + label, Parquet; cấp ảnh trang/đoạn, nguồn gốc chi tiết chưa ghi | MIT được card gắn; xác nhận đúng dataset đã dùng, quyền nguồn từng ảnh; không cắt line rồi gắn nhãn toàn trang |
| Hand-Picked Text-Focused DocLayNet Subset for Document Super-Resolution Tasks [5] | 1.000 train, 200 val, 200 test; cặp LR/HR trong Dataset.zip | License cụ thể chưa xác minh; phụ thuộc quyền DocLayNet gốc; check split/hashes và kích thước LR/HR trước dùng |
| DocLayNet [6] | 80.863 trang, 11 classes COCO bbox, PNG 1025×1025, PDF/JSON bổ sung; 6 nhóm nguồn | CDLA-Permissive-1.0 ở repo; không tự suy ra quyền với tài liệu dẫn xuất; check overlap với Hand-Picked |
| PubLayNet [7] | >360.000 ảnh tài liệu khoa học; COCO bbox/polygon tự sinh | Nguồn PMC OA, điều khoản dataset và từng tài liệu cần audit; domain shift với hành chính Việt |
| PubTables-1M [14] | 575.305 trang chứa bảng; 947.642 bảng có rows/cols/cells/bbox/text, VOC và JSON | Repo code MIT; license dữ liệu/weights xác minh riêng; domain tiếng Việt chưa được đảm bảo |
| VN-Real-Doc-Test (đề xuất) | 200 trang thực từ ≥80 tài liệu, ≥3 nhóm tài liệu, ≥2 loại thiết bị; GT chữ/dòng/layout/order/grid | Chỉ tài liệu được phép và loại PII; lock test; không dùng training/tuning |
| VN-Synth-Doc (đề xuất) | Tự sinh trang/line từ text và font được cấp phép; bbox, spans, order, clean/degraded | Dữ liệu do nhóm sinh, ghi license text/font; không mô phỏng test bằng nguồn cùng tài liệu |
Các con số nguồn công khai không phải số lượng mẫu đã được sử dụng trong training hiện tại. Với VieBookRead, pseudo-GT có thể sai, cần kiểm tra thủ công theo strata và đánh dấu pseudo label. Dataset Aggregated là nhận dạng cấp ảnh, thiếu provenance chi tiết nên chỉ dùng training sau kiểm tra nguồn và tránh rò rỉ. Không lấy nhãn đoạn dài làm nhãn từng crop. Hand-Picked HR/LR chưa chắc phù hợp direct shape-preserving restoration, cần audit resolution ratio và cách upsample; mục tiêu M4 phải rõ là restoration hay SR, sau đó mới chọn hợp đồng.
## 7.2. Thiết kế dữ liệu theo nhiệm vụ
| Task | Đơn vị dữ liệu / GT | Điều kiện hợp lệ | Chuyển đổi |
| Enhancement | Cặp clean/degraded hoặc real-only, masks text, severity | Cùng nội dung, khớp geometric; paired reference cùng không gian | RGB PNG lossless, record transform/seed; crop đồng bộ |
| Text detection | Trang, line polygons (4+ đỉnh), transcription, ignore flag | Polygon hợp lệ, không cắt dấu; ignore có lý do | COCO polygon hoặc Paddle det labels, giữ original |
| Recognition | Crop line/word, GT text NFC, language/script, source doc | Crop chứa đúng text theo thứ tự; không truncation | TSV image path + escaped text, vocabulary audit |
| Layout | Page, typed bbox/polygon, parent, reading order | Mapping classes rõ; annotation consistency | COCO xywh, canonical xyxy, class map |
| Table | Crop table, rows/cols, cells, spans, text, borders | Mỗi slot được phủ đúng một cell, không overlap | VOC/JSON grid, map local→page |
| End-to-end | Trang gốc, text theo order, layout, native DOCX hoặc reference structure khi có | Transcription double-check, page match, không training overlap | IR ground truth v1 + manifest hash |
## 7.3. Thu thập, annotation và quality control
Nhóm đề xuất thu 80–120 tài liệu nguồn khác nhau gồm giáo trình, văn bản hành chính giả lập/đã được cấp phép, bài học, biểu mẫu, bảng thống kê, tài liệu 1/2 cột. Không thu thông tin cá nhân thật nếu không cần; loại hoặc che trước khi đưa vào kho nghiên cứu, không đưa ảnh người dùng vào dataset tự động. Chụp mỗi tài liệu bằng scan sạch và camera ở một số ánh sáng/góc khác nhau; ghi device category, điều kiện ánh sáng, resolution, page index, group id. Nếu ảnh nhiều biến thể, tất cả nằm cùng split. Đối với benchmark thực, phân biệt bản scan tham chiếu đủ align để đo PSNR/SSIM với ảnh thực không có cặp align chỉ đo OCR/layout/quality downstream.
Quy trình: import→quarantine→validate decode/mime/dimension→hash và dedup→phân quyền→assign group split→annotate→QC→freeze version. Dùng CVAT/Label Studio hoặc công cụ tương đương; annotation guideline: mỗi dòng gồm dấu, ký tự, khoảng trắng nguyên bản; heading khác title, caption gắn hình/bảng; bảng gồm row/col spans, blank cell; reading order theo cách người đọc có thể kiểm chứng, header/footer đánh role riêng. Đánh dấu illegible/ignore bằng polygon và reason, không tùy tiện loại khỏi metric; báo coverage/ignore rate. Mỗi mẫu test có hai lượt đọc độc lập, bất đồng adjudicate; train kiểm tra ngẫu nhiên 10–20%, pseudo labels kiểm tra nhiều hơn. Định kỳ đo inter-annotator IoU, text edit distance, class agreement; ngưỡng QC đề xuất IoU ≥0,9 cho bbox rõ, text GT CER giữa annotators ≤0,01 trước phân xử. Các ngưỡng không dùng để loại ảnh khó.
## 7.4. Chia tập, loại trùng và chống leakage
Tạo source_doc_id từ identifier sách/PDF/canonical content, group_id gom edition, template, trang scan và các biến thể gần trùng. Tính SHA-256 raw, decoded pixel hash, perceptual hash (pHash) ngưỡng Hamming ban đầu ≤6 rồi kiểm tra thủ công, text normalized fingerprint/minhash cho trang/tài liệu, nguồn ISBN/metadata. Xây đồ thị liên kết các nguồn, connected components là đơn vị split; không random crop. Nếu dữ liệu có split chính thức, giữ split nếu không cross overlap; nếu chồng lấn, ưu tiên khóa test và loại các group tương ứng khỏi train/val, lưu lý do và số mẫu. Không đưa subset DocLayNet test vào train layout nếu cùng tài liệu. Đối với pretrained nguồn không biết dữ liệu, ghi contamination uncertainty, dùng tài liệu tự tạo/thực độc lập sau thời điểm phát hành nếu khả thi.
Đề xuất group split 70/15/15 cho pool nội bộ, stratify theo document_type, degradation, device, complexity; một test thực riêng 200 trang/≥80 nguồn (mục tiêu, điều chỉnh theo khả năng nhưng khóa trước chạy). Tập synthetic test riêng không thay test thực. Val dùng chọn model, thresholds, profile; test không dùng hard mining, sửa loss hay lựa chọn model. Khi có iteration sau khi xem test, công bố test đã được mở và chuẩn bị independent holdout mới cho đánh giá xác nhận. Dataset manifest có version, source, license, group_id, split, file hash, label hash, transformations; Git lưu manifest nhỏ, DVC/object store lưu ảnh. CI chạy kiểm tra giao nhau group/pHash và schema, fail nếu leakage.
## 7.5. Sinh ảnh suy giảm có kiểm soát
| Suy giảm | Cấu hình khởi đầu Proposed (normalized RGB [0,1]) | Kiểm soát/GT |
| Gaussian noise | σ 0,005–0,05, clip [0,1] | Ghi σ/seed, noise cả màu hoặc luminance |
| Motion blur | Kernel 3–15 px, góc 0–180° | Pad reflect, lưu kernel |
| Defocus blur | Disk radius 1–5 px | Lấy mẫu một lần, blur đủ nhẹ/nặng |
| Low light | gain 0,35–0,85; gamma 1,2–2,5 | Tránh clip mất hết ký tự, ghi clipping |
| Uneven illumination | trường smooth 0,4–1,2 | Low-frequency mask, vị trí/cường độ |
| Shadow | polygon/gradient blur, attenuation 0,25–0,8 | mask shadow, coverage 10–60% |
| JPEG | quality 25–85 | Encode/decode một lần; giữ clean PNG |
| Perspective | jitter góc ≤0,12×min(W,H) | H lưu; transform bbox/GT hoặc rectify trước paired loss |
| Resolution degradation | downsample factor 0,35–0,85, bicubic upsample nếu restoration same shape | Không tự tạo target SR nếu M4 chưa audit |
Trình tự đề xuất: geometric W trước nếu mô phỏng camera, blur, illumination, sensor noise, resampling, compression cuối. Nếu nghiên cứu photometric restoration, clean target phải cùng canonical geometry với ảnh degrade, warp/rectify cả hai hoặc loại geometric ở train M4. Mỗi sample có severity bin mild/moderate/severe được định nghĩa bằng tham số theo loại, calibration bằng ảnh thực; không hardcode ngưỡng thị giác toàn bộ. Tạo 1–4 biến thể train mỗi source/crop (dynamically seeded), val/test synthetic frozen seed. Clean identity samples 10–20% dự kiến giúp tránh oversmoothing. Không chọn synthetic parameters dựa trên test thực. Các dải tham số là đề xuất thử, không phải đã training.
## 7.6. OCR data và cấu trúc thư mục
Tạo corpus tiếng Việt có dấu, bao phủ 12 nguyên âm/dấu phụ, 6 thanh, đ/Đ, chữ số, dấu câu, ký hiệu %, §, đơn vị, tên riêng và viết tắt. Dùng font được cấp phép, nhiều size, bold/italic, khoảng cách, một/two column, text học thuật/hành chính. Khi sinh crop, dùng font engine hỗ trợ Unicode shaping, kiểm tra thiếu glyph; nhãn lấy từ chuỗi gốc NFC và không loại bỏ dấu. Với sách/pseudo-GT, align line boundaries qua detector+manual correction; lấy đúng đoạn nhãn, lọc crop lỗi, lưu reason. Đếm coverage ký tự/bigram/dấu, tỷ lệ label quá dài, tỷ lệ text không đọc được; hard example mining chỉ trên train/val. Dữ liệu thực dùng bbox polygon và nhận dạng, cell text; tách font/template group nếu nguồn synthetic dễ trùng.
```
data/ (external volume, no raw PII in Git)
  raw/{source}/{source_doc_id}/
  quarantine/  manifests/{version}/manifest.jsonl
  canonical/{doc_id}/{page_id}.png
  enhancement/{split}/{sample_id}/{clean,degraded}.png
  detection/{split}/{images,labels}/
  recognition/{split}/{crops,labels.tsv}/
  layout/{split}/{images,coco.json}/
  tables/{split}/{images,grid.jsonl}/
  e2e/{split}/{images,ground_truth_ir}/
  locks/{independent_test}.sha256
```
Manifest example (synthetic fixture, not real data):
```
{"sample_id":"demo-001","source_doc_id":"demo-doc",
 "group_id":"demo-group","split":"train","task":"ocr",
 "image_uri":"recognition/train/crops/demo.png",
 "text":"Tiếng Việt có dấu.","label_kind":"manual",
 "license_id":"OWNED-DEMO","source_sha256":"<sha256>",
 "degradation":{"type":"motion_blur","seed":42,"kernel":5}}
```
## 7.7. Data validation và versioning
Validate schema + decode + color channel + pixel size + label nonempty hợp lệ, NFC, vocab OOV, polygon in bounds, unique ID, split group disjoint, cell coverage, reading order DAG, no invalid file paths. Training loader fail hoặc quarantine có báo cáo, không silent skip. Lưu thống kê before/after, reasons và code commit. DVC remote access theo quyền; manifest version immutable, dataset card mô tả nguồn, split, classes, intended use và bias; test lock read-only cho researcher chạy batch, developer chỉ xem validation. Định nghĩa PII retention khác training dataset; chỉ dataset có consent mới giữ lâu. Xóa ảnh gốc theo policy khi có yêu cầu, cập nhật manifest tombstone, xem xét tái huấn luyện nếu quyền sử dụng model bị ảnh hưởng.
# CHƯƠNG 8. THIẾT KẾ VÀ HUẤN LUYỆN MÔ HÌNH AI
## 8.1. Audit model trước thiết kế training
G0 bắt buộc tạo manifest model_ref gồm family, version, repo commit, entrypoint, checkpoint hash, config hash, training_dataset_versions, input contract, output contract, preprocessing, vocabulary hash nếu OCR, license, hardware và metrics. Không nhận file pickle từ nguồn không tin; chỉ load trusted weights, dùng weights_only khi tương thích, sandbox không có network, verify tensor keys/shapes strict. So sánh state_dict với kiến trúc gốc để xác định thay đổi thật, dùng model.eval() và inference_mode(), smoke test ảnh fixture có output expected. Chỉ sau khi xác minh mới khóa config adapter. Lưu checkpoint original read-only; fine-tune tạo bản mới với lineage parent.
## 8.2. NAFNet_M4: thiết kế adapter và phương án huấn luyện
NAFNet_M4 đã được báo cáo train với subset HR/LR [5]. Không có source, config, checkpoint, log trong đầu vào nên architecture cụ thể Unknown. G0 lấy class định nghĩa, width, số encoder/decoder block, upsample scale, NAFBlock biến thể, params count, optimizer/loss/epoch, normalization, size constraint, sample inference; đối chiếu paper [1], xác nhận mô hình làm SR hay restoration. Nếu checkpoint output scale r≠1, adapter trả transform scale và không gán bbox trực tiếp sang ảnh nguồn; có thể resize candidate về canonical size bằng một phép nội suy được ghi rõ để đối chiếu, nhưng đánh giá native resolution riêng. Nếu shape-preserving, input RGB float32 [B,3,H,W] [0,1] là hợp đồng adapter đề xuất, bên trong chuyển theo config thực; output RGB [B,3,H′,W′] kèm scale, dtype, artifact ref. Pad reflect tới multiple theo architecture sau audit, unpad đúng shape; không giả định stride.
| Hạng mục | Cấu hình thử nghiệm Proposed, không phải lịch sử training | Điều kiện chốt |
| Loss cơ sở | L1 hoặc Charbonnier sqrt((x̂−x)²+ε²), ε=1e−3; thử thêm (1−SSIM) và gradient | Paired aligned; baseline trước |
| OCR-aware | L = Lpix + λs Lstruct + λg Lgrad + λo LOCR; λs=0,1; λg=0,05; λo=0,01 ứng viên | VietOCR frozen, differentiable preprocessing/teacher logits; không backprop qua argmax/edit distance |
| Optimizer | AdamW, lr=1e−4, wd=1e−4, cosine decay/warmup 5% | LR sweep trên val; log effective lr |
| Batch/crop | 256×256 hoặc 512×512, batch 4/8, gradient accumulation, AMP nếu parity | Đo VRAM; crop aligned; text masks |
| Epoch | 30–100; early stop 10 epoch không cải thiện val CER/structure guardrail | Không dùng test; save last/best, resume RNG |
| Augmentation | Photometric phù hợp, crop đồng bộ, flip chỉ nếu không hại OCR semantics (không flip chữ cho OCR-aware) | Train-only, seed/version |
| Validation | PSNR/SSIM trên cặp; CER với fixed VietOCR/crops; stroke retention, failure cases | Chọn CER chính, không chỉ PSNR |
Loss OCR-aware đề xuất: với GT line và polygon canonical, crop differentiable từ restoration, đưa vào recognition frozen, dùng teacher-forcing CE trên token labels hoặc KL giữa logits clean và restored nếu tokenizer/sequence align. Nếu VietOCR API chỉ decode string không differentiable, không dùng CER như loss trực tiếp; dùng surrogate gradient/edge text mask trước, và CER như validation signal. Loại pseudo label không tin cậy khỏi OCR-aware loss. Mặt nạ text-weighted L1/gradient giúp ưu tiên dấu nhỏ; kiểm tra halo, stroke missing và hallucinated glyph. Mục tiêu giảm CER chứ không sinh chữ mới. NAFNet baseline pretrained chỉ so nếu task/scale phù hợp; nếu không, báo N/A thay vì bóp méo đối chứng.
Inference: warm load once per worker, deterministic eval, AMP FP16/BF16 tùy GPU sau parity, CPU FP32, batch theo shape/VRAM. Với trang lớn tile 512 hoặc 1024 overlap 32–64px dự kiến, cosine/Hann blending có normalize weight và edge pad; test seam, so full vs tiled trên val, ghi profile. Khi OOM, clear refs, giảm tile/batch một lần, sau đó CPU fallback nếu còn budget hoặc raw candidate + warning; không ghi “M4 processed” khi skip. SR/tile phải giữ coordinate transform và validate output finite, dimensions, channel/range. Benchmark elapsed, peak GPU memory, throughput và CER.
## 8.3. Text Detection độc lập
Chọn PaddleOCR detector họ DB (standalone adapter, phiên bản pin sau audit). Đầu vào canonical RGB image, resize preserving aspect ratio + pad according model, output polygon/score, map ngược về canonical. Post-process binary segmentation theo threshold/unclip, NMS/merge theo overlap và alignment; threshold khởi đầu 0,3 pixel/0,5 box chỉ là candidate (tên tham số tùy model). Xác định line-level là GT chính; nếu detector xuất word, merge các từ cùng baseline dựa vertical overlap, x-gap tương đối và layout container, không nối giữa cột/table cells; ghi polygon gốc. Rotated crop lấy min-area rect hoặc perspective polygon, expand margin 5–10% chiều cao để giữ dấu; clamp biên, không crop ảnh gốc ngoài bounds. Crop hướng đọc đúng bằng orientation classifier/rule và manual flag, không xoay theo chữ từng ký tự.
Fine-tuning sau benchmark: lấy pretrained đã audit; train line polygons tài liệu Việt, mix real/synthetic, jitter perspective, low light; loss theo implementation DB (probability/binary/threshold), kiểm tra format annotation. Ưu tiên high recall (dấu, line nhỏ) và false-positive control; tune threshold trên val theo F1 và downstream CER. Nếu lỗi do detector > recognition, ưu tiên detection data thay vì OCR training. Test polygon IoU ≥0,5, matching 1:1; báo precision/recall/F1 theo text-line, detection coverage theo tổng ký tự GT được cover; không chỉ đánh giá crop đúng.
## 8.4. VietOCR: kế thừa checkpoint, training và inference
VietOCR upstream [3] có variants vgg_transformer và vgg_seq2seq; actual backbone/sequence/vocab của checkpoint Unknown. Audit config YAML, model_type, CNN backbone, input height/width min/max, normalization RGB, tokenizer, vocab order, BOS/EOS/PAD/UNK, beam/greedy, maximum sequence, state_dict keys, optimizer, original pretrained hash. Vocab mismatch làm index khác ngay cả khi số class giống; không tự thay vocab. Nếu mở rộng, migration map old/new token embedding và output rows, khởi tạo mới, fine-tune có log; không load strict false để bỏ qua lỗi một cách âm thầm.
Adapter nhận list CropRef (ảnh dòng đã chỉnh thẳng, polygon_id, parent_page, transform); resize giữ tỷ lệ theo config thực, padding/bucketing chiều rộng; nếu dài vượt max width, split tại gap chữ có confidence, giữ mapping rồi nối cẩn thận hoặc review; không cắt mất chữ. Trả raw_text, NFC text, token logprob nếu có, model_ref, confidence (nullable nếu API không có), warnings và elapsed. Tránh coi confidence sinh ra từ API là probability calibrated; nếu decoder có token probabilities, dùng exp(mean log p) bỏ BOS/EOS/PAD và length features, temperature calibration hoặc isotonic trên validation đủ lớn; đo ECE/Brier cho event exact match. Không dùng confidence alone để chọn enhancement; kết hợp coverage/disagreement.
| Hạng mục | Cấu hình bổ sung Proposed | Cách xác minh |
| Fine-tuning | freeze CNN 1–3 epoch nếu phù hợp, rồi unfreeze từng phần; AdamW lr backbone 1e−5, decoder 5e−5 | Sweep validation; so checkpoint pretrained và current |
| Batch | 16–32 crop theo width bucket/VRAM, grad accumulation | log effective batch; mask padding |
| Loss | CE cho token autoregressive (ignore PAD), label smoothing 0–0,05; nếu model CTC thì đúng contract CTC | Audit sequence modeling; không ép CE nếu khác |
| Training | 10–30 epoch, patience 5 theo val CER, mixed real/synthetic, imbalance sampler | Không dùng test; fixed seed + resume |
| Decoder | Greedy baseline; beam size 3/5 candidate nếu implementation hỗ trợ | CER/latency tradeoff val |
| Confidence | mean logprob + calibration, low flag khi score < threshold khóa val; fallback unknown | ECE và recall lỗi, review burden |
| Post-process | NFC, canonical whitespace, chỉ gợi ý sửa từ điển/regex domain; raw giữ nguyên | So raw vs post-process CER; tên riêng/số không tự sửa |
Dấu tiếng Việt: tạo thống kê lỗi by character và tone marks; dùng NFD để phân tích lỗi dấu (không tính CER chính NFD), phân biệt base char sai/dấu phụ/dấu thanh sai/mất/thêm; nhóm “0/O”, “1/l/I”, “rn/m”, “đ/d”, “ư/u”. Hard example mining dựa validation error categories, bổ sung train theo distribution thực tế, không thêm mẫu test. Đo CER riêng line oracle và detected crop; E03 pretrained vs custom cùng kiến trúc/crop, nếu pretrained khác vocab/arch thì nêu confounding và baseline riêng. Giữ max_len và tokenization nhất quán; kiểm tra exact-match và CER, WER theo whitespace token (không coi từ đa âm tiết tiếng Việt là token từ ngôn ngữ học).
## 8.5. Layout analysis
Sử dụng PP-DocLayout standalone [10] làm model ứng viên, không cần chạy PP-StructureV3 OCR mặc định; mapping source classes sang ontology IR: title, heading, paragraph, list, table, figure, caption, header, footer, page_number, formula, unknown. DocLayNet labels caption, footnote, formula, list-item, page-footer, page-header, picture, section-header, table, text, title; map footnote→paragraph role footnote; section-header→heading; list-item→list; picture→figure; text→paragraph; page_number có thể cần rule hoặc nhãn thêm, không giả định DocLayNet có class riêng. PubLayNet coarse labels map text/title/list/table/figure. Không đánh đồng section heading và title. Mapping ghi version, confidence raw và class original.
Fine-tune nếu mAP/F1 hoặc coverage thấp trên validation: 500–1.000 trang domain Việt đề xuất với annotation layout, balance class, augmentation không làm thay đổi semantic. Chọn light/medium model qua accuracy–latency Pareto; training theo official config, freeze head/low layers nếu phù hợp, LR/epochs chỉ chốt khi version pin. Đánh giá mAP@50:95, AP/class, small regions, multi-column. Detection chạy song song với layout trên cùng canonical candidate khi tài nguyên cho phép, sau đó assign line vào block bằng intersection over line ≥0,6 candidate, tie-break type priority (table/figure caption vs paragraph) và geometry. Orphan lines giữ thành paragraph unknown và warning; không drop. Figure region crop từ canonical/original aligned, không OCR text trong figure thành paragraph nếu không thuộc scope; caption tách và liên kết.
## 8.6. Table structure recognition
Bảng kẻ rõ: dùng grayscale + adaptive threshold riêng branch bảng, horizontal/vertical morphology, phát hiện giao điểm, cluster lines; infer row/col boundaries, missing interior edge gợi ý merge. Bảng không viền hoặc grid confidence thấp: TATR structure model [14] (pin weights/licensing), input crop table, output row/column/header/spanning cells. Chuẩn hóa topology: snap row/col order, intersections, assign cells to contiguous row/col ranges, validate no overlap/gap except explicit blank, merged spans; nếu conflict đánh dấu needs_review và không giả tạo table chắc chắn. OCR line trong cell sử dụng VietOCR, ưu tiên rerun detector/crop trong cell khi line chạy qua nhiều ô; assignment by centroid + intersection; giữ content order. Table layout không thể suy ra cell chỉ từ bbox table. Không chèn screenshot thay native table trong editable mode; nếu unreconstructable, export cảnh báo, có thể kèm ảnh tham chiếu + text chưa phân nhóm, không tính là editability thành công.
Fine-tuning TATR chỉ khi benchmark có nhu cầu, annotation rows/cols/spans đủ và GPU; 100–300 bảng Việt có đường kẻ/không viền đề xuất, dùng pretrained rồi domain tune; dùng GriTS topology/content và cell F1; đánh giá bảng detect separately. Không đưa tài liệu/weights không phép vào production. PP-Structure table là phương án đối chứng; nếu dùng, chỉ lấy structure, nhận dạng riêng VietOCR. Mục tiêu native grid hợp lệ và fidelity, không chỉ HTML string.
## 8.7. Hợp đồng model và registry
```
class ModelAdapter(Protocol):
    def load(self, manifest: ModelManifest) -> None: ...
    def predict(self, request: StageInput) -> StageOutput: ...
    def health(self) -> ModelHealth: ...
    def close(self) -> None: ...
# StageOutput: status, artifact_refs, records, model_ref,
# duration_ms, warnings, error_code (nullable)
```
Interface typed Pydantic/dataclasses. StageInput gồm job/page IDs, input artifact refs, canonical coordinate metadata, profile hash, seed, timeout budget; StageOutput không lưu tensor lớn qua queue/DB; ghi binary vào storage, metadata typed. Model registry status STAGED→VALIDATED→ACTIVE→RETIRED, immutable model_version; promotion yêu cầu smoke + validation + license review + compare regression; test chỉ đánh giá phiên bản frozen, không dùng chọn threshold. Model cache theo model_version, worker load once; GPU concurrency 1 ban đầu, CPU preprocessing song song giới hạn memory. Batch only compatible shape/profile/version. CPU/GPU parity compare normalized output and CER; quantization/export ONNX chỉ khi không mất dấu/coverage. Exception ModelLoadError, InvalidTensor, OOM, Timeout, EmptyDetection, InvalidTopology; retry transient có budget, permanent fail/warning; fallback audit.

# CHƯƠNG 9. THIẾT KẾ PIPELINE XỬ LÝ TÀI LIỆU
## 9.1. DAG và định tuyến thích ứng
![Adaptive Document Processing Pipeline](diagrams/pipeline.png)

*Sơ đồ: Adaptive Document Processing Pipeline.*
Pipeline xử lý theo trang, giữ thứ tự trang từ snapshot. Các page có thể song song I/O/CPU, GPU inference giới hạn semaphore. Quality assessment trước/sau geometry; candidate raw ở đây là ảnh canonical chưa enhancement, không nhất thiết byte gốc. Lưu original riêng. Layout và text detection chạy song song nếu GPU budget cho phép, nếu không tuần tự; OCR crops phụ thuộc text detection; table topology phụ thuộc layout, nhưng OCR trong cells có thể chạy theo batches độc lập. Fusion chỉ chạy khi các dependencies tối thiểu hoàn tất. Nếu detector layout lỗi, vẫn tạo text blocks từ dòng và đánh dấu layout unknown; nếu OCR core lỗi thì page không đạt, không export giả nội dung. Job gom revision qua transaction; partial có page status và warning.
## 9.2. Hợp đồng stage
| Stage ID | Input → output | Cấu hình, error và fallback | Logging / performance |
| ST01 ingest | upload/source_ref → decoded pages | validate magic, EXIF, PDF limits, reject invalid, raster at 200–300 DPI tùy size; original bất biến | pixel/dimensions, MIME, sha256, no contents |
| ST02 quality | decoded image → quality features, severity, flags | resize proxy for features, Laplacian normalized; low-light percentiles, saturation, contrast, noise, border, skew; uncertain → manual | quality vector, config hash |
| ST03 geometry | page+corner hint → canonical image, transforms | orient 0/90/180/270, homography; confidence low → manual/identity warn; noninvertible fail | H, source dims, crop area |
| ST04 enhancement | canonical → candidate images and provenance | raw always; OpenCV or M4 by policy, output checks; OOM → tiled/CPU/raw | model/version, tile, timing, output hash |
| ST05 select | candidates → selected artifact | OCR probes on same ROI, calibrated confidence/coverage/stroke guardrails; tie → raw | score components, decision reason |
| ST06 detect | selected → line polygons | DB standalone; low score/empty → raw or user review; blank page explicit | count, thresholds, model, timings |
| ST07 layout | selected → regions | PP-DocLayout; if failure, text-only provisional, warning | per-class counts, score/version |
| ST08 recognize | line crops → raw OCR results | VietOCR; batch widths, timeout; failed crop flagged, not silently discarded | token/crop counts, score aggregates |
| ST09 table | regions+line crops → topology/cell OCR | grid/TATR; invalid grid → review, preserve text; not invent missing cells | table count, topology status |
| ST10 fuse/order | regions, line results, tables → PageIR | assignment, graph/topo sort, unknown orphan handling; validation | unmatched, cycles resolved, warnings |
| ST11 persist | pages → revision | schema + semantic validate, page status, immutable sha; no overwrite | revision id, stage status |
| ST12 review/export | revision + ops → new revision/export | concurrency check, native Word; PDF converter sandbox; failure preserve DOCX | audit, diagnostics, file hash |
Stage keys = hash(job_id, page_id, stage, profile_hash, input_artifact_hashes, model_versions). attempt tracks retry, output stage ID stable; stage result includes elapsed_ms, started/finished_at, warning codes and error code. Check cancellation before each stage and batch; deadlines (proposed 120 s per page CPU, 300 s hard ceiling per page, tune with benchmark); no infinite retry. Transient network/IO retry up to 2 with exponential backoff; OOM one reduced-batch attempt; deterministic invalid input/model mismatch no retry. Store raw/canonical/selected artifacts always for user job, all variants for evaluation or research mode, temporary variants expire 24h unless consent/config. Logs contain hashes/metrics, not image pixels or OCR content.
## 9.3. Quality assessment và policy
Features: gray p05/p50/p95, fraction dark/bright clipped, local contrast percentile, normalized Laplacian variance (rescale proxy long edge ~1024), noise estimate MAD high-pass in flat regions, shadow from low-frequency illumination, skew angle/confidence, border quad coverage and aspect plausibility, text smallness estimate. Do not infer ground truth CER from no-reference metric. Train a small quality classifier/regressor only if labeled validation data sufficient; MVP rules with thresholds fitted on validation (not hardcoded arbitrary camera-specific variance). Track severity based on per-degradation calibration. Severe crop loss, overexposure, or motion blur with unreadable text → show recapture recommendation, allow best effort marked review.
| Condition | Candidates | Gate / fallback |
| Quality high | raw; optional probe only | Skip if no quality flags, preserve raw; no M4 by default |
| Low light / low contrast | raw, CLAHE/gamma; M4 only if trained domain covers | protect clipped/diacritics; compare OCR probe |
| Noise | raw, bilateral/denoise, M4 | do not smooth thin strokes; lower score choose raw |
| Blur | raw, light unsharp, M4 if supported | edge halo/over-sharpness guardrail |
| Shadow / uneven light | raw, illumination normalization, M4 if supported | preserve dark text and figures; severe shadows warning |
| Skew / perspective | geometry first; raw canonical + others as appropriate | if uncertain corners ask user; no full warp hallucination |
| Multi-column / table | same canonical candidate; layout/grid separate branches | keep polygons and cell boundaries; use raw for figures if enhancement modifies them |
| Multi-page | per-page policy and model pin per job | page failure partial, preserve order, review before export |
Adaptive score proposal on validation: S(c)=w1·C(c)+w2·R(c)−w3·D(c)−w4·A(c)−w5·T(c). C is median calibrated line confidence on matched probes (0–1); R is relative detected text area/line coverage compared with union ROI, clipped, not GT; D is normalized text disagreement between raw and candidate on common regions; A is artifact penalty based on edge/stroke change and clipping; T is normalized latency. Disagreement may signal real improvement, so do not reject only because text differs; gate catastrophic coverage drop, excessive clipping/edge change. Example initial weights 0,50/0,25/0,10/0,10/0,05, Δmin=0,03 (proposed, tune on validation, not claims). Probe ROI chosen from raw/union candidate detections, same polygon canonical for both, include random regions to avoid selecting only easy words. If confidence unavailable/unreliable, use geometry/quality checks and conservatively choose raw or explicitly user-selected candidate. If all scores similar, prefer cheaper/raw. On validation measure oracle best vs policy regret (CER selected − CER oracle) and selection rate. Test without GT-based candidate picking.
## 9.4. Pseudocode orchestration
```
def process_page(spec, page, adapters):
    check_cancel(spec.job_id)
    source = decode_and_validate(page.source_ref)
    qc = quality(source)
    canonical, transform = rectify(source, qc, page.corner_hint)
    qc2 = quality(canonical)
    candidates = {"raw": canonical}
    for method in policy.candidates(qc2, spec.profile):
        try:
            cand = run_enhancer(method, canonical, spec)
            if validate_candidate(cand, canonical):
                candidates[method] = canonicalize(cand)
        except RecoverableStageError as e:
            record_warning(method, e.code)
    if spec.profile.mode == "auto":
        selected, decision = choose_with_probes(candidates, adapters, spec)
    else:
        selected, decision = force_or_fallback(candidates, spec.profile.mode)
    persist_selection(selected, decision, transform)
    check_cancel(spec.job_id)
    lines, regions = run_detection_and_layout(selected, adapters)
    crops = crop_rectified_lines(selected, lines)
    ocr = adapters.vietocr.predict(crops)
    tables = recognize_tables(selected, regions, lines, ocr, adapters)
    ir = fuse_and_order(lines, regions, ocr, tables, transform)
    validate_page_ir(ir)
    return persist_page_result(ir, spec)
```
```
def choose_with_probes(candidates, adapters, spec):
    if len(candidates) == 1: return candidates["raw"], "RAW_ONLY"
    rois = shared_probe_regions(candidates, max_rois=12)
    raw = score(candidates["raw"], rois)
    best = raw
    for cand in candidates.values():
        s = score(cand, rois)
        if passes_guardrails(s, raw) and s.value > best.value:
            best = s
    if best.value - raw.value < spec.profile.min_gain:
        best = raw
    return best.image, best.provenance
```
Profile force raw/traditional/m4 vẫn được phép để nghiên cứu; nếu forced M4 không load được, product fallback raw với warning, evaluation strict ghi run failure thay vì silently dùng raw. Profile eval pin deterministic flags, no random UI correction, artifact intermediate retention. Không dùng threshold eval test để tune. Cấu hình ví dụ trong handoff; keys có validation, version, model refs và config hash.
## 9.5. Kiểm tra chất lượng giữa các stage
Input: reject decode fail, quá pixel/page, EXIF invalid, zip/PDF bomb; không ghi source thành công nếu validation thất bại. Geometry: verify H finite/invertible, area bounds, no invalid points; identity nếu không đủ tin cậy. Enhancement: finite RGB, compatible dimensions, range, no extreme contrast/clipping, text-aware guardrails; giữ original/canonical. Detection: polygons within page, positive area, no duplicate IDs, orphan region flags. OCR: NFC, max length, vocabulary coverage, score nullable, per-crop errors; nếu không có text nhưng ảnh có text detected, warning not empty success. Layout/table: validate assignment, order uniqueness, all cells cover grid; invalid table review. IR: JSON Schema + semantic checks, version, IDs, bbox and transforms, content/structure coverage. Export: open ZIP docx, check document.xml text/tables, ensure no external relationships, preview PDF convertible; lỗi conversion không làm mất Word. Những kiểm tra này khác với metric khoa học (GT unavailable in runtime).
## 9.6. Nghiên cứu latency và concurrency
Tách image decode/preprocess CPU (pool 2–4 threads/processes giới hạn RAM) khỏi GPU. GPU worker batch OCR crops theo width, prefetch nhỏ; không chạy hai restoration lớn cùng GPU mặc định. Table fallback nặng chỉ ở vùng bảng. Cache immutable outputs theo stage_key, không cache theo filename; không reuse output cross owner nếu privacy chưa bảo đảm. Bounded queue, user quota, fail fast 429/503 khi quá tải, heartbeat/lease timeout. Measure total elapsed gồm queue wait và inference, stage timings, memory, selected route, p50/p95. Tối ưu ONNX/tensorRT/quantization không nằm trong MVP nếu chưa parity; export native on CPU worker. Trường hợp GPU unavailable, CPU profile giảm resolution có ghi transform, không giảm quality test chỉ để đạt latency.
# CHƯƠNG 10. PHÂN TÍCH BỐ CỤC VÀ TÁI TẠO TÀI LIỆU
## 10.1. Document IR v1: mô hình và quy tắc
IR là contract giữa AI, UI, exporter và evaluation, không gắn framework model. Document có schema_version, document_id, revision_id, parent_revision_id, document metadata (title, locale, created_at), job provenance, page_order và pages. Page có page_id/index/status, original/selected refs, width_px/height_px, source dimensions, homography, page physical size mm nullable, orientation, margins estimate, columns, elements, reading_order, warnings. Tọa độ canonical pixel top-left, x sang phải, y xuống, bbox [x_min,y_min,x_max,y_max] half-open, floats, 0≤x_min<x_max≤W; polygon points canonical. Normalized optional được derived x/W,y/H, không lưu như nguồn chuẩn. EXIF normalize trước source geometry, record exif transform trong original metadata. H maps oriented source → canonical; inverse dùng overlay; dense warp ngoài MVP, không giả vờ inverse homography. Crop-local coords → canonical bằng homography/offset; mọi rescale/pad phải inverse trước trả polygons. Khi canonical page physical size không biết, mặc định A4 portrait/landscape theo ratio và warning “estimated”, không giả DPI ảnh camera.
![Document IR và vòng đời revision](diagrams/ir.png)

*Sơ đồ: Document IR và vòng đời revision.*
Element kinds title, heading, paragraph, list, table, figure, caption, header, footer, page_number, formula, unknown. Element có element_id, class, bbox/polygon, source_region_id, reading_order qua page list, parent_id optional, confidence (layout), text raw và corrected, lines với bbox/score/raw, style estimated gồm font_family, size_pt, bold/italic, alignment, spacing; attributes role, caption_for, heading_level, list_type, col_id; table grid optional, image_ref optional; provenance stage/model refs, review status. TableGrid rows/cols, cells mỗi cell (row,col zero-based, rowspan/colspan ≥1, bbox,text,lines, header bool); merged cell anchors unique, mỗi slot đúng 1 cell, blanks explicit. Bbox của cell nằm trong table (tolerance documented). Figure image_ref từ crop canonical/original aligned, caption relation; header/footer riêng khỏi main reading order role, nhưng page-level evaluation canonical sequence gồm các thành phần đọc được theo policy Chương 13. User corrections immutable revision events, raw untouched; schema changes: additive optional minor version backward-compatible, breaking major migration explicit and tested; exporter reject unknown major. JSON Schema Draft 2020-12 trong handoff, semantic validator kiểm tra quan hệ liên trường, không chỉ schema.
## 10.2. JSON minh họa và validation
Ví dụ rút gọn cho một trang; IDs/paths chỉ fixture; xem contracts/document_ir.schema.json và document_ir.example.json để có schema và ví dụ hoàn chỉnh, được kiểm tra bằng validator. Không tự coi example là kết quả inference thật.
```
{
 "schema_version":"1.0.0","document_id":"demo-doc",
 "revision_id":"rev-demo-1","parent_revision_id":null,
 "page_order":["p1"],"pages":[{
  "page_id":"p1","page_index":0,"status":"ready",
  "width_px":1600,"height_px":2263,
  "coordinate_system":"canonical_px_top_left",
  "elements":[{"element_id":"e1","kind":"heading",
    "bbox":[120,90,1300,160],"text_raw":"THÔNG BÁO",
    "text_corrected":null,"confidence":0.94,
    "style":{"heading_level":1,"alignment":"center"},
    "review_status":"unreviewed"}],"reading_order":["e1"]
 }]
}
```
Semantic validation: page_order permutation of page IDs, indexes consistent; all IDs unique within document revision; every top-level readable element in reading_order exactly once, exclude table children (flatten within table row-major), header/footer included in canonical page sequence by explicit rule; relations refer existing same-page IDs, no parent cycles; line polygons in bounds; table spans not outside row/col and no overlap; image_ref must exist and belong document; corrected_text null means raw, empty string is intentional correction; confidence in [0,1] or null; page status failed allows empty elements + nonempty warning; transforms invertible and dimensions >0. Backend rejects invalid edits and records validation error with field path. Exporter never processes unvalidated IR.
## 10.3. Reading order và grouping
Algorithm: identify spanning title/header/footer and figure/table blocks, estimate column gutters from x projections and layout whitespace; partition page into horizontal bands at full-width elements; within band cluster blocks into columns by x overlap/gutter, left-to-right columns (Vietnamese), top-to-bottom within each; create directed edges for same-column y relation, full-width barrier precedence, caption adjacency (caption before/after based on position and role), table treated as single element. Header first, footer/page number last; repeated headers across pages retained per-page; if evaluation mode dedup header disabled. Weight edges confidence from geometry; if cycle, remove lowest-weight ambiguous edge, flag order uncertain, stable tie-break y,x,element_id; topological sort. When layout fails, use recursive XY-cut + text lines heuristic; no dropping orphan lines.
Group line into paragraph if same block/column, baseline gap ≤1.5× median line height candidate, left-edge alignment within tolerance or first-line indent, similar text size and no bullet/heading break; estimate line spacing by median baseline difference. Detect bullets/numbered prefixes only if source shows them; keep original prefixes if list mapping ambiguous. Join wrapped lines with space by default, preserve hyphen unless explicit soft-hyphen rules and review; do not autocorrect punctuation or names. For mixed scripts or formulas, retain raw and warning. Title/heading classification from model + relative font height/center/bold/spacing, heading hierarchy by size clusters and sequence, not semantic hallucination. Confidence low -> review.
```
for band in split_bands(page.elements, spanning_blocks):
    columns = infer_columns(band)
    for column in sorted(columns, key=lambda c: c.left):
        add_vertical_edges(column.elements)
    add_column_precedence(columns)
add_header_footer_edges(); add_caption_edges()
while graph.has_cycle():
    remove_weakest_edge_in_cycle(); flag_review()
reading_order = stable_topological_sort(graph)
```
## 10.4. Ước lượng style và physical mapping
Map pixel→point: if page width_mm measured, scale_x = width_mm/25,4×72 / W; height similarly; if no measurement, use target page size A4 and scaling based on fit inside margins. Bbox line height × scale approximates font size but includes ascenders/descenders and interline; calibrate coefficient by synthetic fonts, cap estimated range 8–36pt, keep confidence/estimated flag. Font family: if no font classifier/metadata, default Times New Roman or Noto Serif/Carlito per profile, not claim exact original. Bold/italic only when confident or user marks; alignment from x positions relative column and right edge, center from symmetry, justify only if evidence. Paragraph before/after spacing, indent and line spacing from relative distances, clamp extreme values. Margins from content bounds and physical size with minimum printable margin 10–15mm; review configurable. Use Word styles Normal, Title, Heading 1/2/3, List Paragraph, Caption, Table Text; no full page image to imitate structure.
## 10.5. Editable Mode và High-Fidelity Mode
Editable Mode: native paragraphs/runs with text and style, real heading styles, list numbering via OOXML where possible, actual tables, image crops and captions, page breaks for original page boundaries when feasible. Header/footer repeated blocks identified by position+text similarity; map to section header/footer if stable, otherwise retain as page body with warning to avoid changing content. For 2-column, use sections with w:cols; title across width via continuous section transitions, explicit column breaks when needed. If complex independent blocks cannot map to flow, preserve reading order in one column with warning. Images inline anchored near caption; fit to column/page width, maintain aspect ratio. Word may reflow/paginate due fonts; not promise pixel perfect.
High-Fidelity Mode: use sections, measured page geometry, column widths, paragraph spacing, table fixed width and cell merges, controlled page/column breaks; selectively use editable text boxes/anchored drawing shapes only if native text and compatibility tested (OOXML wps/tbxContent; not required MVP). Avoid using full-page images or invisible text as a substitute for editable text. For layouts that cannot be represented, warn and fall back to flow; record fidelity diagnostics per page. Option for image-only PDF is separate and clearly marked, not DOCX success. Text size min 8pt guideline; if overflow, reflow or new page rather than unreadable shrinking. User corrections take precedence over model guesses.
## 10.6. Table reconstruction and export algorithm
Build native table rows×cols using python-docx; compute column widths from normalized boundaries or distribute evenly; table layout fixed in high fidelity, autofit in editable mode if appropriate. For spans merge top-left anchor to bottom-right contiguous area using cell.merge, only write anchor text once; preserve blank cells; table headers repeat first header rows only if flagged, prevent splitting rows when feasible; no duplicate OCR text. Mixed line breaks in cells maintained; don't duplicate cell text as paragraph. Use grid validation before creating. If invalid topology, show warning with crop plus plain editable text if user allows partial; not counted as native table success.
```
def export_docx(ir, mode, output):
    validate_ir(ir); doc = init_document(mode, ir.metadata)
    for page in ordered_pages(ir):
        apply_page_setup(doc, page, mode)
        for eid in page.reading_order:
            e = page.by_id(eid)
            if e.kind == "table" and valid_grid(e.table):
                t = doc.add_table(rows=e.table.rows, cols=e.table.cols)
                set_widths(t, e.table, page, mode)
                for c in e.table.cells:
                    cell = merge_span(t, c)  # anchor only
                    write_cell(cell, effective_text(c), c.style)
            elif e.kind == "figure":
                insert_image_crop(doc, e.image_ref, fit_width(e, page))
            else:
                write_native_paragraph(doc, effective_text(e), e.style)
        end_page_or_section(doc, page, mode)
    save_atomic(doc, output)
    return validate_ooxml_and_render(output)
```
Effective text returns corrected if not null else raw. For table cell, same rule. Header/footer routed via section handler; pseudocode simplified, implement separate renderer for native list/heading/caption. Export spec contains revision_id, mode (editable/high_fidelity), format (docx/pdf/searchable or image PDF via pdf_kind), include_unreviewed/partial consent, page range default all, output title sanitized; immutable output with SHA, warning list and diagnostics (native text count, tables count, page overflow/reflow, missing assets).
## 10.7. PDF, preview và compatibility
Searchable PDF: generate DOCX native and use LibreOffice headless to PDF (isolated profile, no macros, no network, timeout), ensure Unicode text extraction and selection; PDF may differ pagination, compare source page mapping via markers. Alternative scanned searchable PDF (future) image background + invisible text layer aligned with OCR bbox, distinct product mode, not editable Word. Image PDF: raster pages selected/original with explicit pdf_kind=image, not searchable. Preview uses same converter as PDF export pinned fonts; preview tied to revision/mode; refresh after edits, show stale badge. If LibreOffice conversion fails, return DOCX download and PDF failed error, retry export only. Test Word and LibreOffice rendering on sample docs; fonts embed when allowed or document fallback. Visual similarity measured after rasterizing source/output aligned at common DPI and reporting reflow/missing pages; not compare unrelated pages as if matched. Content, layout and editability separate metrics.
## 10.8. Example review workflow and synchronization
A title has OCR “THÔNG BAO” raw; user corrects “THÔNG BÁO” via op replace_text target element e1. API checks owner, base revision, If-Match, target exists; transaction inserts revision v2 with raw unchanged, corrected_text, audit correction event; UI updates revision and confidence remains model's original. If user changes class from paragraph to heading, validate style and order; if reorder, new reading_order is permutation; if merge cells, topology validated, preserve text and reason. Export v1 is unchanged; v2 creates new artifact. Concurrent edit of v1 fails, UI shows conflict. Reprocess job from images creates candidate v3; do not auto-apply v2 corrections if bbox/eid changed; optional reconciliation by matching coordinates/text with user confirmation. IR validation, optimistic concurrency and provenance are mandatory to make export repeatable.

# CHƯƠNG 11. THIẾT KẾ CƠ SỞ DỮ LIỆU VÀ LƯU TRỮ
## 11.1. Mô hình logical và quyết định lưu trữ
PostgreSQL giữ metadata, ownership, lifecycle, jobs, model registry, revisions và metrics. JSONB cho IR snapshot bất biến (schema validated), vì layout có nhiều kiểu phần tử khác nhau và revision cần toàn bộ dữ liệu nhất quán; không đồng thời lưu mutable OCR text ở nhiều bảng. Document elements/OCR/layout/table là các object có cấu trúc trong revision IR; khi cần query nhanh, tạo projection read-only (document_elements_index) theo revision, có thể rebuild từ IR, không phải nguồn sự thật. Blob ảnh, crop, weights, DOCX/PDF, báo cáo benchmark lớn lưu object store, metadata có checksum. Người dùng không được dùng path do họ cung cấp để truy cập file. DB và object store phải backup cùng manifest.
![ERD logical (các quan hệ lõi)](diagrams/erd.png)

*Sơ đồ: ERD logical (các quan hệ lõi).*
## 11.2. Data dictionary
| Bảng | Trường dữ liệu chính | Ràng buộc / index | Vai trò |
| --- | --- | --- | --- |
| users | id UUID PK, email, password_hash, role, status, created_at | unique email lower-case; role owner/researcher/admin | Auth, owner scope |
| sessions | id UUID PK, user_id FK, token_hash, expires_at, revoked_at | unique token_hash; index expiry | Session auth, no raw token |
| processing_profiles | id text PK, config JSONB, config_sha, created_by, active | immutable config version, active flag | Profile resolves models and thresholds |
| documents | id UUID PK, owner_id FK, title, locale, lifecycle, current_revision_id, row_version, timestamps | owner+updated index, soft deletion; pointer checked composite FK | User document root |
| artifacts | id UUID PK, document_id nullable FK, kind, object_key, sha256, mime, size_bytes, width/height, created_at, expires_at | unique object_key; sizes positive, owner scope via doc | Source, page, selected image, export/research blob |
| source_files | id UUID PK, document_id FK, artifact_id FK, display_name, media_type, page_count | unique artifact_id, page count positive | Immutable upload provenance |
| document_pages | id UUID PK, document_id FK, source_file_id FK, page_index, source_page_index, original_artifact_id, prepare_json | unique doc+index deferrable; reorder transaction | Snapshot source order and geometry hints |
| ai_models | id UUID PK, family, task, created_at | unique family/task | Model family registry |
| model_versions | id UUID PK, model_id FK, version, manifest JSONB, checkpoint_key/hash, status, created_at | unique model/version; single active per model if policy; license audit | Immutable model version refs |
| processing_jobs | id UUID PK, document_id nullable FK, kind, status, progress, profile_id FK, spec JSONB, parent_job_id, revision_id, lease_until, timestamps | status/progress constraints; doc+created, queue index | Process/export/preview/delete; evaluation run linked separately |
| processing_stages | id UUID PK, job_id/page_id FK, stage, stage_key, state, attempt_count, output_ref, result_json, timestamps | unique job/page/stage/key; no silent overwrite | Durable stage outcomes |
| job_events | id bigserial PK, job_id FK, event_type, payload JSONB, created_at | index job/id, TTL; no text | SSE/reconnect |
| outbox | id UUID PK, job_id FK, event_type, payload, published_at, created_at | partial pending index | Reliable dispatch |
| document_revisions | id UUID PK, document_id FK, revision_no, parent_revision_id, job_id, ir JSONB, ir_sha, review_state, created_by, created_at | unique doc/revno and doc/id; immutable IR | Document IR as source of truth |
| user_corrections | id UUID PK, revision_id FK, user_id FK, element_ref, operation, old_hash, new_hash, created_at | no raw content duplicated; audit | Revision audit trail |
| export_files | id UUID PK, document_id/revision_id/job_id/artifact_id FK, format, mode, pdf_kind, diagnostics, created_at | unique job_id, no export overwrite | Output file and validation |
| dataset_versions | id text PK, manifest_key, manifest_sha, split_sha, license_state, created_at | immutable approved version, locked test | Research inventory |
| evaluation_runs | id UUID PK, dataset_version_id FK, config, model_refs JSONB, status, artifacts_ref, created_by, timestamps | run config hash; immutable results | Baseline/ablation jobs |
| evaluation_metrics | id UUID PK, run_id FK, metric_name, stratum, value nullable, n_docs/pages/chars, ci_low/high, reason | unique run/metric/stratum; null needs reason | Metrics actual only |
| idempotency_keys | actor_id FK, route, key, request_hash, response JSONB, expires_at | PK actor/route/key | Safe retry semantics |
| system_logs | id bigserial PK, actor_id nullable, correlation_id, action, target_ref, severity, metadata JSONB, created_at | index created_at; privacy TTL | Audit metadata without OCR text |

## 11.3. Constraints, indexes và transaction boundaries
Primary UUID, FK owner/document/job/revision và ON DELETE theo policy. Documents.current_revision_id nullable, composite FK (document_id, revision_id) tránh trỏ revision tài liệu khác, kiểm tra trong transaction. Unique(document_id,page_index) deferrable hoặc reorder qua vị trí tạm trong một transaction; source files immutable. Unique(document_id, revision_no), Unique(job_id,page_id,stage,stage_key) bảo đảm idempotency. Processing stages giữ attempt_count và attempt events; final result references artifact. Check sizes >0, statuses enum, progress 0..100, row_version nonnegative. Với artifact source FK liên kết tài liệu; model/dataset artifact tách scope. ETag từ canonical JSON SHA-256; validate JSONB và semantic IR trước insert. Không index toàn bộ IR hoặc OCR content mặc định vì chi phí/quyền riêng tư; search document title local optional, full-text OCR chỉ khi cần và opt-in.
Index jobs(status, created_at) partial queued/running; jobs(document_id, created_at desc); documents(owner_id, updated_at desc) where deleted_at is null; pages(document_id,page_index); revisions(document_id,revision_no desc); artifacts(document_id,kind); exports(revision_id,created_at desc); evaluation_metrics(run_id,metric_name,stratum); outbox(published_at, created_at) where published_at null; idempotency(actor_id,route,key) unique. Use EXPLAIN and actual query plan before adding indexes. Transaction lock doc row for revision, reject expected base mismatch; current_revision pointer update and correction event commit together. Outbox row insert with job; dispatcher SELECT FOR UPDATE SKIP LOCKED and mark published after send; duplicate queue delivery accepted. Use optimistic job lease with expiry and heartbeat; terminal state compare-and-swap. Read consistency: API queries primary DB; Redis cache optional, no authoritative state.
## 11.4. File storage structure và retention
```
objects/{owner_id}/{document_id}/source/{artifact_id}.bin
objects/{owner_id}/{document_id}/pages/{page_id}/{artifact_id}.png
objects/{owner_id}/{document_id}/jobs/{job_id}/{stage}/{artifact_id}
objects/{owner_id}/{document_id}/exports/{export_id}/{artifact_id}.docx
models/{family}/{version}/{sha256}.weights
research/{dataset_version}/{run_id}/{artifact_id}.json
```
Internal object key random UUID, no user filename path; normalized key allowlist, no symlink follow, atomic write temp + fsync + rename; store MIME, size, sha256, dimensions, role, owner/doc and retention class. Signed URL or API download authenticated, expires 5 minutes Proposed; Content-Disposition attachment sanitized, no execute inline unsafe types. Original, selected, IR, exported files retained per doc retention; optional candidate/crop TTL 24h after job unless research consent, no references deleted until dependent revision/export removed. Tombstone document immediately hides content and revokes download; worker checks deleting state; async purge after cancel jobs, remove blobs and related metadata, retain minimal non-content audit only per policy. Default 30 days last activity (configurable), purge within 24h; backup retention separate (7–30 days Proposed), explicit restore policy to avoid resurrection after delete. Model weights and research corpus managed separately from user files, not automatically deleted or shared across owner.
## 11.5. Physical schema và migration strategy
Bộ handoff có `contracts/schema.sql` với PostgreSQL DDL khởi tạo, constraints và indexes. Đây là baseline Proposed, chưa chạy PostgreSQL thật; chuyển Alembic migration 0001, chạy upgrade/downgrade trong DB test. Quy trình expand–migrate–contract cho breaking schema: add nullable column/index concurrently khi cần, deploy writers dual-read only temporarily, backfill idempotent batches, verify, enforce NOT NULL rồi remove old field sau release. IR major migration tạo revision mới, giữ v1 export đọc được; không rewrite original snapshots. DB backup trước migration, dry run và rollback restore nếu destructive. Local dev database seeded fixture không chứa dữ liệu thật. Model registry write scope admin, dataset rights reviewed; evaluation runs immutable status, metric value nullable với reason nếu N/A. JSON schema/SQL names thống nhất với API adapter; SQL migration không thay thế semantic validation.
# CHƯƠNG 12. THIẾT KẾ API VÀ TÍCH HỢP HỆ THỐNG
## 12.1. Quy ước REST và authentication
Base /api/v1, content-type application/json hoặc multipart cho upload; UTF-8; ID UUID; ISO 8601 UTC; request_id/correlation_id. Metadata GET trả 200, create 201, async 202, deletion 202; validation 422, invalid type 415, too large 413, 401 unauth, 403 scope, 404 resource unavailable (không leak owner existence), 409 state/idempotency conflict, 412 ETag mismatch, 429 quota, 503 worker/store unavailable. RFC 9457 style problem: type, title, status, code, detail, request_id, errors list with path/message. Không gửi stack trace/absolute path/recognition text vào lỗi. Auth local dev single owner seeded; remote session cookie HttpOnly Secure SameSite=Lax, CSRF token for mutating requests, password Argon2id, rate limit login; optional OIDC phase v1. API clients must use credentials and X-CSRF-Token when session. Role scopes U/R/A; research/admin checks separately. Internal worker not public API, uses DB/queue under least privilege; no direct user-specified model path.
## 12.2. API catalog
Bảng chi tiết dưới đây là contract đề xuất; OpenAPI 3.1 machine-readable trong handoff cung cấp request/response schemas, examples, parameters, status/error codes; ID examples là fixture hợp lệ. Error codes chung: AUTH_REQUIRED, FORBIDDEN, NOT_FOUND, INVALID_INPUT, UNSUPPORTED_MEDIA, FILE_TOO_LARGE, REVISION_CONFLICT, JOB_CONFLICT, QUOTA_EXCEEDED, SERVICE_UNAVAILABLE. Một job document xử lý cả pipeline; stage-specific actions chỉ researcher dùng qua profile/stage subset, không bypass core.
| Method / endpoint | Actor / chức năng | Request → response (schema) | Success | Validation chính |
| --- | --- | --- | --- | --- |
| POST /auth/login | public / Xác thực session | LoginRequest → Session | 200 | Email valid, password ≥8; rate limit, secure cookie |
| POST /auth/logout | U/R/A / Thu hồi session | None → None | 204 | CSRF; revoke session |
| GET /auth/me | U/R/A / Thông tin actor hiện tại | None → Session | 200 | Valid session |
| POST /documents | U / Tạo document | DocumentCreate → Document | 201 | Title 1–200 chars; locale vi-VN |
| GET /documents | U / Danh sách tài liệu | None → DocumentList | 200 | limit 1–100; cursor opaque; owner filter |
| GET /documents/{document_id} | U / Chi tiết tài liệu | None → Document | 200 | Owner check |
| PATCH /documents/{document_id} | U / Đổi metadata hoặc archive | DocumentPatch → Document | 200 | Only title/lifecycle; cannot restore deleted |
| DELETE /documents/{document_id} | U / Tombstone và purge async | None → Job | 202 | Owner, cancel active jobs; no content after tombstone |
| POST /documents/{document_id}/sources | U / Upload JPG/PNG/PDF, camera/scanner indirect | Upload → UploadResult | 201 | ≤25 MiB/file, ≤40 pages, ≤25MP/page, magic+decode |
| GET /documents/{document_id}/pages | U / List pages theo thứ tự | None → PageList | 200 | Owner, no raw content inline |
| PATCH /documents/{document_id}/pages/order | U / Đổi thứ tự trang | PageOrder → PageList | 200 | Permutation of current pages; snapshot unaffected |
| PATCH /documents/{document_id}/pages/{page_id}/prepare | U / Góc crop/rotation | Prepare → Page | 200 | Four corners, convex/in bounds, angle enum |
| GET /documents/{document_id}/pages/{page_id}/quality | U / Quality report hiện có | None → Quality | 200 | If not computed return status pending |
| POST /documents/{document_id}/pages/{page_id}/quality | U / Queue quality assessment | None → Job | 202 | Authorized page; budget; no inference inline |
| POST /documents/{document_id}/jobs | U / Xử lý pipeline (image/detect/OCR/layout/table) | JobCreate → Job | 202 | Profile exists, page subset, idem key; active conflict |
| GET /documents/{document_id}/jobs | U / Lịch sử xử lý | None → JobList | 200 | limit/cursor; owner |
| GET /jobs/{job_id} | U/R/A / Job status/progress | None → Job | 200 | Owner or researcher/admin scope for own authorized jobs |
| GET /jobs/{job_id}/events | U/R/A / SSE progress stream | None → SSE | 200 | Same owner; Last-Event-ID, heartbeat, fallback GET |
| POST /jobs/{job_id}/cancel | U/R/A / Yêu cầu hủy job | None → Job | 202 | Nonterminal; repeated cancel idempotent |
| POST /jobs/{job_id}/retry | U/R/A / Retry lỗi (job mới) | Retry → Job | 202 | Failed/partial; same pinned version; idem key |
| GET /documents/{document_id}/revisions | U / List immutable revisions | None → RevisionList | 200 | Owner; cursor/limit |
| GET /documents/{document_id}/revisions/{revision_id} | U / IR snapshot | None → IR | 200 | Owner, correct document; ETag |
| PATCH /documents/{document_id}/revision | U / Chỉnh text/layout/order/table/bbox/review | RevisionPatch → Revision | 201 | If-Match/base required; validated ops; 412 conflict |
| POST /documents/{document_id}/exports | U / Xuất Word/PDF hoặc preview | ExportCreate → Job | 202 | Immutable revision, warnings confirmed, format/mode, idem key |
| GET /documents/{document_id}/exports | U / Danh sách exports | None → ExportList | 200 | Owner; limit/cursor |
| GET /exports/{export_id} | U / Export metadata & diagnostics | None → Export | 200 | Owner, revision pinned |
| GET /exports/{export_id}/download | U / Download file | None → Binary | 200 | Owner, no tombstone, sanitized attachment |
| GET /artifacts/{artifact_id}/download | U/R/A / Source/selected/crop authorized download | None → Binary | 200 | Scope ownership or approved research, no arbitrary key |
| GET /profiles | U/R/A / Processing profiles read | None → ProfileList | 200 | Only active allowed for U |
| POST /admin/profiles | A / Register immutable profile version | ProfileCreate → Profile | 201 | Config validation, active model refs/license |
| GET /admin/models | A / Model registry list | None → ModelList | 200 | Admin only; no local checkpoint path exposed |
| POST /admin/models/{model_id}/versions | A / Register audited model version metadata | ModelVersionCreate → ModelVersion | 201 | Trusted local manifest/checksum, no remote code upload |
| POST /admin/model-versions/{version_id}/activate | A / Promote validated version | None → ModelVersion | 200 | License, validation, smoke gate, ADR |
| GET /research/datasets | R/A / Approved dataset versions | None → DatasetList | 200 | No raw PII, no arbitrary file URI |
| POST /research/evaluations | R/A / Run baseline/ablation/evaluation job | EvalCreate → Job | 202 | Approved frozen dataset, protocol, strict, idem key |
| GET /research/evaluations/{run_id} | R/A / Run status and manifest | None → EvalRun | 200 | Research scope; no actual metric before result |
| GET /research/evaluations/{run_id}/metrics | R/A / Metric table including strata/CI | None → MetricList | 200 | Missing values null with reason; no synthetic performance |
| GET /research/evaluations/{run_id}/report | R/A / Download JSON/CSV result artifact | None → Binary | 200 | Authorized completed run; if absent 404 |

## 12.3. Ví dụ request/response và lifecycle
```
POST /api/v1/documents/{document_id}/jobs
Idempotency-Key: 6dcf4b1e-2c92-4f3b-9b6a-fd40391b3f7a
Content-Type: application/json
{"profile_id":"auto-v1","page_ids":[],"strict":false}
```
Empty page_ids means all current pages; otherwise unique existing page IDs ordered by document snapshot. Profile_id resolves active model versions; user cannot change checkpoint. Validate document has pages, no deletion, no active processing job for same document (or queue policy); snapshot input_hashes, page order, transform hints, versions; respond 202.
```
{"id":"00000000-0000-4000-8000-000000000003",
 "kind":"process","status":"QUEUED","progress":0,
 "document_id":"00000000-0000-4000-8000-000000000001",
 "warnings":[],"revision_id":null}
```
Poll GET /jobs/{id} if SSE unavailable; event payload and reconnect:
```
id: 42
event: stage_progress
data: {"job_id":"00000000-0000-4000-8000-000000000003",
       "page_index":0,"stage":"ST08","status":"RUNNING","progress":65}
```
SSE uses same-origin cookie, Last-Event-ID and bounded persisted events; if history expired return current snapshot and reset event; heartbeat 15s Proposed, fallback polling 2–5s, terminal stop. Progress calculated stage weights (validation 5, quality/geometry 10, enhancement/select 20, detection/layout 20, OCR 25, tables/fusion 15, commit 5), aggregate per page; no progress regression within attempt, partial terminal 100 means all pages attempted not all successful. Canceled job cannot create final revision; check state before commit. Retry POST /jobs/{id}/retry creates new id parent, subset failed pages, uses pinned versions unless explicit authorized profile new run; if partial base revision, copy completed pages into new candidate with provenance; corrections never overwritten.
```
PATCH /api/v1/documents/{id}/revision
If-Match: "sha256-of-current-ir"
{"base_revision_id":"00000000-0000-4000-8000-000000000004",
 "ops":[{"op":"replace_text","page_id":"p1",
          "element_id":"e1","text":"THÔNG BÁO"}]}
```
Allowed ops replace_text, set_kind, set_style, reorder, set_review, replace_table (full validated table grid), and set_bbox (when manual correction). No arbitrary JSON patch over owner, source/model provenance, raw text, schema version. Validate string length ≤20k per element, ops max 100, style whitelist, ID references, bbox/cell constraints; return new revision (id, revision_no, etag, ir_url). Error example:
```
{"type":"urn:digitization:error:revision-conflict",
 "title":"Revision đã thay đổi","status":412,
 "code":"REVISION_CONFLICT","detail":"Tải revision mới trước khi lưu.",
 "request_id":"req-demo","errors":[]}
```
Export POST takes immutable revision_id, format docx/pdf, mode editable/high_fidelity, pdf_kind searchable/image (null for docx), allow_partial, include_unreviewed; validate explicit confirmation if warnings. Queue export CPU, response Job, GET /exports/{id} or job output_ref, download route returns content stream or signed URL. Same Idempotency-Key+same body returns original response; body mismatch 409; key TTL 24h proposed, persistent enough for retry. Content-hash upload duplicates not automatic cross owner; may warn user duplicate within doc. Delete revokes URLs immediately or use short TTL plus check on download; avoid signed URL bypass after delete by proxy authorization for local.
## 12.4. Internal contracts and API design validation
JobSpec includes id, kind, document_id, source snapshots, model_refs, profile_sha, strict, requested_by, deadline, attempt; queue payload only job_id. Worker StageResult persisted before progress event; service boundary `ArtifactStore` and `ModelAdapter`. Frontend generated TS types from OpenAPI; errors typed, optional fields truly nullable; no free-form patch raw text. Backend service layer checks owner before storage, DB foreign key consistency. All requests validate before enqueue; unsupported media no source committed; use streaming multipart with count limit. Batch eval endpoint only dataset_version allowlisted, no arbitrary file URIs, no upload models through public API. OpenAPI spec and JSON schema in handoff are baseline implementation contract, not claim server running. CI: validate YAML, schema, generated client, contract tests against real FastAPI OpenAPI, breaking change diff requires ADR; same major URI /v1 additive optional fields; /v2 if incompatible. Client tolerant unknown warning codes, but reject unknown IR major. Timeout: HTTP metadata 10s, upload 60s depending size, no long HTTP inference. SSE disconnect doesn't cancel job. Backpressure 429 with Retry-After. Audit trace spans from HTTP→outbox→worker→revision/export, no user text in telemetry.

# CHƯƠNG 13. THIẾT KẾ THỰC NGHIỆM VÀ ĐÁNH GIÁ KHOA HỌC
## 13.1. Evaluation protocol: khóa trước khi chạy
Đơn vị mẫu khoa học là tài liệu nguồn (group), không phải biến thể ảnh độc lập; trang và dòng là các quan sát lồng nhau. Chốt manifest train/validation/test, annotation guideline, normalized text function, model/version/hash, seeds, profile, device, evaluation code commit và metric definitions trước test. Mục tiêu test thực 200 trang từ ít nhất 80 tài liệu, phân bổ nhóm học thuật/hành chính/biểu mẫu, ít nhất 2 thiết bị và đủ single/multi-column/table. Số lượng là dự kiến; nếu ít hơn, báo chính xác số mẫu và CI, không lấp bằng synthetic. Synthetic holdout dùng paired references để đo restoration; real holdout dùng OCR/layout/structure. Không loại trường hợp khó sau khi thấy kết quả; chỉ có exclusion criteria trước test (không thuộc scope/ảnh decode fail/không có quyền/GT không xác minh được), ghi số lượng và lý do. Trang unreadable nằm trong phạm vi vẫn báo failure và coverage. Failed page trong OCR e2e dùng prediction rỗng hoặc output phần còn có được, không drop khỏi denominator. Quy tắc này tránh tăng độ chính xác giả.
Phân ba protocol: P1 oracle crops (recognition intrinsic), P2 fixed matched detections (tách tác động photometric restoration), P3 full page e2e (actual product, gồm missed text, reading order và false positives). P1 dùng GT line polygon canonical; cùng ROI across variants; P2 dùng fixed detector proposals từ baseline canonical hoặc union frozen (định nghĩa trước); P3 chạy detector/layout trên từng candidate. Không so CER line oracle với CER full page như cùng metric. Với real images không có aligned clean ref, không tính PSNR/SSIM. Với SR, so aligned at declared native res và common res, không lấy ảnh tự resize như GT thật.
## 13.2. Baseline experiments
| Run | Enhancement | Recognition | Detection/layout/order | Câu hỏi |
| B0 | Raw canonical | VietOCR pretrained tương thích | fixed P1/P2, full P3 | Baseline gốc |
| B1 | Raw canonical | VietOCR custom checkpoint | giống B0 | Tác động fine-tuning |
| B2 | Traditional method best val (mỗi method thêm dòng) | VietOCR custom | giống B1 | So truyền thống |
| B3 | NAFNet pretrained cùng task/scale, nếu có | VietOCR custom | giống B1 | Hiệu quả pretrained; N/A nếu incompatible |
| B4 | NAFNet_M4 | VietOCR custom | giống B1 | Tác động model đã train |
| B5 | Adaptive Raw/OpenCV/M4 | VietOCR custom | giống B1 | Chọn phương pháp có điều kiện |
| B6 | Chosen policy | VietOCR custom | full layout/table/order/IR/DOCX | Tính năng end-to-end và fidelity |
Các run độc lập lưu output và manifest, cùng test pages/order/normalization/hardware. So sánh B0/B1 cùng checkpoint family và architecture nếu có; nếu không, ghi rõ confounding. B1/B2/B3/B4 cùng recognizer và detector configs, B5 policy đã tune val. B6 không coi CER cải thiện do layout là improvement intrinsic OCR; đo thêm order và structure. Đối chứng text-only xếp y,x và bỏ layout/table, cùng detected lines cho RQ05. Chạy từng phương pháp truyền thống raw/grayscale/global threshold/Otsu/adaptive threshold/HE/CLAHE/sharp/Gaussian/bilateral/morphology; chọn parameter grid trên val, freeze best per method; báo cả phương pháp tệ, không chỉ best. Để tránh combinatorial explosion, thử 1 phép riêng, sau đó top-2 kết hợp theo val. Dùng cùng color/geometry conventions và resize policy.
## 13.3. Ablation study và robustness
| Experiment ID | Change / control | Metric / kết luận cho phép |
| E01 | M4 vs raw, same crops and VietOCR; P1/P2/P3 | ΔCER/WER, paired PSNR/SSIM, dấu; tác động M4 |
| E02 | OpenCV từng phép vs raw/M4; policy fixed | CER per degradation, p95, ranking theo strata |
| E03 | pretrained vs custom VietOCR, same raw & M4 crop (factorial 2×2) | CER, WER, diacritic errors, interaction effect |
| E04 | raw vs M4 detection/layout on same page GT | line F1, mAP, missed chars, correlation PSNR-CER |
| E05 | always M4 vs always raw vs adaptive vs oracle selection (analysis only) | CER/latency, fallback rate, regret; oracle không deploy |
| E06 | remove layout, remove order, remove table topology, same recognition | order pairwise, e2e CER, GriTS, editability |
| E07 | full vs tiled, fp32 vs AMP, batch 1 vs bucketed | parity CER tolerance, p95, VRAM; same hardware |
| E08 | no post-process vs rule suggestions applied automatically (explicit eval) | CER, named entity/numeric errors, no human edits |
| E09 | base loss vs +edge/text mask vs +OCR-aware, seeds 3 nếu budget | val selection then frozen test confirm; CI per source |
Robustness strata: degradation type (clean/low light/noise/blur/shadow/perspective/mixed), severity mild/moderate/severe theo protocol, device category, font size bin, document type, layout 1/2 columns, table border/no-border/merged, page count and text density. Report n documents/n pages/n characters per stratum, không báo CI có vẻ chính xác trên nhóm rất nhỏ; group below n=10 documents exploratory. Có thể chọn balanced synthetic matrix để test stress: mỗi loại 3 severity, seed cố định, clean controls; không xem các biến thể của cùng page là mẫu độc lập. Test mixed degradations và domain shift thiết bị giữ riêng. Báo catastrophic failures: tỷ lệ trang CER>0,3, missing page, no output, false words. Review từng top-N worst cases trên val để cải tiến; test errors chỉ phân tích sau khóa, không tune trên test.
## 13.4. Chuẩn hóa chữ tiếng Việt và công thức OCR
Metric primary: normalize Unicode NFC [17]; giữ case, dấu tiếng Việt, dấu câu, số; chuẩn hóa CRLF/CR thành LF, map Unicode whitespace runs thành một ASCII space, trim đầu/cuối; không bỏ dấu câu, không lowercase, không sửa từ, không drop dấu. Loại ký tự BOM đầu chuỗi nếu do encoding; không tự loại zero-width nếu thuộc GT có ý nghĩa; ghi danh sách ngoại lệ trong versioned normalization. Đánh giá chính CER theo Unicode code points sau NFC, whitespace included. WER tách bằng whitespace; không gọi là segmentation từ ngôn ngữ học tiếng Việt. Với page GT, concatenate top-level elements theo GT order, table row-major cell anchor (blank giữ structure metric), lines separated by space; include header/footer/page number theo GT visible text, exclude figure decorative pixels không có transcription; text figure nếu GT labeled thì thuộc scope ghi rõ. No text GT (blank): CER denominator 0, report false positives and blank-page accuracy, count inserted chars in corpus numerator when corpus has nonempty GT. Prediction missing page = empty. Không reorder prediction theo GT để làm đẹp score P3.
CER = (S_c + D_c + I_c) / N_c; WER = (S_w + D_w + I_w) / N_w. S,D,I là số thay thế, xóa, chèn tối thiểu Levenshtein; N là độ dài GT. Micro CER = sum edit distances / sum GT chars; macro CER = mean CER trên nonempty pages/documents, report separately. CER có thể >1 khi chèn nhiều, 1−CER có thể âm; không clamp để công bố accuracy. Character recognition accuracy operational = 1−micro CER, mục tiêu >0,90; không phải % correct independent chars. Word recognition accuracy tương tự 1−WER. Exact match = count normalized strings exactly equal / count evaluated units; NED = edit distance / max(len(gt),len(pred),1), lower better; normalized similarity 1−NED. Báo raw OCR before postprocess và policy output, user-corrected metrics tách riêng.
```
import unicodedata, re

def norm(s):
    s = unicodedata.normalize('NFC', s)
    if s.startswith('\ufeff'): s = s[1:]
    return re.sub(r'\s+', ' ', s).strip()

def micro_cer(pairs):
    edits = total = 0
    for gt, pred in pairs:
        g, p = norm(gt), norm(pred or '')
        edits += levenshtein(list(g), list(p))
        total += len(g)
    return edits / total if total else None
```
Ví dụ minh họa không phải thực nghiệm: GT “má” (2 code points NFC), prediction “ma” → một substitution, CER 0,5. Không chuẩn hóa bỏ dấu. Dùng NFD riêng để đếm lỗi diacritic, align sequence và classify lỗi base vs mark; tổng count không thay CER chính. Report character confusion table, WER breakdown, exact match and coverage.
## 13.5. Metrics theo từng nhiệm vụ
| Nhóm | Metric / công thức | Protocol và mục tiêu Proposed |
| Enhancement | MSE = (1/N)Σ(x−x̂)²; PSNR = 10 log10(MAX²/MSE); SSIM [16] = ((2μxμy+C1)(2σxy+C2))/((μx²+μy²+C1)(σx²+σy²+C2)) | Paired aligned RGB [0,1], MAX=1, SSIM window/data_range pin; PSNR ∞ nếu MSE=0; report ΔPSNR/SSIM, không hard target tuyệt đối |
| Enhancement | MS-SSIM across scales; LPIPS = weighted distance between normalized deep features | Optional, same aligned resolution, backbone/version pin; không thay CER, LPIPS thấp tốt |
| Text preservation | ΔCER = CER(enh)−CER(raw); ΔWER; stroke/edge recall vs GT mask; hallucination cases | P1/P2/P3; aim ΔCER<0 on degraded subset, clean no substantial regression |
| Detection | IoU = |A∩B|/|A∪B|; P=TP/(TP+FP); R=TP/(TP+FN); F1=2PR/(P+R) | polygon IoU≥0,5, 1:1 confidence matching; F1≥0,85; report small lines |
| Layout | AP = area under PR curve (COCO interpolated); mAP50 = mean AP at IoU 0,5; mAP50:95 = mean over IoU 0,50:0,05:0,95 | class mapping fixed, COCO eval; mAP50≥0,80, mAP50:95 report |
| Reading order | Correct ordered pairs / comparable matched pairs; matched coverage = matched GT elements/GT elements | class/IoU 1:1 matching, exclude ambiguous annotated ties; order≥0,90 and coverage≥0,90; report missed/extra separately |
| OCR | CER, WER, exact match, NED | E2E primary CER<0,10, report all others; P1/P2 separate |
| Table detection | Table AP and IoU, cell F1 at IoU≥0,5 | Match GT tables, count missed, not only successful crops |
| Table structure | GriTS_topology/content/location (official scorer [14]); TEDS [17] = 1− tree edit distance/max node count for canonical HTML tree | Evaluate missed table as 0, extra count; GriTS_top≥0,80; HTML canonical spans and cells, version scorer |
| Reconstruction text | Text content fidelity = 1−CER of extracted native DOCX text vs GT canonical reading order | Exclude image-only glyphs; include tables once; ≥0,90 proposed, no clamp |
| Reconstruction layout | matched class bbox IoU average with unmatched GT=0; false positive count; visual SSIM on aligned render only | match source/output page mapping; report reflow count, mIoU≥0,70 proposed; no pixel perfect promise |
| Table/image fidelity | GriTS on exported DOCX OOXML topology; image preservation = matched retained GT figures / GT figures | crop check, image aspect ratio/visible region; GriTS≥0,80, image recall≥0,90 proposed |
| Editability | eligible GT elements that match native paragraph/table/image object / eligible GT elements; text content and table structure separately validated | native text runs (not OCR invisible overlay); native cells; editable≥0,90, no full page screenshot |
| Performance | p50/p95/mean elapsed per page, throughput pages/min, peak RAM/VRAM, failure rate | fixed device/version, warm/cold separately, queue wait separately; NFR02, NFR05 |
For editability, eligible element defined as in-scope text/heading/list/table/caption; figure is separately preservation metric and can be editable as image object. A table counted native only if OOXML has correct row/col/merge topology within tolerance; a paragraph counted if text is editable (not raster) and matched by content/location. Avoid artificially counting every run as element. Include incorrect native text in content fidelity; editability does not imply accurate text. Visual SSIM cannot apply if layout reflows without valid correspondence; report N/A and reason instead of force resize unrelated page. For TEDS use canonical tree with tags, spans, optional text; official evaluation implementation pin, no mixing variants.
## 13.6. Statistical analysis và nghiệm thu
Report arithmetic mean, median, SD across document-level metric, micro CER across total chars, p25/p75 and p95 errors; CI 95% cluster bootstrap 2.000–10.000 replicates by source_doc_id (sample docs with replacement, include all their pages/variants, recompute micro CER). Paired ΔCER for methods via same bootstrap index; Wilcoxon signed-rank on per-document CER differences if distribution/assumptions suitable, paired permutation/randomization test when appropriate; if many tests, Holm adjust exploratory pairwise p-values. Report effect size (absolute ΔCER percentage points, relative error reduction only if baseline CER>0), CI, p-value, not only statistical significance. Seeds and number of groups fixed, report missing/excluded. If comparison over devices or strata, same doc cluster. For latency use repeated warm runs after model load, 3–5 repeats per page selected subset; report median of repeats and distribution, separate cold start; GPU synchronize before/after timing. Do not bootstrap independent line crops ignoring source grouping.
Primary acceptance: point micro CER <0,10 on independent real test before human review; conservative research claim stronger only if upper 95% CI <0,10. Report coverage, per-stratum, worst-case failure. If point passes but CI crosses 0,10, describe uncertainty, not claim statistically established threshold. If test contains < target number groups, disclose sample limitation. Secondary gates Proposed: detector F1≥0,85, layout mAP50≥0,80, order≥0,90 with coverage≥0,90, GriTS_top≥0,80, editability≥0,90, image recall≥0,90, NFR02 and no high severity security defect. These must be confirmed on validation and pre-registered; no retuning after test. Stop when acceptance fails: isolate detection vs recognition vs enhancement errors, work on train/val, freeze new checkpoint and evaluate fresh independent holdout for claim.
## 13.7. Error taxonomy và reporting templates
| Code | Lỗi | Dấu hiệu | Hành động nghiên cứu |
| ER01 | Mất/sai dấu thanh hoặc dấu phụ | NFD alignment, confusion | Tăng sample dấu nhỏ, clean labels, text-preserving loss |
| ER02 | Nhầm ký tự/số/dấu câu | Edit ops | Hard mining train/val, vocab audit, không auto sửa số |
| ER03 | Missed/extra lines | Detection unmatched polygons | Detector recall threshold/annotation; count CER deletion/insertion |
| ER04 | Enhancement mất nét/tạo nét giả | Paired crop visual, CER worse | Guardrails, raw fallback, loss/identity sample |
| ER05 | Layout class/region sai | AP/class, orphan lines | Fine-tune domain, mapping, review |
| ER06 | Reading order/cột sai | Pairwise inversion | Band/gutter graph and caption constraints |
| ER07 | Table row/col/span/cell wrong | GriTS, slot invalid | Grid fallback/TATR, merged GT, manual review |
| ER08 | DOCX reflow/native fidelity fail | OOXML/preview diff | Section styles, font fallback, overflow diagnostics |
| ER09 | Runtime failure/latency/OOM | Stage log, device | Tiling/batch/CPU, queue budget |
| ER10 | GT sai/ambiguous | Annotator mismatch | Adjudicate per pre-defined policy; version bump and disclose |
Results table template (all unmeasured):
| Run | N docs/pages | Micro CER | WER | F1 / mAP50 | PSNR / SSIM | p95 sec/page | Status |
| B0 | TBD | TBD | TBD | TBD | N/A raw unless paired | TBD | Chưa thực nghiệm |
| B1 | TBD | TBD | TBD | TBD | N/A raw unless paired | TBD | Chưa thực nghiệm |
| B2 | TBD | TBD | TBD | TBD | TBD paired only | TBD | Chưa thực nghiệm |
| B3 | TBD | TBD | TBD | TBD | TBD paired only | TBD | Chưa xác minh phù hợp |
| B4 | TBD | TBD | TBD | TBD | TBD paired only | TBD | Chưa thực nghiệm |
| B5 | TBD | TBD | TBD | TBD | TBD paired only | TBD | Chưa thực nghiệm |
| B6 | TBD | TBD | TBD | TBD | TBD paired only | TBD | Chưa thực nghiệm |
Template ablation/robustness: columns run_id, stratum, n_docs/n_pages/n_chars, CER, WER, F1, order, GriTS, editability, latency, Δ vs baseline, CI low/high, notes. Charts to generate from results (not fill fake values): bar CER/WER by run with CI; line CER vs severity; paired ΔCER scatter by source; PSNR/SSIM vs ΔCER scatter paired only; latency/VRAM Pareto; training/validation loss and CER learning curves from actual logs; PR curve and per-class AP; confusion matrix for diacritics/layout; before-after panels exact crops with GT/raw/selected OCR and score; success and failure cases selected by predefined percentiles/worst cases. Plot script should read run JSON/CSV; missing values render N/A, never zeros. Save charts with run manifest, code commit and sample IDs. Case reports redact PII. No charts with invented performance.
## 13.8. Accuracy improvement roadmap
Priority P0: audit models/vocab, reproducible baseline, independent GT and leakage checks; highest value because no credible model improvement can be asserted without these. P1: error decomposition oracle vs detected crops, correct labels and detection recall, hard Vietnamese diacritics data; compare raw vs M4 and use safe fallback. P2: tune VietOCR on real line crops, domain balanced, confidence calibration and postprocessing with no silent rewrite; fine-tune M4 with aligned paired and OCR-aware constraints only if data supports. P3: fine-tune layout/table if needed, add reading order and native reconstruction; GPU optimization only after accuracy stable. P4: add dewarp and advanced fidelity if evidence; do not expand scope before core gates. Each iteration train/val only, track expected effect qualitative, effort, ablation, and actual metric. No target >90% promised until independent test.
# CHƯƠNG 14. KIỂM THỬ, BẢO MẬT, TRIỂN KHAI VÀ MLOPS
## 14.1. Software testing strategy
Testing pyramid: unit tests for geometry transforms, normalization, grid coverage, order graph, state machine, policy, object keys, auth rules; integration tests with real PostgreSQL/Redis/filesystem and model adapter stubs marked test-only; contract tests JSON Schema/OpenAPI; model smoke tests with trusted checkpoints; E2E Playwright capture/upload/processing/review/export; regression fixtures comparing OOXML text/table and benchmark metrics. Never substitute stub results for actual research inference. Tests use synthetic fixture (Vietnamese heading, two columns, merged table, figure, blank page), actual licensed samples for model tests. CI CPU unit/contract always, GPU job optional on self-hosted controlled runner; release requires actual model smoke. Tests use deterministic seeds and artifact hashes.
| Test ID | Loại | Kịch bản | Expected / acceptance | Trace |
| --- | --- | --- | --- | --- |
| TC-U01 | API + UI integration | Create/upload/reorder/list 3 licensed fixture pages | Correct page order, source hash, owner and status; no orphan on rejected input | FR02/03/05 |
| TC-S01 | Security/negative | Wrong magic, oversize, huge pixels, malformed PDF, path traversal | Reject 413/415/422; no DB or filesystem escape; sandbox timeout | FR03/NFR04 |
| TC-S02 | Authorization | Two owners, attempt direct IDs, stale session, CSRF | 404 cross owner; 401 expired; 403 CSRF; no leaked text or link | FR01/NFR06 |
| TC-S03 | Privacy | Delete doc during job and after export, expired retention | Tombstone, cancel, revoked download, purge job and blobs; backup policy documented | FR17/NFR07 |
| TC-G01 | Unit geometry | Known quad/H and rotations, synthetic polygons, resize/pad | Round-trip ≤1 px fixture; positive canonical bbox; inverse correct | FR05/08/10 |
| TC-J01 | API integration | POST job same idempotency key, different body, SSE disconnect | Same job on same body, 409 conflict; polling terminal correct | FR07/NFR05 |
| TC-J02 | Recovery | Kill worker after blob and before commit/ACK; redeliver; cancel | No duplicate revision/stage; orphan cleanup; terminal states durable | FR07/17/NFR05 |
| TC-AI01 | Scientific eval | Frozen real test, all B0–B6 as available; no user corrections | Micro CER <0.10 measured; report CI/strata/failures, no invented values | FR11/18/NFR01 |
| TC-AI02 | Model reproducibility | Load checkpoint strict, same inputs/config/seed, vocab mismatch | Load mismatch explicit failure; manifests and outputs recorded; tolerances documented | FR11/18/NFR11 |
| TC-AI03 | Quality/enhancement | Clean, low light, noise, blur, shadow; M4 OOM simulate | Clean skip, fallback recorded, finite candidate and original preserved; actual eval separate | FR06/08 |
| TC-AI04 | Detector/layout | Annotated lines/blocks with tiny accents, two columns, empty page | Report F1/AP, unmatched preserved; bounds and correct status | FR10/12 |
| TC-D01 | Dataset QA | Inject duplicate doc across split, invalid label/rights | Fail leakage/rights; test manifest hash unchanged; reason recorded | FR18/NFR11 |
| TC-IR01 | Contract/semantic | IR sample, invalid bbox, duplicate IDs/order, page mismatch | Valid example passes; invalid semantic fail; original raw preserved | FR12/14/NFR14 |
| TC-T01 | Table unit/integration | 2×3 spans, blank cells, conflicting spans, edit grid | Valid slot coverage, reject overlap/out-of-bound; correct anchor content | FR13/15 |
| TC-E01 | Concurrency | Two PATCH same revision, change Vietnamese sign, re-export | One succeeds, one 412; new revision; raw and prior artifact unchanged | FR15/NFR14 |
| TC-X01 | Export compatibility | Heading, paragraph, 2-column, native merged table, figure | Check document.xml w:p/w:tbl/gridSpan/vMerge; no full-page image; open Word/LO | FR13/16/NFR12 |
| TC-X02 | PDF conversion | PDF searchable and image; converter timeout | Searchable text extraction; image PDF explicit; DOCX preserved if fail | FR16/NFR12 |
| TC-UI01 | Playwright E2E | Upload→job→review/compare→edit→export; partial case | State synchronized, low confidence, errors, revision pin; no fake OCR in actual run | FR09/14/16 |
| TC-UI02 | UX/accessibility | Camera denied, mobile layout, keyboard zoom/reorder, contrast | File fallback, no stream leak, focus nav, AA contrast | FR04/NFR10 |
| TC-P01 | Performance | 30+ pages at ≤8 MP; fixed device warm/cold | GPU p95≤30s, CPU≤120s targets; report peak RAM/VRAM and wait | NFR02 |
| TC-P02 | Load/backpressure | 20 queued jobs, five concurrent metadata users, quotas | No memory explosion, 429/503, p95 metadata ≤500ms proposed | NFR03/NFR13 |
| TC-O01 | Ops restore | Backup DB+objects, restore staging including tombstones | RPO/RTO measured; no resurrected deleted doc; hash check | NFR09 |
| TC-C01 | Code quality/contract | CI lint/types, JSON Schema, OpenAPI, migrations, client diff | Tests pass, no schema drift; coverage core target; no secrets | NFR08 |

## 14.2. AI testing and regression gates
Dataset test: manifest schema, source group disjoint, no exact/near duplicates, label alignment, vocab coverage, license eligibility, no test leakage in training run. Model test: strict load, CPU/GPU smoke, shape/range/finite, deterministic outputs under declared seed, corrupted checkpoint handling, max crop, long lines, empty inputs, blank page, table/figure, OCR Vietnamese accents. Inference regression compare locked validation fixture baseline: allowed CER delta ≤0,005 absolute Proposed, layout AP drop ≤0,02, latency p95 increase ≤20% absent ADR. Evaluation test rerun with same config/hardware, tolerances for nondeterminism, save raw outputs; no guarantee bit-identical on GPU. Model promotion only after validation, license and integration gates; independent test run separate release report, test not used to tune. AI fail states surfaced in UI and metrics; warn fallback. If NAFNet degrades OCR on clean docs, adaptive bypass and test regression.
## 14.3. Security and privacy threat model
Assets: confidential original images, extracted text, user corrections, export files, credentials, model weights, dataset rights and experiment integrity. Trust boundaries browser→API, API→DB/storage/queue, worker→model files, export converter sandbox, research dataset import. Threats: malicious upload/decompression/PDF bomb, parser CVE, path traversal, SSRF via remote URLs, IDOR, session theft/CSRF, queue flooding, checkpoint pickle RCE, model/data poisoning, log leaks, external data transfer, deleted doc resurrection. Controls: allowlist PNG/JPEG/PDF scan, verify magic/MIME/decode, limit bytes and decoded pixels/pages, no remote URL fetch in MVP, stream to quarantine, AV if available and sandbox parsers; PDF renderer and LibreOffice with read-only input, temp workspace, no network, seccomp/container non-root, memory/CPU/time limit, macros disabled, no external links. Reject SVG/HTML/ZIP/DOCM uploads. Sanitize output filename, use opaque keys, no `../`, no symlink escapes. Validate OCR strings as data (not HTML, SQL, commands); escape UI, never execute formulas from OCR. Use SQLAlchemy parameterized queries and CSRF session control; no arbitrary file path/model import endpoint.
Owner isolation check every document/job/page/revision/artifact/export; return 404 for cross owner. Rate limits per user/IP (proposed 10 uploads/min, 2 active jobs/user, 20 queued system initially; tune), upload quota per owner and global disk watermark. HTTPS remote, secure cookies, passwords Argon2id, session rotation and expiry, CSRF and same-origin CORS; local mode bind localhost. Secrets via env/secret store, `.env.example` only placeholders; no real secrets/weights in logs or Git. Encrypt disks/backups where available, TLS network; no external AI calls by default. Audit metadata who/when/action, IDs not raw text; log retention 30 days proposed, restrict researcher access. User consent before any training reuse or external transfer; explicit deletion, tombstone/cleanup backups, document privacy notice. License review (VieBookRead research-only pending clarification) before public release and checkpoint redistribution. Threat register owner and severity, dependency scanning/SBOM, patch cadence. Stop deployment if high/critical vulnerability unmitigated. Separate research environment with authorized datasets and outbound download controls.
## 14.4. Deployment topology and environments
| Environment | Components / data | Gate |
| Local dev | Docker Compose web/api/db/redis/worker, local storage; fixture only; CPU profile | lint, unit, migrations, demo smoke |
| Research | Conda/venv or containers CPU/GPU, DVC dataset version, checkpoints, MLflow optional, no user uploads by default | license, reproducible config, val/test lock |
| Staging | Same image digests as release; TLS proxy; real model smoke with licensed samples | contract/E2E/security/load/backup restore |
| Production/local release | web/API, DB, Redis, worker CPU/GPU, isolated converter, storage backups; no default internet model calls | acceptance, privacy, SBOM, rollback; local bind or TLS |
Docker Compose profiles `cpu`, `gpu`, `research`; base web/api/postgres/redis/storage volume and export worker, choose one GPU worker or CPU worker. Pin image tags/digests after compatibility matrix. GPU host driver and NVIDIA Container Toolkit verified, check `torch.cuda.is_available`, actual Paddle CUDA compatibility; separate PyTorch/Paddle env if conflict, do not mount Docker socket. CPU fallback uses measured lower resolution profile and flags; do not promise equal speed. Model files read-only mount after manifest verification, no model download on processing request. Healthchecks and graceful shutdown; queue workers `acks_late`/requeue with durable stage keys, prefork/CUDA initialization per worker (avoid fork after CUDA init; solo worker process or spawn). `docker compose up` only after env/lock/G0; migrations one-shot service before readiness; reverse proxy `/api` and SPA, limit body, SSE buffering off. Config examples in package. Local disk check before ingest, backup DB pg_dump + referenced artifacts snapshot, verify restoration and deletion tombstones. Export converter separate low privilege; resource limits and timeout. CI: PR lint, pytest, schema validation, generated client diff, migration smoke, Playwright; main build SBOM and scan; staging deploy/manual approval; release immutable image/registry manifest; rollback app image and model active pointer without overwriting revisions, DB backwards compatible.
## 14.5. MLOps lifecycle và monitoring
Each run ID stores code_commit, dataset_version/hash, split_lock, config hash, parent model, seed, hardware, dependencies, metrics, logs, checkpoint SHA. MLflow local optional for experiment tracking, DVC or manifest-based storage; keep evaluation artifacts JSON/CSV and charts, no cloud upload by default. Model registry states staged/validated/active/retired, rollback previous known-good version for new jobs only; old jobs pinned to snapshot versions, no silently changing checkpoint. Versioned configs under Git with no absolute personal paths, dataset manifests and weights on private storage; resume training RNG/optimizer/scheduler and epoch. Track model card intended scope, limitations, training data license, val/test results and known failure cases. Inference monitor stage latency, failure codes, fallback rate, confidence distribution, blank/missed suspicion, human correction rate aggregated opt-in; confidence drift is signal not actual CER. If distribution shift sustained (e.g. 2× baseline fallback or correction rate for a sufficient sample), review authorized samples, do not retrain automatically. GT unavailable in production, periodic labeled evaluation with consent; compare no-content metrics. Alert local dashboards/logs for queue backlog, OOM, disk >80%, worker stale, converter failures. Document restore test, rotation, incident response: stop processing if leak, revoke access, isolate, inspect sanitized logs, follow applicable obligations; do not automatically expose docs to debug.
# CHƯƠNG 15. KẾ HOẠCH TRIỂN KHAI VÀ BÀN GIAO AI CODING AGENT
## 15.1. Roadmap, dependency và milestone gates
Dự kiến 12–16 tuần cho nhóm nhỏ 2–4 người nếu đã có checkpoint dùng được và quyền GPU; effort bên dưới là person-days ước tính, không phải lịch cam kết. Nếu chỉ một người hoặc GPU hạn chế, ưu tiên research slice + MVP-B, giảm high-fidelity advanced và model fine-tune bổ sung. Các giai đoạn có thể chồng nhau theo dependencies.
| Phase | Tuần dự kiến | Deliverable và gate |
| P0 audit | 1 | G0: manifest/checkpoint strict load, source rights, baseline fixture; block real model claims if missing |
| P1 data benchmark | 1–3 | G1: group split, independent test locked, GT protocol, baseline evaluator |
| P2 AI models | 2–5 | G2: adapters M4/VietOCR/detector/layout, validation comparison, optional tune |
| P3 pipeline | 3–6 | G3: CLI page→IR with provenance, raw fallback, multi-page partial |
| P4 IR/layout | 3–6 | G4: schema/semantic validators, order graph, table grid |
| P5 reconstruction | 5–7 | G5: native DOCX/table + PDF preview fixture, fidelity metrics |
| P6 backend | 4–8 | G6: API/DB/outbox/jobs/revisions/storage/auth integration |
| P7 frontend | 5–9 | G7: workspace using contract fixtures then real API, correction/conflict |
| P8 integration | 8–10 | G8: E2E upload→review→export, multi-page and failure cases |
| P9 experiments | 9–12 | G9: frozen validation configs, independent test, CI/ablation/analysis |
| P10 QA/deploy/report | 11–16 | G10: security/load/backup, release with known limits, report + handoff |
Critical path P0→P1→P2→P3/P4→P5→P8→P9→P10; backend skeleton and frontend mock can parallel after IR/API contract, but demo using fixtures must label “fixture”. Independent real test locked at G1 and not opened until G9. If G0 blocked, deliver mock contracts, data QA and no model claims; no replacing models without ADR. Weekly demo one vertical slice, risk review and updated actual effort.
## 15.2. Work Breakdown Structure (ước tính effort theo person-days)
| Task / epic | Priority | Dependencies | Deliverable | Acceptance | Effort | Implementation note |
| --- | --- | --- | --- | --- | --- | --- |
| T001 P0 Audit tài sản | P0 | None | Inventory hashes + audit report; strict load current checkpoint | G0, TC-AI02; no overwrite | 3–5 | Request source/config/weights and licenses |
| T002 P0 Environment compatibility | P0 | T001 | CPU/GPU dependency locks; smoke env | Import/load passes or blocker documented | 2–3 | Separate Paddle/PyTorch if needed |
| T003 P1 Dataset manifest/split | P0 | T001 | Versioned data manifest, group graph, duplicate report | TC-D01, no test group overlap | 4–6 | Rights and source audit |
| T004 P1 Independent GT & annotation | P0 | T003 | Protocol, real test lock, paired synth, adjudication | G1, counts and hash locked | 8–15 | Do not tune test |
| T005 P1 Metric runner | P0 | T003,T004 | CER/WER, F1/AP, order/table report, CI scripts | TC-AI01 fixture + failure counted | 4–6 | Normalize NFC, cluster bootstrap |
| T006 P2 NAFNet adapter | P0 | T001,T002 | M4 load, raw/traditional/tiled inference | TC-AI02/03, strict no fake | 3–5 | Determine M4 shape/scale |
| T007 P2 VietOCR adapter | P0 | T001,T002 | Checkpoint/vocab strict load, batch crops/score | TC-AI02, real smoke | 3–5 | No silent vocab migration |
| T008 P2 Detection adapter | P0 | T002,T003 | DB line polygons, crop and inverse transform | TC-G01/AI04 | 3–5 | Benchmark on val |
| T009 P2 Layout and table adapters | P1 | T002,T003 | PP-DocLayout + grid/TATR fallback | TC-T01, AP/GriTS val | 5–8 | License pin, class mapping |
| T010 P2 Fine-tune experiments | P1 | T004–T009 | Val baseline/ablation, model cards, no test tune | G2, reproducible runs | 5–12 | Only train based on error decomposition |
| T011 P3 Geometry/quality/policy | P0 | T006,T007,T008 | ST02–05 implementation and probe selection | TC-G01/AI03 | 4–6 | Calibrate on val |
| T012 P4 IR schema and semantic validation | P0 | T001 | Pydantic model + schema/validator, fixtures | TC-IR01/T01 | 3–5 | Contract first |
| T013 P4 Fusion/reading order | P0 | T008,T009,T012 | Assign line/regions, graph order, tables and warnings | TC-IR01, E06 | 4–7 | No dropped orphans |
| T014 P3 Orchestrator CLI | P0 | T006–T013 | Page→IR CLI, strict/fallback, provenance | G3, multi-page/partial | 4–6 | Run real checkpoint |
| T015 P5 DOCX renderer | P0 | T012,T013 | Native text/table/figure/sections | TC-X01 | 4–6 | No page screenshot |
| T016 P5 PDF/preview | P1 | T015 | Sandbox converter, searchable/image distinct | TC-X02 | 3–4 | Pin fonts and timeout |
| T017 P6 DB/storage/auth | P0 | T012 | Alembic schema, storage abstraction, session/owner checks | TC-S01/S02/C01 | 5–8 | Scope each resource |
| T018 P6 Upload/preparation API | P0 | T017,T011 | Create, upload, capture, order/corners/quality | TC-U01/G01 | 4–6 | Bounds + parser safety |
| T019 P6 Jobs/outbox/SSE | P0 | T014,T017 | Queue worker state/retry/cancel/events | TC-J01/J02 | 5–7 | Idempotent stages |
| T020 P6 Revision and export API | P0 | T015,T016,T017,T019 | Patch immutable revision, ETag, export jobs | TC-E01/X01/X02 | 4–6 | No overwrite corrections |
| T021 P7 Frontend upload/capture | P0 | T018,API contract | React routes, file/camera/prepare | TC-U01/UI02 | 4–6 | Fixture labels until API ready |
| T022 P7 Workspace/editor/table | P0 | T012,T020 | Canvas overlay, revision, low-confidence, table editor | TC-UI01/E01/T01 | 6–10 | IME, conflict recovery |
| T023 P7 History/export/research UI | P1 | T019,T020,T005 | History, preview, job progress, eval view | TC-UI01, no fake charts | 4–6 | Scoped research route |
| T024 P8 E2E integration | P0 | T014–T023 | Actual model demo upload→export, partial/retry | G8, Playwright real smoke | 4–6 | Separate CI fixtures from real run |
| T025 P9 Frozen independent eval | P0 | T004,T005,T010,T024 | B0–B6, E01–E09 applicable, report and CI | G9, actual CER and caveats | 5–9 | Do not retune test |
| T026 P10 Security/performance/ops | P0 | T024 | Threat tests, latency, quotas, backup restore | TC-S01–S03/P01/P02/O01 | 4–7 | Fix blockers prior release |
| T027 P10 Deployment/docs/release | P0 | T025,T026 | Compose CPU/GPU, pinned images, report and known limits | G10, all DoD, no claims without evidence | 3–5 | License gate before distribution |

## 15.3. Repository layout và workflow
```
repo/
  AGENTS.md  README.md  docs/  contracts/
  apps/web/src/{features,components,api,state}/
  apps/api/{routers,domain,services,db,schemas}/
  workers/{orchestrator,export_worker,ai_worker}/
  ai/{adapters,quality,geometry,detection,ocr,layout,table}/
  ai/{enhancement,registry,configs}/
  document/{ir,order,reconstruction,validation}/
  training/{nafnet,vietocr,detection,layout,table}/
  data_tools/{ingest,annotate,split,augment,validate}/
  evaluation/{metrics,runner,reports,fixtures}/
  tests/{unit,contract,integration,model,e2e,security}/
  infra/{compose,images,proxy,migrations}/
  scripts/  .github/workflows/  pyproject.toml
  model_store/  dataset_store/  artifacts/  # ignored
```
Monorepo for shared contracts and easy integration; actual checkpoint/data external or DVC private, `.gitignore` for `*.pth`, `*.pt`, `*.ckpt`, `.env`, user uploads, raw datasets/logs; Git LFS only if allowed and quota. Preserve original training notebooks and repo commit in `legacy/` read-only or external submodule/ref; don't move/delete before audit. Git branch task/FR-ID, pull requests small, Conventional Commits `feat(ocr): add strict checkpoint adapter`, `test(ir): reject invalid spans`; protected master/main based on repo existing, CI required, no force-push/reset unrelated history. ADR with problem/decision/evidence/alternatives. Python types, Pydantic validation, Ruff/format/mypy or pyright, TypeScript strict, ESLint, no hardcoded personal paths or hidden env fallback. Unit tests for algorithm, integration at boundaries, meaningful test names, comments explain why. Structured logs; no broad except swallowing errors. Config versioned, secret external, deterministic seeds, pin dependencies. API breaking changes explicit major. Document every command/reproduction, test result and known blocker.
## 15.4. AI Coding Agent handoff và Definition of Done
Agent must read AGENTS.md → PRD/SRS/SDD → contracts → AI_SPEC/DATASET/EXPERIMENT → TASKS → relevant code/tests. Begin audit: inventory files, configs, checkpoints, versions and logs; copy manifests/hashes, protect existing model, no changes before plan/diff. Run existing tests, report missing dependencies; never create invented results. Implement by smallest vertical slice: IR schema + metrics tests; adapter fixtures, strict real model load; CPU/GPU inference, detector; stage orchestrator; native export; API persistence; UI integration. Use explicit fixture labels, no fake endpoint success or hidden mocked output. Changes to core model, training data splits, CER normalization or test set require ADR and human review. Do not use test to optimize. Every task acceptance refers to test ID, artifact or reproducible command; no claim completed unless actually run. If blocked, state missing file/license/hardware, provide next action and maintain previous behavior.
DoD: code compiles/lints/types, unit/integration tests pass, OpenAPI/IR/SQL consistency checked, migration tested, logs/errors safe, user flow with real checkpoint passes where required, README command documented, no secrets/PII, license verified, model/data/config hash recorded, no fabricated metrics, reviewer verifies diff. For research tasks, frozen protocol and run artifacts required; for UI, loading/error/partial/keyboard states and no fake OCR; for export, OOXML native text/tables validated, preview warning. For AI adapter, strict checkpoint mapping and shape/range/coordinate round-trip; failed load blocks release. For release, primary OCR criterion evaluated on independent test and limitations explicit; if failed mark experimental. Agent should not invent framework/version availability: run compatibility smoke first, pin exact versions afterward.
## 15.5. Handoff file map
| File | Nội dung / cách sử dụng |
| AGENTS.md | Non-negotiables, audit gate, implementation order, DoD |
| README.md | Project overview, setup prerequisites, docs map, limitations |
| PRD.md / SRS.md / SDD.md | Vision/scope, detailed FR/NFR, UI/architecture diagrams |
| AI_SPEC.md / DATASET_SPEC.md | Existing model audit, adapter/training, data provenance/splits |
| EXPERIMENT_SPEC.md | Protocol, metrics, baselines, acceptance and empty results |
| API_SPEC.md / DATABASE_SPEC.md | Catalog, request/response, storage/DDL |
| IMPLEMENTATION_PLAN.md / TASKS.md | Phases, WBS, dependencies, estimated effort, risk |
| TEST_PLAN.md / DEPLOYMENT.md | Tests, threat controls, deployment, MLOps |
| contracts/ | JSON Schema/example, OpenAPI, SQL, model/job config samples, traceability CSV |
| diagrams/ | Mermaid or DOT source + PNG; reusable in repo/docs |
| configs/ | Proposed profiles and audit manifest template, not trained configs |
The handoff includes design-level contracts, not complete executable product. Implementation must validate SQL migration and API runtime with real dependencies, load checkpoint once supplied, and fill actual experiment results; no model/weights are embedded. Use the specification as initial source of truth, record change requests via ADR. Markdown versions allow agents to search by FR/ST/TC ID without parsing Word.
## 15.6. Risk Register
| ID / Rủi ro | Xác suất/ảnh hưởng | Phòng ngừa | Tín hiệu | Xử lý | Owner |
| --- | --- | --- | --- | --- | --- |
| RK01 OCR CER≥0,10 | Cao/Cao | Benchmark line vs e2e, train/val cleanup | Lỗi dấu/missed lines cao | Error decomposition, new val tune, fresh test | AI lead |
| RK02 Dataset thiếu đa dạng | Cao/Cao | Stratify source/device/font and paired real | Coverage matrix gaps | Collect licensed real + synth, narrow scope | Data lead |
| RK03 Data leakage / duplicate | Trung/Cao | Group split, pHash/text, lock test | Shared source hash | Invalidate contaminated run, re-split and rerun | Data lead |
| RK04 GPU/VRAM thiếu | Cao/Trung | Measure, tile, batch, local CPU profile | OOM or training slow | Reduced tiles/batch, lab GPU, defer training | ML engineer |
| RK05 Training unstable / bad checkpoint | Trung/Cao | Strict load, loss logs, seed, resume | NaN/validation plateau | Rollback original, LR tune val | ML engineer |
| RK06 Enhancement harms OCR | Cao/Cao | Raw candidate, OCR-aware guards, paired ablation | ΔCER positive, stroke loss | Bypass/fallback, fix loss/data | AI lead |
| RK07 VietOCR mất dấu/vocab mismatch | Cao/Cao | NFC and vocab hash, line crop margins | OOV/diacritic error | Correct config, retrain only if necessary | OCR lead |
| RK08 Layout/order sai | Trung/Cao | Domain annotation, graph constraints | Low AP/coverage/inversions | Text-only warning, review, fine-tune | AI lead |
| RK09 Table reconstruction invalid | Cao/Cao | Grid semantic checks, TATR fallback | Overlap or gap, low GriTS | Manual table edit, partial warning | Document lead |
| RK10 DOCX fidelity thấp | Cao/Trung | Native flow, font pin, preview and OOXML tests | Reflow/page mismatch | Editable fallback, scope disclosure | Document lead |
| RK11 Latency cao / backlog | Trung/Cao | GPU semaphore, profile, queue budget | p95 target fail, queue depth | Reduce optional stages, optimize after accuracy | Backend lead |
| RK12 Scope vượt nguồn lực | Cao/Cao | Milestone gates, vertical slice, MoSCoW | Phase slips, no real demo | Drop advanced fidelity/dewarp, prioritize core | PM |
| RK13 License / privacy | Cao/Cao | Rights manifest, local no cloud, security tests | VieBookRead terms unclear, unauthorized access | Block redistribution, replace restricted data only if legal, incident response | PM/security |
| RK14 Job duplicate / loss | Trung/Cao | Outbox, lease, idempotency, backup | Two revisions per job, stuck RUNNING | Retry recovery and cleanup, rollback deployment | Backend lead |
| RK15 Dependency conflict | Cao/Trung | G0 matrix, separate env, pinned locks | CUDA import fails | Process isolation / CPU fallback; no random upgrades | ML/DevOps |

## 15.7. Requirement Traceability Matrix
| Goal/RQ | Requirement | Module | Test | Metric/acceptance | Tasks |
| --- | --- | --- | --- | --- | --- |
| RQ01 | FR06,FR08,FR09 | ST02–05/M4 | TC-AI03/AI01 | E01 ΔCER/PSNR/SSIM | T006,T011,T025 |
| RQ02 | FR07,FR08 | Policy & orchestrator | TC-AI03/J02/P01 | E02/E05 CER, p95, regret | T011,T014,T025 |
| RQ03 | FR10,FR11 | Detector/VietOCR | TC-AI01/AI02/AI04 | E03 CER/WER, dấu | T007,T008,T010,T025 |
| RQ04 | FR08,FR10,FR12 | Enhancement/layout/detector | TC-AI04/AI03 | E04 F1,mAP,correlation | T006,T008,T009,T025 |
| RQ05 | FR12–FR16 | IR/order/table/export | TC-IR01/T01/X01/E01 | E06 order/GriTS/editability/CER | T012,T013,T015,T022 |
| RQ06 | FR07,FR08,FR11 | Worker/batch/cache | TC-P01/P02/J02 | E07 p95/VRAM/parity | T014,T019,T026 |
| Product capture | FR02–FR05 | Web, API, storage, geometry | TC-U01/G01/UI02/S01 | Successful ingest; no invalid artifacts | T017,T018,T021 |
| Product review | FR09,FR14,FR15 | Workspace/revisions | TC-UI01/E01/IR01 | User flow, immutable raw | T020,T022 |
| Export/history | FR16,FR17 | Export/storage/lifecycle | TC-X01/X02/S03 | Native fidelity, purge | T015,T016,T020,T023 |
| Security/NFR | FR01,FR17 | Auth, storage, retention | TC-S01/S02/S03/O01 | No high severity, RPO/RTO | T017,T026,T027 |
| Research reproducibility | FR18 | Registry/data/evaluation | TC-D01/AI02/C01 | Manifest lock, CI/metrics | T001,T003,T005,T025 |

## 15.8. Hội đồng phản biện kỹ thuật: kết luận tự rà soát
| Câu hỏi phản biện | Kết luận thiết kế / tồn tại | Gate |
| Có đóng góp khoa học hay chỉ tích hợp? | Hypotheses, paired baselines, ablation, adaptive policy; kết quả/novelty chưa chứng minh | G9 |
| Đã tận dụng hai model? | Bắt buộc NAFNet_M4 và VietOCR, strict audit; không dùng OCR cloud | G0/G2 |
| Dataset đủ? | Public + self data + independent real set proposed; số lượng/rights thực tế chưa biết | G1 |
| Có leakage? | Group/edition/pHash/text overlap, subset DocLayNet check, test lock | G1 |
| >90% rõ chưa? | Micro CER <0,10 e2e before correction, failure counted, NFC/CI | G9 |
| Bảo toàn dấu/nội dung? | Raw retained, OCR-aware constraints, guardrail and review; must validate | G2/G9 |
| Word editable? | Native text, table spans, image crops, no page screenshot; preview and OOXML tests | G5 |
| Kiến trúc quá phức tạp? | Modular backend + queue worker, local storage, optional MLOps, no K8s | G6/G10 |
| Hợp đồng nhất quán? | Canonical coordinates, IR validation, versioned API/DDL and traceability; runtime integration chưa thực thi | G3/G6 |
| AI agent đủ để bắt đầu? | WBS, DoD, contracts, audit manifest; blocked on checkpoint/source/log and exact environment | G0 |
Kết luận: thiết kế đủ để bắt đầu implementation và thực nghiệm có kiểm soát, không phải bằng chứng sản phẩm đã hoàn thành. Ưu tiên ngay: (1) audit model/assets/licenses; (2) lock test and benchmark; (3) vertical slice canonical→M4/raw→DB→VietOCR→IR→DOCX; (4) validate table/layout and adaptive policy; (5) UI and integration; (6) independent test/report. Chưa có kết quả model, code chạy, dữ liệu cục bộ hoặc GPU inventory nên các chỉ tiêu đều cần xác minh. Không nên dành phần lớn thời gian xây giao diện trước khi chứng minh accuracy, coordinate integrity và native export.

# PHỤ LỤC A. TÀI LIỆU THAM KHẢO VÀ NGUỒN XÁC MINH
[1] Chen, L., Chu, X., Zhang, X., Sun, J. (2022). Simple Baselines for Image Restoration. ECCV. https://arxiv.org/abs/2204.04676 ; mã và giấy phép MIT: https://github.com/megvii-research/NAFNet
[2] Zamir, S. W. và cộng sự (2022). Restormer: Efficient Transformer for High-Resolution Image Restoration. CVPR, 5728–5739. https://openaccess.thecvf.com/content/CVPR2022/html/Zamir_Restormer_Efficient_Transformer_for_High-Resolution_Image_Restoration_CVPR_2022_paper.html
[3] pbcquoc. VietOCR: Transformer OCR (repository; Apache-2.0). https://github.com/pbcquoc/vietocr
[4] Do, T., Tran, D. P., Vo, A., Kim, D. (2025). Reference-Based Post-OCR Processing with LLM for Precise Diacritic Text in Historical Document Recognition. AAAI, 39(27), 27951–27959; dataset card: https://huggingface.co/datasets/thaodd11/VieBookRead (điều khoản research-only cần xác nhận).
[5] Kristianto, Y. (2025). Hand-Picked Text-Focused DocLayNet Subset for Document Super-Resolution Tasks. Zenodo v1.0.0. DOI: 10.5281/zenodo.15717935. https://zenodo.org/records/15717935
[6] Pfitzmann, B., Auer, C., Dolfi, M., Nassar, A. S., Staar, P. (2022). DocLayNet: A Large Human-Annotated Dataset for Document-Layout Segmentation. ACM KDD, 3743–3751. DOI: 10.1145/3534678.3539043. https://github.com/DS4SD/DocLayNet ; https://huggingface.co/datasets/ds4sd/DocLayNet
[7] Zhong, X., Tang, J., Yepes, A. J. (2019). PubLayNet: Largest Dataset Ever for Document Layout Analysis. ICDAR, 1015–1022. DOI: 10.1109/ICDAR.2019.00166. https://github.com/ibm-aur-nlp/PubLayNet
[8] Feng, H., Wang, Y., Zhou, W., Deng, J., Li, H. (2021). DocTr: Document Image Transformer for Geometric Unwarping and Illumination Correction. ACM MM, 273–281. https://arxiv.org/abs/2110.12942 ; https://github.com/fh2019ustc/DocTr
[9] Liao, M., Wan, Z., Yao, C., Chen, K., Bai, X. (2020). Real-Time Scene Text Detection with Differentiable Binarization. AAAI. https://github.com/MhLiao/DB ; https://cdn.aaai.org/ojs/6812/6812-13-10041-1-10-20200524.pdf
[10] PaddlePaddle. PaddleOCR / PP-StructureV3 documentation (official repository and module interface, Apache-2.0 code). https://github.com/PaddlePaddle/PaddleOCR ; https://www.paddleocr.ai/latest/en/version3.x/pipeline_usage/PP-StructureV3.html
[11] OpenDataLab. DocLayout-YOLO: Enhancing Document Layout Analysis through Diverse Synthetic Data and Global-to-Local Adaptive Perception (repository, AGPL-3.0). https://github.com/opendatalab/DocLayout-YOLO
[12] Huang, Y., Lv, T., Cui, L., Lu, Y., Wei, F. (2022). LayoutLMv3: Pre-training for Document AI with Unified Text and Image Masking. ACM MM, 4083–4091. https://doi.org/10.1145/3503161.3548112
[13] Deep Search Team (2024). Docling Technical Report. https://arxiv.org/abs/2408.09869 ; https://github.com/docling-project/docling
[14] Smock, B., Pesala, R., Abraham, R. (2022). PubTables-1M: Towards Comprehensive Table Extraction from Unstructured Documents. CVPR, 4634–4642; Smock et al. (2023), GriTS: Grid Table Similarity Metric for Table Structure Recognition, ICDAR, 535–549. https://github.com/microsoft/table-transformer (repo archived 21/09/2026; code MIT).
[15] iAmHieu2012/vietnamese-ocr-dataset-aggregated. Hugging Face dataset card; 3.516 rows; MIT tag. https://huggingface.co/datasets/iAmHieu2012/vietnamese-ocr-dataset-aggregated
[16] Wang, Z., Bovik, A. C., Sheikh, H. R., Simoncelli, E. P. (2004). Image Quality Assessment: From Error Visibility to Structural Similarity. IEEE Transactions on Image Processing, 13(4), 600–612. DOI: 10.1109/TIP.2003.819861. https://pubmed.ncbi.nlm.nih.gov/15376593/
[17] Unicode Consortium. UAX #15 Unicode Normalization Forms. https://www.unicode.org/reports/tr15/ ; Zhong, X., ShafieiBavani, E., Yepes, A. J. (2020). Image-based table recognition: data, model, and evaluation (TEDS). ECCV. https://www.ecva.net/papers/eccv_2020/papers_ECCV/html/3802_ECCV_2020_paper.php
Nguồn công khai đã kiểm tra ngày 26/11/2026. Giấy phép mã, weights và dataset không thay thế quyền với nội dung gốc. Các quyết định và ngưỡng định lượng dự kiến trong đặc tả không phải kết quả từ các paper trên.
# PHỤ LỤC B. DANH MỤC THUẬT NGỮ VÀ TỪ VIẾT TẮT
| Thuật ngữ | Ý nghĩa trong dự án |
| PRD / SRS / SDD | Product Requirements / Software Requirements / Software Design Document |
| OCR / DB / DLA | Optical Character Recognition / Differentiable Binarization / Document Layout Analysis |
| NAFNet / VietOCR | Restoration network gốc và recognizer tiếng Việt; M4/custom checkpoint cần audit |
| IR / OOXML | Intermediate Representation / Office Open XML |
| CER / WER | Character / Word Error Rate; micro theo tổng edit distance và GT length |
| NFC / NFD | Unicode Normalization Form C / D; NFC chính, NFD phân tích dấu |
| IoU / F1 / mAP | Intersection over Union / harmonic mean precision-recall / mean average precision |
| PSNR / SSIM / LPIPS | Peak signal-to-noise ratio / structural similarity / learned perceptual metric |
| GriTS / TEDS | Grid Table Similarity / Tree Edit Distance-based Similarity |
| GT / E2E / OOM | Ground truth / end-to-end / out of memory |
| HR / LR / SR | High resolution / low resolution / super-resolution |
| API / REST / SSE | Application Programming Interface / RESTful protocol / Server-Sent Events |
| ADR / DoD / RTM | Architecture Decision Record / Definition of Done / Requirement Traceability Matrix |
| MLOps / DVC / CI/CD | Model lifecycle operations / Data Version Control / Continuous Integration and Delivery |
| RPO / RTO / PII | Recovery Point Objective / Recovery Time Objective / personally identifiable information |
| Verified | Đã kiểm tra nguồn/bằng chứng trong phạm vi ghi rõ |
| Implemented | Người dùng báo đã thực hiện; cần artifact nếu chưa xác minh |
| Proposed / Planned | Quyết định đề xuất / dự kiến, chưa phải triển khai |
| To Be Evaluated / Unknown | Cần thực nghiệm / chưa đủ thông tin |
# PHỤ LỤC C. CHECKLIST AUDIT VÀ BÀN GIAO
| Artifact cần cung cấp | Cách kiểm tra | Trạng thái hiện tại |
| Repo NAFNet_M4, VietOCR và commit | Inventory/read-only hash; không suy diễn M4 | Unknown |
| Checkpoint và training YAML/notebook/log | Strict load, input/output shapes, vocabulary, metric replay | Unknown |
| Dataset manifest, license, source IDs | Split leakage check; quyền nội dung/weights | Unknown |
| Máy CPU/GPU, OS/driver/CUDA | Smoke test and dependency lock | Unknown |
| Independent test GT và protocol | Adjudication, immutable manifest hash | Planned |
| Design contracts | JSON Schema + fixture, OpenAPI, SQL, configs, WBS, RTM | Proposed; IR schema/semantic fixture and API examples validated |
| Actual experiment / product integration | Real evaluation and runtime tests | Not evaluated |
