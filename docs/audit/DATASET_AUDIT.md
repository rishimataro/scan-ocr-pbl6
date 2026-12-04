# Kiểm toán dataset, ground truth và chống rò rỉ

Ngày kiểm tra: 26/11/2026. Phần dataset chỉ đọc metadata/manifests nhỏ, source notebook và output đã lưu; không duyệt/decode toàn bộ ảnh, không giải nén lại dataset, không upload/download dữ liệu, không thay nhãn/split. Hai tiny model smoke do root thực hiện dùng fixture tổng hợp riêng, không dùng ảnh dataset và không đánh giá accuracy. Thống kê được ghi rõ nguồn; **UNVERIFIED** khi không có manifest hoặc chưa có kiểm tra độc lập. Xem [AI_MODEL_AUDIT.md](AI_MODEL_AUDIT.md) cho checkpoint và giới hạn metric.

## 1. Inventory và mức độ thực có

| Nguồn/tập | Bằng chứng hiện có | Đơn vị, nhãn, split | Trạng thái |
| --- | --- | --- | --- |
| ESP32 N2 | `data/n2_ocr_lines/{summary.json,label_check.json,lines.jsonl,labels/}`; source N1/N2 | 45 trang,1.488 logical lines; 986/185/317 train/val/test; mỗi dòng có esp_raw,esp_1a,scan | Metadata và code xác minh; không quét toàn bộ ảnh |
| DocLayNet paired subset | `data/DocLayNet/{Train Set,Val Set,Test Set}/{HR,LR}`; notebook preflight; Drive metadata | 1.000/200/200 pairs theo preflight; paired LR→HR | Cây thư mục thực có; số từ preflight/manifest, chưa local full scan |
| VieBookRead prepared | Notebook01/02 có saved output; local run artifacts trong `dataset/trained_vietocr/` | 250 pages chọn từ123 books; 513/112 crops ban đầu; sau vocab filter463/108 | Có run evidence nhưng không có local full raw corpus provenance audit |
| V17 | Source notebook pin revision và validation pack downstream | Stage2 OCR crop dataset; downstream V17 validation631 images | Train count/raw provenance của run Stage2 chưa xác minh từ artifact local |
| Synthetic enhancement | `dataset/manifest.json`131.282 bytes | 1.260 records,60 nguồn,7 degradation types×3 levels | Đã tổng hợp từ manifest; không decode ảnh |
| RealDAE | `reports/results/retrain/meta/realdae_manifest.json` | 400train/50val/150test, cạnh dài1024 | Historical preprocessing metadata, raw external data không có ở default path |
| DocAligner/Jung/DocUNet | Saved eval JSON/SUMMARY và source evaluator | DocAligner130, Jung87, DocUNet130 | Historical evaluation; local `data/external` hiện không có |
| Layout/table | `data/layout`, `data/n7`, source `layout_doc.py`, `table_recog.py`, n7 GT scripts | Draft annotations/experimental outputs | Không suy ra production gold layout/order/cell-grid corpus |
| Vietnamese OCR Dataset Aggregated | Được nêu trong yêu cầu/spec | Provenance, version, split, training linkage chưa có bằng chứng đủ | **UNVERIFIED**; không đồng nhất mặc định với V17 hoặc VieBookRead |
| VN-Real-Doc-Test/VN-Synth-Doc theo spec | [DATASET_SPEC.md](../requirements/docs/DATASET_SPEC.md) mục7.1–7.5 | Proposed200 trang/≥80 tài liệu, GT text/layout/order/table | **PROPOSED**, không ghi nhận đã có chỉ vì tài liệu mô tả |

Trong workspace này `data/raw`, `data/interim`, `data/processed`, `data/external` không tồn tại tại thời điểm kiểm tra bằng path existence; `data/n2_ocr_lines` và DocLayNet có thực. [paths.py](../../src/paths.py) dòng12–18 vẫn trỏ mặc định vào các đường dẫn cũ. Không sửa/move để khớp trong audit. [data/README.md](../../data/README.md) nói dữ liệu lớn không đưa Git và có bản quyền riêng, nhưng không thay cho license ledger có version/hash.

Root coordinator đã đọc metadata Drive có giới hạn: `PBL6/NAFNet_M4_DocLayNet_Finetune/` có archive11 shards `part00–10`, mười shard94.371.840 bytes và shard cuối74.000.229 bytes, tổng1.017.718.629 bytes; `preflight.json` khai báo1.000/200/200 pairs; `model/nafnet_m4_best.pt`27.326.783 bytes. `vietocr_scan/datasets/` có `n2_ocr_lines.zip`152.306.715 bytes, `ocr_dataset.zip`7.706.859.350 bytes cùng trained/synthetic/snapshots. Đây là listing/metadata, **không remote content/hash verification**. Không suy ra nội dung `ocr_dataset.zip` chỉ từ tên.

## 2. ESP32 N2: label generation và tính độc lập

[summary.json](../../data/n2_ocr_lines/summary.json) ghi45 trang,4.991 candidate lines, giữ1.488; loại height1.484, short/narrow944, figure1.071, OOV4; patch train2.374/val381/test764. Logical line train986, val185, test317; chất lượng match train843good/133medium/10poor, val136/46/3, test269/48/0. Các số line đã qua bộ lọc; không phải coverage toàn bộ chữ trên45 trang.

[src/n2_build_data.py](../../src/n2_build_data.py) dòng33–46 khóa trang test `[3,4,7,9,11,14,25,32,38,44]`, val `[6,17,21,29,45]`, còn lại train. Cả variant/crop/patch của một page kế thừa cùng split. Mỗi logical line có ba crops tương quan, nên Stage3 train2.958/validation555/test951 không phải gấp ba independent samples. Test951 vẫn chỉ317 logical lines và10 source pages.

GT text được lấy từ text layer PDF gốc sau merge segments, normalize NFC, map punctuation, normalize spaces; line bbox từ PDF/render, template match local để căn ESP32, rồi crop có padding. Xem `n2_build_data.py` dòng100–107, 190–217, 234–252. Đây là **PDF-derived pseudo/automatic GT**, không double-annotated human transcription từ ảnh camera. `dx/dy/match_score/legibility` phản ánh alignment, không đảm bảo label đúng hoặc ảnh chứa đủ text. Hình hoặc text OOV bị loại, ảnh rất kém bị lọc; metric cần nêu chọn mẫu và coverage.

[label_check.json](../../data/n2_ocr_lines/label_check.json) có139 reviewed,117 matched,102 exact,102 character edits trên7.498chars, `label_cer_vs_reviewed=0.0136`;22 unmatched. Còn diff đáng kể (thiếu đoạn, abbreviation, số lặp, thứ tự dấu). Không gọi1,36% là lỗi nhãn cho toàn corpus hoặc mọi sample test; tập review nhỏ và chỉ matched subset. Một số reviewed string cũng có typo nên cần adjudication, không tự sửa tất cả auto theo reviewed.

**Leakage boundary:** N2 chia page, không document/source-PDF. Paths mặc định và label text cho thấy nhiều trang cùng PDF `P17878411dab3c0b918424157e400ddf99c.pdf`; vì vậy không chứng minh document-disjoint generalization. Headers/footers/template/topic từ cùng tài liệu có thể chung train/test. Chưa kiểm tra full near-duplicate graph, text fingerprints giữa N2/V17/VieBookRead/aggregated, ISBN/version hoặc pretraining overlap. Ghi rõ rủi ro, không bịa rằng đã phát hiện ảnh giống hệt ở hai split.

Stage3/4 training notebooks chỉ mở nhãn train/val và chỉ extract ảnh các split này; Stage4 source dòng133–230 kiểm tra expected count986/185, IDs/labels giữa variant và hash package. [README workflow](../../notebooks/vietocr_finetune_esp32_from_v17/README.md) lưu Stage3 giới hạn120chars dẫn đến notebook eval02 cũ loại10 test lines dài; notebook04 mới chấm đủ951, ghi số dòng dài. Không gộp hai giao thức hoặc báo kết quả filtered là full coverage.

## 3. DocLayNet paired subset: task đúng và provenance thiếu

Nguồn hiện dùng là subset ảnh LR/HR dành enhancement, không tự đồng nhất với bộ DocLayNet layout đầy đủ11 classes/COCO. Cây có `Train Set`, `Val Set`, `Test Set`, mỗi split HR và LR. [Notebook00](../../notebooks/nafnet_m4_doclaynet/00_Prepare_DocLayNet_for_Colab.ipynb) cell2 đặt1.000/200/200; cell9 kiểm tra pair filename, verify/decode và yêu cầu LR size bằng HR size; cell11 stage LR→inp,HR→gt. Không suy diễn LR chắc chắn nhỏ hơn HR hoặc model làm SR; contract source yêu cầu same shape. Audit chưa tự decode ảnh, nên resolution/channel thực tế toàn bộ tập là **UNVERIFIED** ngoài preflight được lưu.

[Notebook01](../../notebooks/nafnet_m4_doclaynet/01_Finetune_NAFNet_M4_DocLayNet.ipynb) dòng13 nói không dùng test chọn checkpoint, dòng73 stage split counts; trainer `--data` đọc train/val, không read test. [validation_selection.json](../../models/retrain/m4_doclaynet_selected/validation_selection.json) xác nhận val selection/test_split_usedfalse. Test data có thể đã được stage là file nhưng không đồng nghĩa được dùng train/tune; không gọi đó là leakage. Cần giữ distinction giữa access/preparation và use.

Thiếu local manifest theo original_doc_id/page_id/license_origin, linkage từ Hand-Picked subset đến bản DocLayNet upstream, giải thích cách sinh LR, channel/shape distributions và dedup cross split/upstream layout training. SHA archive/preflight giúp kiểm tra byte identity, không chứng minh document-disjoint split. **License/redistribution subset chưa xác minh**, không lấy license của DocLayNet upstream để tự cấp quyền toàn bộ file dẫn xuất. Cần truy được dataset card/download URL/version và điều khoản tại thời điểm snapshot.

## 4. VieBookRead: saved run, pseudo-GT và license conflict

[Notebook prepare](../../notebooks/vietocr_retrain_VieBookRead/01_VieBookRead_prepare_Colab.ipynb) có output thật:25.585 image/label pairs match, chọn250 pages từ123 books; chỉ nhận likely single-line corrected blocks qua image-analysis band filter. Tác giả cung cấp polygon + corrected text trong `final.zip`; đây vẫn là pseudo-GT, không fully human annotated line corpus. Source chủ động loại block nhiều dòng, không gán cả paragraph text cho line crop.

Saved split output cell16 ghi book-disjoint, train513/val112. [Notebook train](../../notebooks/vietocr_retrain_VieBookRead/02_VietOCR_train_Colab.ipynb) cell6 output loại54 OOV samples, còn463/108; vocab không được mở rộng và dấu Việt được giữ. Cần ghi exclusion rate, scripts ngoài vocabulary và đơn vị validation. Best local initial run epoch8 CER0,1796382 trên108 dòng, xem [metrics](../../dataset/trained_vietocr/viebookread_ft_from_vietocr_ft_raw_v1/best_validation_metrics.json). Đây không chứng minh cả VieBookRead dataset đã train, không cho phép tuyên bố90% trên tài liệu thực.

**CONFLICT giấy phép:** dataset card chính thức được đọc26/11/2026 có YAML `license: afl-3.0`, một đoạn metadata khác trong body `license: cc-by-nc-4.0`, đồng thời gate yêu cầu non-commercial use và body nhấn mạnh research/copyright sách. Không chọn riêng AFL để kết luận có quyền thương mại; cần làm rõ từ maintainer, giữ snapshot/crops/model artifacts riêng tư theo điều khoản đang áp dụng cho đến khi có căn cứ. Đây là ghi nhận mâu thuẫn nguồn, không phải tư vấn pháp lý hoặc xác nhận quyền. [Dataset card chính thức](https://huggingface.co/datasets/thaodd11/VieBookRead/blob/main/README.md?code=true), phần YAML/gate và nội dung license.

Prep notebook đã tải năm part page_input.7z ~4,74GiB×4+4,4GiB; MAX_PAGES250 không làm archive nhỏ. Disk/RAM/quota/approval dataset gated là điều kiện chạy Free, không thể đảm bảo chỉ vì notebook có cấu hình nhỏ. Không tái tải dataset trong audit.

## 5. V17 và nguồn Aggregated: không hợp nhất khi thiếu chứng cứ

[Notebook V17](../../notebooks/vietocr_retrain_vi-ocr-rec-v17-dataset/01_VietOCR_continue_V17_Colab.ipynb) dòng147–148 pin `hocnt84/vi-ocr-rec-v17-dataset` commit `fca3a0b7b401653328aad96fa7f414f1e3dbcd47`; source giữ train/validation tác giả, parse tab, reject empty/too-long/OOV/duplicate path, tạo snapshot/hash và validation pack. Validation dùng chọn checkpoint, không independent test. Downstream [longline metrics](../../models/ocr/esp32_stage4/results/longline_stage3_stage4_metrics.json) ghi631 V17 validation images; không đủ bằng chứng xác minh raw train count và leakage document-level chỉ từ số này.

V17 license được notebook ghi phải đọc terms và giữ riêng tư, nhưng audit chưa xác minh điều khoản dataset card chính thức cho revision đã dùng, upstream constituent datasets và quyền pretrained weights. Ghi **UNVERIFIED** thay vì gán license dựa tên. Tên Vietnamese OCR Dataset Aggregated trong yêu cầu không tự chứng minh trùng repository V17; cần source URL/revision/download manifest/size/hash/count và run lineage mới kết nối được. Tuyệt đối không gán hàng triệu sample công khai thành số samples đã huấn luyện khi không có log.

## 6. Synthetic, external benchmark và test reuse

`dataset/manifest.json` được đọc như JSON nhỏ:1.260 records/60 unique source names; shading/color/lowlight/blur/noise/jpeg/mix mỗi loại180. Manifest có name/type/level/config nhưng không đầy đủ version/license/hash/split/group của từng nguồn; không tự chứng minh không overlap train. [PBL6_Colab_Retrain](../../notebooks/PBL6_Colab_Retrain.ipynb) cell7 và Seeds cell7 dựng synthetic test từ scan10 ESP32 test pages cùng tối đa60 RealDAE test GT; các biến thể cùng clean source có tương quan, không bootstrap như1.260 nguồn độc lập. Không dùng test synthetic để train.

[realdae_manifest.json](../../reports/results/retrain/meta/realdae_manifest.json) ghi400train/50val/150test, long_side1024, seed0,0 resize input-to-GT; source prep tách val từ train. Đây là historical manifest, chưa revalidate binary/raw archive. [DocAligner summary](../../reports/results/docaligner/SUMMARY.md) ghi130 ảnh aligned từ DocUNet, [dewarp summary](../../reports/results/dewarp/SUMMARY.md) dùng DocUNet crop và cùng target scans; hai benchmark không độc lập về tài liệu nguồn. Jung87 ảnh là shadow benchmark. Không cộng các benchmark trùng nguồn thành tổng diversity hoặc gọi score Python MS-SSIM/DIS-LD tương đương metric MATLAB công bố.

**Adaptive reuse:** notebook Retrain/Seeds giải thích chọn cải tiến paper-color/edge/identity từ lỗi đã thấy trên DocAligner/ESP32 và chỉ ra20 ảnh test tệ nhất M4, ảnh26_1/26_2/8_2. Dù checkpoint vẫn chọn bằng val, tập test này đã được quan sát để thiết kế phương pháp. Phải ghi exploratory/previously opened và tạo holdout độc lập mới cho confirmatory claims; không gọi toàn bộ test chưa từng được nhìn thấy.

**Explicit test selection contamination nhánh Paddle:** configs `text-recognize/output/M1_clean_scratch/config.yml`, M2/M3 dòng103–105 dùng test_scan/test_esp làm Eval trong training. [ocr_pbl.ipynb](../../text-recognize/ocr_pbl.ipynb) dòng522/534,664, saved log838 cho biết chọn best_accuracy, rồi benchmark lại. Đây là test dùng chọn/đánh giá checkpoint; không khẳng định train gradients chứa test. [empirical benchmark](../../text-recognize/reports/empirical_benchmark_all_models.json) có155 scan/44ESP32, metric acc/1-NED/latency, không CER và không independent holdout. Không suy ra metric này chứng minh chất lượng core VietOCR.

## 7. Khoảng cách với dataset contract của sản phẩm

[DATASET_SPEC](../requirements/docs/DATASET_SPEC.md) đòi source_doc_id/group_id, license, raw/pixel/pHash, text fingerprints, connected-component grouping, versioned manifests, train/val/test và independent end-to-end gold. Hiện có nhiều phần tốt ở từng workflow: page split N2, book split VieBookRead, pinned revision V17, artifact SHA/hash, Stage3/4 không mở test khi train, grouped bootstrap cho scan trong [vietocr_scan_eval.py](../../src/vietocr_scan_eval.py) dòng234–247. Nhưng chưa có inventory thống nhất xuyên các nguồn.

Source scan workflow [vietocr_scan_data.py](../../src/vietocr_scan_data.py) dòng63–104 gom source groups trước split; evaluation review chọn val/test trước pseudo-label filtering và yêu cầu human review cho test trong `vietocr_scan_eval.py` dòng32–45,150–164. Đây là capability đã viết, không bằng chứng gold review đã hoàn tất hoặc scan run đã đạt mục tiêu. Root chỉ liệt kê Drive run folders scan, không đọc toàn corpus hoặc chạy model đó.

Các thiếu hụt cần ưu tiên:

1. Đăng ký source + revision + license/terms + artifact hash + owner cho từng dataset/checkpoint; giải quyết VieBookRead license conflict, provenance Aggregated và Hand-Picked subset.
2. Giữ nguyên data/checkpoint; lập mapping old default paths→actual local/Drive paths, không di chuyển tự động. Ghi file/source manifests nhỏ trong Git và dữ liệu lớn riêng tư.
3. Kiểm tra cross-source duplicate/doc groups ở job riêng được cho phép; hiện chưa có bằng chứng để tuyên bố không leakage xuyên toàn corpus. Không cần full scan trong bước audit này.
4. Tạo heldout thực document-disjoint có GT text/polygons/layout/order/table spans kiểm tra hai lượt; báo ignore/coverage và lỗi dấu/dòng dài; khóa trước tuning.
5. Tách báo cáo enhancement paired-image, recognition crop, detection, layout, table grid và E2E. Không dùng HR/LR DocLayNet thay transcript GT; không dùng VietOCR prediction làm gold để đánh giá chính VietOCR.
6. Tái lập eval theo checkpoint+config+preprocessing+normalization+split hashes; dùng bootstrap theo page/document/line group, không treat variant độc lập. Công bố test đã dùng chọn model hoặc phương pháp và giữ một confirmation holdout mới.

Không dataset nào bị thay đổi bởi báo cáo này; toàn bộ số chưa tự kiểm tra ảnh được giữ là metadata/saved-run evidence, không nâng thành xác minh toàn bộ corpus.
