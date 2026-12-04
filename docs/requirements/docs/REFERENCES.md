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
