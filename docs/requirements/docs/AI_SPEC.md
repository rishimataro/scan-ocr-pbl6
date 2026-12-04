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
![Adaptive Document Processing Pipeline](../diagrams/pipeline.png)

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
