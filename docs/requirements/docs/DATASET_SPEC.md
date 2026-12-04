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
