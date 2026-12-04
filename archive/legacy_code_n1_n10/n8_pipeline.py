"""N8: chạy đầu-cuối một trang đã nắn → DOCX + HTML, và đo trên trang test so với lớp text PDF.

Mỗi cấu hình chọn biến thể ảnh cho layout / detector dòng / cấu trúc bảng, còn OCR luôn đọc crop ảnh gốc
(VietOCR ft_mix tốt nhất trên ảnh gốc, N5); cấu hình `scan` đọc chính scan (cận trên).

Đầu vào tính sẵn trên Colab: layouts.json + tables_pred.json (n8_colab.py), det_PP-OCRv5_server_det.json (n7_paddle.py).

  .venv-ocr/Scripts/python.exe -X utf8 pbl6_pipeline/n8_pipeline.py --config 1b --pages 3 4 7 9 11 14 25 32 38 44
"""
from __future__ import annotations

import argparse
import html as htmlmod
import json
import re
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from n2_eval import normalize_tone  # noqa: E402
from n7_eval import choose_structure, parse_grid, slanet_html, slanet_table, valid_mask  # noqa: E402
from table_recog import crop_line, ocr_table  # noqa: E402
from teds import teds  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TEST = [3, 4, 7, 9, 11, 14, 25, 32, 38, 44]
# cấu hình: lay = biến thể cho layout + cấu trúc bảng, det = biến thể cho detector dòng, ocr = ảnh crop OCR, fig = ảnh cắt hình
CONFIGS = {
    "raw": dict(lay="esp_raw", det="esp_raw", ocr="esp_raw", fig="esp_raw"),
    "1a": dict(lay="esp_1a", det="esp_1a", ocr="esp_raw", fig="esp_1a"),
    "1b": dict(lay="esp_1b_v1", det="esp_1b_v1", ocr="esp_raw", fig="esp_1a"),
    "1a+1b": dict(lay="esp_1a", det="esp_1b_v1", ocr="esp_raw", fig="esp_1a"),
    "scan": dict(lay="scan", det="scan", ocr="scan", fig="scan"),
}
LOCAL_DIR = {"esp_1b_v1": "esp_1b_v1_cpu"}
# nhãn layout → loại vùng
KIND = {
    # PP-DocLayout_plus-L
    "doc_title": "title", "paragraph_title": "title", "figure_title": "caption", "chart_title": "caption",
    "table_title": "caption", "image": "figure", "chart": "figure", "header_image": "figure", "footer_image": "figure",
    "seal": "figure", "table": "table", "header": "furniture", "footer": "furniture", "number": "furniture",
    "aside_text": "furniture",
    # DocLayout-YOLO
    "title": "title", "plain text": "text", "abandon": "furniture", "figure": "figure", "figure_caption": "caption",
    "table_caption": "caption", "table_footnote": "text", "isolate_formula": "text", "formula_caption": "caption",
}


# ----------------------------------------------------------------------------- hình học

def area(b):
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def inter(a, b):
    return area([max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])])


def iou(a, b):
    i = inter(a, b)
    return i / max(area(a) + area(b) - i, 1e-6)


def xy_cut(boxes, idx=None, tol=2.0):
    """Thứ tự đọc bằng XY-cut đệ quy: ưu tiên cắt ngang (khe trống theo y), không được thì cắt dọc (khe theo x)."""
    idx = list(range(len(boxes))) if idx is None else idx
    if len(idx) <= 1:
        return idx
    for axis in (1, 0):
        lo, hi = axis, axis + 2
        order = sorted(idx, key=lambda i: boxes[i][lo])
        groups, cur, end = [], [order[0]], boxes[order[0]][hi]
        for i in order[1:]:
            if boxes[i][lo] > end - tol:
                groups.append(cur)
                cur = [i]
            else:
                cur.append(i)
            end = max(end, boxes[i][hi])
        groups.append(cur)
        if len(groups) > 1:
            return [j for g in groups for j in xy_cut(boxes, g, tol)]
    return sorted(idx, key=lambda i: (boxes[i][1], boxes[i][0]))


def line_rows(lines):
    """Xếp dòng trong một vùng: gom theo hàng (chồng dọc > 50%), mỗi hàng trái → phải."""
    rows = []
    for b in sorted(lines, key=lambda b: (b[1] + b[3]) / 2):
        if rows:
            r = rows[-1]
            ov = min(b[3], r["y1"]) - max(b[1], r["y0"])
            if ov > 0.5 * min(b[3] - b[1], r["y1"] - r["y0"]):
                r["items"].append(b)
                r["y0"], r["y1"] = min(r["y0"], b[1]), max(r["y1"], b[3])
                continue
        rows.append({"items": [b], "y0": b[1], "y1": b[3]})
    return [sorted(r["items"], key=lambda b: b[0]) for r in rows]


# ----------------------------------------------------------------------------- dựng trang

def build_regions(layout, threshold=0.3):
    regs = []
    for r in layout:
        if r["score"] < threshold:
            continue
        regs.append({"kind": KIND.get(r["label"], "text"), "label": r["label"], "box": [float(v) for v in r["box"]],
                     "score": r["score"]})
    # bỏ vùng chữ nằm gần trọn trong hình/bảng; bỏ hình trùng bảng (bảng thắng)
    big = [r for r in regs if r["kind"] in ("figure", "table")]
    out = []
    for r in regs:
        if r["kind"] not in ("figure", "table") and any(inter(r["box"], b["box"]) > 0.8 * area(r["box"]) for b in big):
            continue
        if r["kind"] == "figure" and any(b["kind"] == "table" and iou(r["box"], b["box"]) > 0.6 for b in big):
            continue
        # hình bao ≥ 2 hình con (biểu đồ ghép): giữ các hình con
        if r["kind"] == "figure" and sum(b is not r and b["kind"] == "figure" and inter(b["box"], r["box"]) > 0.8 * area(b["box"])
                                         for b in big) >= 2:
            continue
        out.append(r)
    return out


def assign_lines(regs, lines):
    """Mỗi dòng detector vào đúng một vùng: ưu tiên hình/bảng nếu nằm ≥ 50% trong đó, rồi vùng chữ phủ nhiều nhất.
    Dòng không thuộc vùng nào thành vùng chữ riêng (không để mất chữ khi layout sót)."""
    for r in regs:
        r["lines"] = []
    orphans = []
    for b in lines:
        a = max(area(b), 1e-6)
        fr = [(inter(b, r["box"]) / a, k) for k, r in enumerate(regs)]
        big = [(f, k) for f, k in fr if regs[k]["kind"] in ("figure", "table") and f >= 0.5]
        txt = [(f, k) for f, k in fr if regs[k]["kind"] not in ("figure", "table") and f >= 0.5]
        if big:
            regs[max(big)[1]]["lines"].append(b)
        elif txt:
            regs[max(txt)[1]]["lines"].append(b)
        else:
            orphans.append(b)
    for b in orphans:
        regs.append({"kind": "text", "label": "orphan", "box": list(b), "score": 0.0, "lines": [b]})
    return regs


def paragraphs(lines, texts):
    """Ghép dòng thành đoạn.
    - Hàng có nhiều mục cách xa nhau (mục lục, danh sách viết tắt) giữ thành một dòng riêng, các mục cách bằng tab.
    - Sang đoạn mới khi khe dọc > 0,8 chiều cao dòng, hoặc dòng trước kết thúc sớm (ngắn hơn 85% bề rộng vùng).
    - Nối từ bị ngắt bằng gạch nối."""
    rows = line_rows(lines)
    if not rows:
        return []
    left = min(b[0] for b in lines)
    right = max(b[2] for b in lines)
    paras, cur, prev = [], "", None
    for row in rows:
        h = float(np.median([b[3] - b[1] for b in row]))
        y0, y1 = min(b[1] for b in row), max(b[3] for b in row)
        tabular = len(row) >= 2 and max(row[k + 1][0] - row[k][2] for k in range(len(row) - 1)) > 2 * h
        if tabular:
            if cur:
                paras.append(cur)
            paras.append("	".join(texts[tuple(b)] for b in row if texts[tuple(b)]))
            cur, prev = "", (y0, y1, row[-1][2])
            continue
        t = " ".join(texts[tuple(b)] for b in row if texts[tuple(b)]).strip()
        if prev is not None and cur and (y0 - prev[1] > 0.8 * (prev[1] - prev[0])
                                         or prev[2] < right - 0.15 * (right - left)):
            paras.append(cur)
            cur = ""
        if cur.endswith("-") and t[:1].islower():
            cur = cur[:-1] + t
        else:
            cur = (cur + " " + t).strip()
        prev = (y0, y1, row[-1][2])
    if cur:
        paras.append(cur)
    return paras


def rebuild(out_dir):
    """Dựng lại DOCX/HTML từ pages.json (không OCR lại), dùng khi chỉ đổi cách ghép đoạn/xuất file."""
    pages = json.loads((out_dir / "pages.json").read_text("utf-8"))
    for pg in pages:
        for blk in pg["blocks"]:
            if blk["kind"] not in ("figure", "table") and blk.get("lines"):
                texts = {tuple(b): t for b, t in blk["lines"]}
                blk["paras"] = paragraphs([b for b, _ in blk["lines"]], texts)
    write_docx(pages, out_dir / "output.docx", out_dir / "figures")
    write_html(pages, out_dir / "output.html")
    (out_dir / "pages.json").write_text(json.dumps(pages, ensure_ascii=False), encoding="utf-8")


def ocr_lines(pred, img, boxes, bs=32):
    from PIL import Image
    out, jobs = {}, []
    for b in boxes:
        c = crop_line(img, b, False)
        if c.size and c.shape[0] >= 4 and c.shape[1] >= 4:
            jobs.append((tuple(b), c))
        else:
            out[tuple(b)] = ""
    for i in range(0, len(jobs), bs):
        part = jobs[i:i + bs]
        ims = [Image.fromarray(cv2.cvtColor(c, cv2.COLOR_BGR2RGB)) for _, c in part]
        for (k, _), t in zip(part, pred.predict_batch(ims)):
            out[k] = t
    return out


def table_key(tables, v, page, box):
    b = [int(round(c)) for c in box]
    return tables.get(f"{v}/{page:06d}/{b[0]}_{b[1]}_{b[2]}_{b[3]}")


def assemble(page, img_lay, img_ocr, img_fig, layout, lines, table_of, pred, fig_dir):
    """Dựng một trang: vùng layout + khung dòng + bảng → khối theo thứ tự đọc (text/title/caption/furniture/table/figure).
    table_of(box) trả về {SLANeXt_wireless, SLANet_plus, cells_det} của vùng bảng đó (hoặc None)."""
    key = f"{page:06d}" if isinstance(page, int) else str(page)
    regs = assign_lines(build_regions(layout), lines)
    order = xy_cut([r["box"] for r in regs])
    text_boxes = [b for r in regs if r["kind"] not in ("figure", "table") for b in r["lines"]]
    texts = ocr_lines(pred, img_ocr, text_boxes)
    blocks = []
    for k in order:
        r = regs[k]
        if r["kind"] == "figure":
            x0, y0, x1, y1 = [int(round(c)) for c in r["box"]]
            f = fig_dir / f"{key}_{len(blocks)}.png"
            cv2.imwrite(str(f), img_fig[max(y0, 0):y1, max(x0, 0):x1])
            blocks.append({"kind": "figure", "box": r["box"], "file": f.name})
        elif r["kind"] == "table":
            e = table_of(r["box"]) or {}
            entry, how = choose_structure(e.get("SLANeXt_wireless"), e.get("SLANet_plus"), e.get("cells_det", []),
                                          r["box"], r["lines"])
            if entry is None or not entry.get("cells"):
                # không có cấu trúc: đọc như vùng chữ
                for b in r["lines"]:
                    texts.update(ocr_lines(pred, img_ocr, [b]))
                blocks.append({"kind": "text", "label": "table_fallback", "box": r["box"],
                               "paras": paragraphs(r["lines"], texts), "lines": [(b, texts[tuple(b)]) for b in r["lines"]]})
                continue
            t = slanet_table(entry, img_lay, r["lines"], r["box"])
            ocr_table(t, img_ocr, pred)
            cell_texts = [c.get("text", "") for c in t.cells]
            blocks.append({"kind": "table", "box": r["box"], "how": how, "structure": entry["structure"],
                           "texts": cell_texts, "html": slanet_html(entry, [htmlmod.escape(x) for x in cell_texts]),
                           "lines": [b for c in t.cells for b in c["lines"]]})
        else:
            if not r["lines"]:
                continue
            blocks.append({"kind": r["kind"], "label": r["label"], "box": r["box"],
                           "paras": paragraphs(r["lines"], texts),
                           "lines": [(b, texts[tuple(b)]) for b in r["lines"]]})
    return blocks


def process_page(page, cfg, data, layouts, layout_model, det, tables, pred, fig_dir):
    t0 = time.time()
    key = f"{page:06d}"
    v = cfg["lay"]
    imgs = {name: cv2.imread(str(data / "pages" / LOCAL_DIR.get(name, name) / f"{key}.png"))
            for name in {cfg["lay"], cfg["ocr"], cfg["fig"]}}
    lines = [d["box"] for d in det[cfg["det"]].get(key, [])]
    blocks = assemble(page, imgs[cfg["lay"]], imgs[cfg["ocr"]], imgs[cfg["fig"]],
                      layouts[layout_model][v].get(key, []), lines,
                      lambda box: table_key(tables, v, page, box), pred, fig_dir)
    return {"page": page, "blocks": blocks, "sec": round(time.time() - t0, 2)}


# ----------------------------------------------------------------------------- xuất DOCX / HTML

def write_docx(pages, path, fig_dir, page_w=1180):
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    doc = Document()
    for p in pages:
        for b in p["blocks"]:
            if b["kind"] == "title":
                for t in b["paras"]:
                    doc.add_heading(t, level=2)
            elif b["kind"] in ("text", "caption", "furniture"):
                for t in b["paras"]:
                    par = doc.add_paragraph()
                    run = par.add_run(t)
                    if b["kind"] == "caption":
                        run.italic = True
                    if b["kind"] == "furniture":
                        run.font.size = Pt(8)
                        run.font.color.rgb = RGBColor(0x80, 0x80, 0x80)
            elif b["kind"] == "figure":
                w = (b["box"][2] - b["box"][0]) / page_w * 6.5
                doc.add_picture(str(fig_dir / b["file"]), width=Inches(max(1.0, min(w, 6.5))))
            elif b["kind"] == "table":
                grid = parse_grid(b["structure"])
                if not grid:
                    continue
                nr = max(r + rs for r, _, rs, _ in grid)
                nc = max(c + cs for _, c, _, cs in grid)
                tb = doc.add_table(rows=nr, cols=nc)
                tb.style = "Table Grid"
                for (r, c, rs, cs), txt in zip(grid, b["texts"]):
                    cell = tb.cell(r, c)
                    if rs > 1 or cs > 1:
                        cell = cell.merge(tb.cell(min(r + rs, nr) - 1, min(c + cs, nc) - 1))
                    cell.text = txt
                doc.add_paragraph()
        doc.add_page_break()
    doc.save(str(path))


def write_html(pages, path):
    out = ["<!doctype html><meta charset='utf-8'><style>body{font-family:sans-serif;max-width:820px;margin:auto}"
           "table{border-collapse:collapse}td{border:1px solid #999;padding:2px 6px;vertical-align:top}"
           ".furniture{color:#888;font-size:80%}.caption{font-style:italic}img{max-width:100%}</style>"]
    for p in pages:
        out.append(f"<hr><h6>Trang {p['page']}</h6>")
        for b in p["blocks"]:
            if b["kind"] == "title":
                out += [f"<h3>{htmlmod.escape(t)}</h3>" for t in b["paras"]]
            elif b["kind"] in ("text", "caption", "furniture"):
                out += [f"<p class='{b['kind']}'>{htmlmod.escape(t).replace(chr(9), ' &emsp; ')}</p>" for t in b["paras"]]
            elif b["kind"] == "figure":
                out.append(f"<img src='figures/{b['file']}'>")
            elif b["kind"] == "table":
                out.append(re.sub(r"</?(html|body)>", "", b["html"]))
    path.write_text("\n".join(out), encoding="utf-8")


# ----------------------------------------------------------------------------- đánh giá

def gt_page(page, pdf, align, layout_draft, tables_gt, valid):
    """Dòng chữ tham chiếu từ lớp text PDF: bỏ dòng ngoài khung ảnh ESP32, trong hình (layout nháp) và trong bảng (nhãn N7)."""
    from n2_build_data import clean_text, merge_segments, pdf_line_text
    rec = align[page]
    segs = json.loads((ROOT / "work/n1_alignment/lines" / f"{page:06d}.json").read_text("utf-8"))["lines"]
    pg = pdf[rec["pdf_page"] - 1]
    tp, ph = pg.get_textpage(), pg.get_size()[1]
    tabs = [t["bbox"] for t in tables_gt.get(page, [])]
    figs = [r["bbox_render"] for r in layout_draft.get(f"{page:06d}", []) if r["class"] == "figure"
            and not any(iou(r["bbox_render"], t) > 0.5 for t in tabs)]
    out = []
    for ln in merge_segments(segs):
        b = ln["bbox"]
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        if not valid[int(min(cy, valid.shape[0] - 1)), int(min(cx, valid.shape[1] - 1))]:
            continue
        if any(f[0] <= cx <= f[2] and f[1] <= cy <= f[3] for f in figs + tabs):
            continue
        t = clean_text(pdf_line_text(tp, ph, b)) or clean_text(ln["text_pdf"])
        if t:
            out.append((b, t))
    return out, figs


def cer(ref, hyp):
    from rapidfuzz.distance import Levenshtein
    return Levenshtein.distance(ref, hyp), len(ref)


def evaluate_page(res, gt_lines, gt_figs, gt_tables, valid):
    norm = lambda s: normalize_tone(" ".join(s.split()))  # noqa: E731
    tabs = [g["bbox"] for g in gt_tables]

    def inside(b):   # trong khung ảnh ESP32 và ngoài bảng nhãn (bảng chấm riêng bằng TEDS)
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        if any(t[0] <= cx <= t[2] and t[1] <= cy <= t[3] for t in tabs):
            return False
        return valid[int(min(cy, valid.shape[0] - 1)), int(min(cx, valid.shape[1] - 1))] > 0

    hyp_blocks = [[(b, t) for row in line_rows([b for b, _ in blk["lines"]]) for b in row
                   for bb, t in blk["lines"] if bb is b and inside(b)]
                  for blk in res["blocks"] if blk["kind"] not in ("figure", "table")]
    hyp_lines = [x for blk in hyp_blocks for x in blk]
    # 1) CER theo thứ tự đọc: văn bản xuất ra (đoạn) so với dòng PDF xếp bằng XY-cut
    gorder = xy_cut([b for b, _ in gt_lines])
    ref_doc = norm(" ".join(gt_lines[i][1] for i in gorder))
    hyp_doc = norm(" ".join(t for b, t in hyp_lines))
    e_doc, n_doc = cer(ref_doc, hyp_doc)
    # 2) CER theo vị trí (không phụ thuộc thứ tự): gom dòng tham chiếu và dòng dự đoán chồng nhau thành nhóm liên thông
    #    (một dòng detector có thể phủ nhiều đoạn PDF và ngược lại), so văn bản từng nhóm; nhóm chỉ có dự đoán = chèn,
    #    chỉ có tham chiếu = xóa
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
    e_loc = n_loc = 0
    for comp in comps.values():
        key = lambda it: (round(it[1][1] / 10), it[1][0])  # noqa: E731
        ref = norm(" ".join(t for k, _, t in sorted(comp, key=key) if k == "g"))
        hyp = norm(" ".join(t for k, _, t in sorted(comp, key=key) if k == "h"))
        e, n_ = cer(ref, hyp)
        e_loc += e
        n_loc += n_
    # 3) bảng: TEDS với bảng dự đoán chồng nhiều nhất (IoU ≥ 0,5), không có thì 0
    teds_s = []
    for g in gt_tables:
        cand = [blk for blk in res["blocks"] if blk["kind"] == "table" and iou(blk["box"], g["bbox"]) >= 0.5]
        if cand:
            blk = max(cand, key=lambda blk: iou(blk["box"], g["bbox"]))
            teds_s.append({"teds": round(teds(blk["html"], g["html"]), 4),
                           "teds_s": round(teds(blk["html"], g["html"], True), 4), "how": blk["how"]})
        else:
            teds_s.append({"teds": 0.0, "teds_s": 0.0, "how": "missed"})
    # 4) hình: khớp IoU ≥ 0,5
    pf = [blk["box"] for blk in res["blocks"] if blk["kind"] == "figure"]

    def union(bs):
        return [min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs)] if bs else [0, 0, 0, 0]
    # một hình nhãn có thể ứng với nhiều hình con dự đoán (biểu đồ ghép) và ngược lại
    tp = sum(iou(union([f for f in pf if inter(f, g) > 0.8 * area(f)]), g) >= 0.5 or any(iou(f, g) >= 0.5 for f in pf)
             for g in gt_figs)
    tpp = sum(any(iou(f, g) >= 0.5 or inter(f, g) > 0.8 * area(f) for g in gt_figs) for f in pf)
    return {"page": res["page"], "cer_doc": [e_doc, n_doc], "cer_loc": [e_loc, n_loc], "tables": teds_s,
            "fig": [tp, len(gt_figs), tpp, len(pf)], "sec": res["sec"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", nargs="+", default=["1b"], choices=list(CONFIGS))
    ap.add_argument("--pages", nargs="+", type=int, default=TEST)
    ap.add_argument("--data", type=Path, default=ROOT / "work/n2_data")
    ap.add_argument("--n8", type=Path, default=ROOT / "work/n8", help="layouts.json, tables_pred.json; nơi ghi kết quả")
    ap.add_argument("--layout-model", default="PP-DocLayout_plus-L")
    ap.add_argument("--det", type=Path, default=ROOT / "work/n7_tables/det_PP-OCRv5_server_det.json")
    ap.add_argument("--weights", type=Path, default=ROOT / "work/n5/ckpt/vietocr_ft_mix.pth")
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--tag", default="")
    ap.add_argument("--rebuild", action="store_true", help="chỉ dựng lại DOCX/HTML từ pages.json đã có")
    args = ap.parse_args()
    if args.rebuild:
        for name in args.config:
            rebuild(args.n8 / f"{name}{args.tag}")
        return
    import pypdfium2 as pdfium
    from n2_eval import load_model
    pred = load_model("vgg_transformer", args.device, args.weights)
    layouts = json.loads((args.n8 / "layouts.json").read_text("utf-8"))
    tables = json.loads((args.n8 / "tables_pred.json").read_text("utf-8"))
    det = json.loads(args.det.read_text("utf-8"))
    align = {int(Path(r["image"]).stem): r for r in json.loads((ROOT / "work/n1_alignment/alignment.json").read_text("utf-8"))}
    layout_draft = json.loads((ROOT / "work/n2_data/layout/layout_draft.json").read_text("utf-8"))["pages"]
    tables_gt = {}
    for g in json.loads((ROOT / "work/n7_tables/gt.json").read_text("utf-8")):
        tables_gt.setdefault(g["page"], []).append(g)
    pdf = pdfium.PdfDocument(str(ROOT / "data/P17878411dab3c0b918424157e400ddf99c.pdf"))
    report = {}
    for name in args.config:
        cfg = CONFIGS[name]
        out = args.n8 / f"{name}{args.tag}"
        fig_dir = out / "figures"
        fig_dir.mkdir(parents=True, exist_ok=True)
        pages, rows = [], []
        for page in args.pages:
            res = process_page(page, cfg, args.data, layouts, args.layout_model, det, tables, pred, fig_dir)
            valid = valid_mask(cv2.imread(str(args.data / "pages/esp_raw" / f"{page:06d}.png")))
            gl, gf = gt_page(page, pdf, align, layout_draft, tables_gt, valid)
            ev = evaluate_page(res, gl, gf, tables_gt.get(page, []), valid)
            pages.append(res)
            rows.append(ev)
            print(name, json.dumps({**ev, "cer_doc": round(ev["cer_doc"][0] / max(ev["cer_doc"][1], 1), 4),
                                    "cer_loc": round(ev["cer_loc"][0] / max(ev["cer_loc"][1], 1), 4)},
                                   ensure_ascii=False), flush=True)
        write_docx(pages, out / "output.docx", fig_dir)
        write_html(pages, out / "output.html")
        (out / "pages.json").write_text(json.dumps(pages, ensure_ascii=False), encoding="utf-8")
        tabs = [t for r in rows for t in r["tables"]]
        agg = {
            "pages": len(rows),
            "cer_doc": round(sum(r["cer_doc"][0] for r in rows) / sum(r["cer_doc"][1] for r in rows), 4),
            "cer_loc": round(sum(r["cer_loc"][0] for r in rows) / sum(r["cer_loc"][1] for r in rows), 4),
            "teds": round(float(np.mean([t["teds"] for t in tabs])), 4) if tabs else None,
            "teds_s": round(float(np.mean([t["teds_s"] for t in tabs])), 4) if tabs else None,
            "fig_recall": round(sum(r["fig"][0] for r in rows) / max(sum(r["fig"][1] for r in rows), 1), 3),
            "fig_precision": round(sum(r["fig"][2] for r in rows) / max(sum(r["fig"][3] for r in rows), 1), 3),
            "sec_per_page_local": round(float(np.mean([r["sec"] for r in rows])), 2),
        }
        report[name] = {"mean": agg, "pages": rows}
        print(name, "MEAN", json.dumps(agg), flush=True)
    (args.n8 / f"report{args.tag}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
