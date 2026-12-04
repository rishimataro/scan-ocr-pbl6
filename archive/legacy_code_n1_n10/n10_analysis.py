"""N10: phân tích lỗi đầu-cuối trên kết quả demo N9 (ảnh ESP32 thô → DOCX), 10 trang test.

- CER theo loại vùng (đoạn văn, tiêu đề, chú thích hình, chú thích cuối trang, header/footer), theo nhãn layout nháp.
- Tách lỗi dấu / hoa-thường / còn lại; các cặp ký tự hay bị thay nhầm; dòng tệ nhất.
Ghép dòng tham chiếu ↔ dự đoán bằng nhóm liên thông như `n8_pipeline.evaluate_page` (CER theo vị trí).

  .venv-ocr/Scripts/python.exe -X utf8 pbl6_pipeline/n10_analysis.py --config 1a+1b
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
from rapidfuzz.distance import Levenshtein

sys.path.insert(0, str(Path(__file__).resolve().parent))
from n2_eval import normalize_tone, strip_accents  # noqa: E402
from n7_eval import valid_mask  # noqa: E402
from n8_pipeline import TEST, gt_page  # noqa: E402
from n9_demo import to_render  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CAT_VI = {"paragraph": "Đoạn văn", "title": "Tiêu đề", "caption": "Chú thích hình/bảng", "footnote": "Chú thích cuối trang",
          "header_footer": "Header/footer, số trang", "other": "Khác (ngoài vùng layout nháp)", "insert": "Chữ thừa (không có tham chiếu)"}


def components(gt_lines, hyp_lines):
    items = [("g", b, t) for b, t in gt_lines] + [("h", b, t) for b, t in hyp_lines]
    par = list(range(len(items)))

    def find(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    ng = len(gt_lines)
    for i in range(ng):
        gb = items[i][1]
        for j in range(ng, len(items)):
            hb = items[j][1]
            if (min(gb[3], hb[3]) - max(gb[1], hb[1]) > 0.5 * min(gb[3] - gb[1], hb[3] - hb[1])
                    and min(gb[2], hb[2]) - max(gb[0], hb[0]) > 0):
                par[find(i)] = find(j)
    comps = {}
    for i, it in enumerate(items):
        comps.setdefault(find(i), []).append(it)
    out = []
    key = lambda it: (round(it[1][1] / 10), it[1][0])  # noqa: E731
    for comp in comps.values():
        comp = sorted(comp, key=key)
        out.append({"g": [(b, t) for k, b, t in comp if k == "g"], "h": [(b, t) for k, b, t in comp if k == "h"]})
    return out


def category(box, regions):
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    best = None
    for r in regions:
        x0, y0, x1, y1 = r["bbox_render"]
        if x0 <= cx <= x1 and y0 <= cy <= y1 and r["class"] == "text":
            a = (x1 - x0) * (y1 - y0)
            if best is None or a < best[0]:
                best = (a, r["subtype"])
    return best[1] if best else "other"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="1a+1b")
    ap.add_argument("--out", type=Path, default=ROOT / "work/n10")
    args = ap.parse_args()
    import pypdfium2 as pdfium
    args.out.mkdir(parents=True, exist_ok=True)
    align = {int(Path(r["image"]).stem): r for r in json.loads((ROOT / "work/n1_alignment/alignment.json").read_text("utf-8"))}
    layout_draft = json.loads((ROOT / "work/n2_data/layout/layout_draft.json").read_text("utf-8"))["pages"]
    tables_gt = {}
    for g in json.loads((ROOT / "work/n7_tables/gt.json").read_text("utf-8")):
        tables_gt.setdefault(g["page"], []).append(g)
    pdf = pdfium.PdfDocument(str(ROOT / "data/P17878411dab3c0b918424157e400ddf99c.pdf"))
    norm = lambda s: normalize_tone(" ".join(s.split()))  # noqa: E731
    cat_err, cat_n = Counter(), Counter()
    tot = Counter()
    subs = Counter()
    ops = Counter()
    worst = []
    per_page = []
    for page in TEST:
        res = json.loads((ROOT / "work/n9" / args.config / f"{page:06d}" / "result.json").read_text("utf-8"))
        H = np.array(align[page]["H_esp_to_render"]) @ np.linalg.inv(np.array(res["M"]))
        blocks = to_render(res["blocks"], H)
        valid = valid_mask(cv2.imread(str(ROOT / "work/n2_data/pages/esp_raw" / f"{page:06d}.png")))
        gl, _ = gt_page(page, pdf, align, layout_draft, tables_gt, valid)
        tabs = [g["bbox"] for g in tables_gt.get(page, [])]

        def inside(b):
            cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
            if any(t[0] <= cx <= t[2] and t[1] <= cy <= t[3] for t in tabs):
                return False
            return valid[int(min(cy, valid.shape[0] - 1)), int(min(cx, valid.shape[1] - 1))] > 0
        hyp = [(b, t) for blk in blocks if blk["kind"] not in ("figure", "table") for b, t in blk["lines"] if inside(b)]
        regions = layout_draft.get(f"{page:06d}", [])
        pe = pn = 0
        for c in components(gl, hyp):
            ref = norm(" ".join(t for _, t in c["g"]))
            out = norm(" ".join(t for _, t in c["h"]))
            e = Levenshtein.distance(ref, out)
            cat = category(c["g"][0][0], regions) if c["g"] else "insert"
            cat_err[cat] += e
            cat_n[cat] += len(ref)
            pe += e
            pn += len(ref)
            tot["err"] += e
            tot["n"] += len(ref)
            tot["err_noacc"] += Levenshtein.distance(strip_accents(ref), strip_accents(out))
            tot["err_nocase_noacc"] += Levenshtein.distance(strip_accents(ref).lower(), strip_accents(out).lower())
            tot["err_nocase"] += Levenshtein.distance(ref.lower(), out.lower())
            for op, i, j in Levenshtein.editops(ref, out):
                ops[op] += 1
                if op == "replace":
                    subs[(ref[i], out[j])] += 1
            if ref and e:
                worst.append({"page": page, "cat": cat, "err": e, "cer": round(e / max(len(ref), 1), 3),
                              "ref": ref[:120], "hyp": out[:120]})
        per_page.append({"page": page, "cer": round(pe / max(pn, 1), 4), "chars": pn})
    n = tot["n"]
    report = {
        "config": args.config,
        "chars": n,
        "cer": round(tot["err"] / n, 4),
        "cer_no_accent": round(tot["err_noacc"] / n, 4),
        "cer_no_case": round(tot["err_nocase"] / n, 4),
        "cer_no_accent_no_case": round(tot["err_nocase_noacc"] / n, 4),
        "edit_ops": dict(ops),
        "by_category": {CAT_VI.get(k, k): {"chars": cat_n[k], "errors": cat_err[k],
                                           "cer": round(cat_err[k] / cat_n[k], 4) if cat_n[k] else None,
                                           "share_of_errors": round(cat_err[k] / max(tot["err"], 1), 3)}
                        for k in sorted(cat_err, key=lambda k: -cat_err[k])},
        "top_substitutions": [{"ref": a, "hyp": b, "count": c} for (a, b), c in subs.most_common(25)],
        "per_page": per_page,
        "worst": sorted(worst, key=lambda w: -w["err"])[:20],
    }
    (args.out / f"error_analysis_{args.config}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1),
                                                                encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("chars", "cer", "cer_no_accent", "cer_no_case", "cer_no_accent_no_case",
                                              "edit_ops", "by_category")}, ensure_ascii=False, indent=1))
    print("top subs:", ", ".join(f"{s['ref']}→{s['hyp']}×{s['count']}" for s in report["top_substitutions"][:20]))
    for w in report["worst"][:10]:
        print(w["page"], w["cat"], w["err"], "|", w["ref"][:80], "|", w["hyp"][:80])


if __name__ == "__main__":
    main()
