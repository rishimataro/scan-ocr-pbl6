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
