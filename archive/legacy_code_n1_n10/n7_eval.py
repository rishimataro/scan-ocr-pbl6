"""N7: đo module bảng trên 6 bảng có nhãn (work/n7_tables/gt.json).

  .venv-ocr/Scripts/python.exe -X utf8 pbl6_pipeline/n7_eval.py --struct esp_raw esp_1a scan \
      [--weights work/n5/ckpt/vietocr_ft_mix.pth] [--no-ocr]

Cấu trúc nhận dạng trên ảnh --struct; nội dung ô OCR từ crop ảnh --ocr-src (mặc định esp_raw cho ảnh ESP32,
scan cho scan). Khung bảng lấy theo nhãn (đo riêng khâu bảng, chưa gồm lỗi layout).
Chỉ số: TEDS-S (chỉ cấu trúc), TEDS (cấu trúc + nội dung), CER toàn bảng (nối ô theo hàng), số hàng/cột đúng.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from rapidfuzz.distance import Levenshtein

sys.path.insert(0, str(Path(__file__).resolve().parent))
from n2_eval import normalize_tone  # noqa: E402
from table_recog import Table, dark_mask, ocr_table, recognize_structure  # noqa: E402
from teds import teds  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def valid_mask(img):
    v = (img.max(2) > 0).astype(np.uint8)
    v = cv2.morphologyEx(v, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))
    return cv2.erode(v, np.ones((15, 15), np.uint8))


def table_text(cells):
    rows = {}
    for c in sorted(cells, key=lambda c: (c["r"], c["c"])):
        rows.setdefault(c["r"], []).append(c.get("text", ""))
    return normalize_tone(" ".join(" ".join(t for t in v if t) for _, v in sorted(rows.items())))


def merge_boxes(boxes):
    """Hợp khung dòng từ nhiều biến thể ảnh (cùng hệ tọa độ trang): hai khung cùng dòng (chồng dọc > 60%)
    và chồng ngang thì gộp thành khung bao."""
    out = []
    for b in sorted(boxes, key=lambda b: (b[1], b[0])):
        b = list(b)
        merged = True
        while merged:
            merged = False
            for o in out:
                oy = min(o[3], b[3]) - max(o[1], b[1])
                if oy > 0.6 * min(o[3] - o[1], b[3] - b[1]) and min(o[2], b[2]) > max(o[0], b[0]):
                    b = [min(o[0], b[0]), min(o[1], b[1]), max(o[2], b[2]), max(o[3], b[3])]
                    out.remove(o); merged = True
                    break
        out.append(b)
    return out


def td_rows(structure):
    """Chỉ số hàng của từng ô <td> theo thứ tự token."""
    rows, r = [], -1
    for tok in structure:
        if tok == "<tr>":
            r += 1
        elif "</td>" in tok:
            rows.append(max(r, 0))
    return rows


def assign_lines(cells, rows, line_boxes, gt_bbox):
    """Chia khung dòng của detector theo ô: mỗi hàng được phân vùng ngang tại trung điểm giữa hai ô kề nhau,
    dòng nào vắt qua nhiều ô (hay gặp ở bảng sọc) bị cắt thành từng đoạn theo ô."""
    x0, _, x1, _ = gt_bbox
    xmin, xmax = min(c[0] for c in cells), max(c[2] for c in cells)
    part = [None] * len(cells)
    by_row = {}
    for i, r in enumerate(rows):
        by_row.setdefault(r, []).append(i)
    for idx in by_row.values():
        idx = sorted(idx, key=lambda i: cells[i][0] + cells[i][2])
        for k, i in enumerate(idx):
            # ô đầu/cuối hàng chỉ mở rộng ra mép bảng khi nằm sát mép (hàng có ô gộp từ hàng trên thì không)
            left = (x0 if cells[i][0] - xmin < 20 else cells[i][0] - 5) if k == 0 else (cells[idx[k - 1]][2] + cells[i][0]) / 2
            right = ((x1 if xmax - cells[i][2] < 20 else cells[i][2] + 5) if k == len(idx) - 1
                     else (cells[i][2] + cells[idx[k + 1]][0]) / 2)
            if left > right:   # khung ô chồng lấn mạnh: dùng tâm ô
                left = (cells[idx[k - 1]][0] + cells[idx[k - 1]][2] + cells[i][0] + cells[i][2]) / 4 if k else x0
            part[i] = (left, right)
    out = [[] for _ in cells]
    for b in line_boxes or []:
        yc, h = (b[1] + b[3]) / 2, b[3] - b[1]
        cand = [i for i, c in enumerate(cells) if c[1] <= yc <= c[3]]
        if not cand:
            continue
        taken = []
        for i in sorted(cand, key=lambda i: abs((cells[i][1] + cells[i][3]) / 2 - yc)):
            lo, hi = max(b[0], part[i][0]), min(b[2], part[i][1])
            if hi - lo < 0.4 * h or any(lo < t1 and hi > t0 for t0, t1 in taken):
                continue
            taken.append((lo, hi))
            out[i].append([lo, b[1], hi, b[3]])
    return out


def slanet_table(entry, img, line_boxes, gt_bbox, rows=None):
    """Ô từ model cấu trúc (SLANet...) hoặc nhãn; dòng chữ từ detector được cắt theo ô rồi OCR."""
    x0, y0, x1, y1 = [int(round(v)) for v in gt_bbox]
    dark = dark_mask(cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY))
    rows = rows if rows is not None else td_rows(entry["structure"])
    per = assign_lines(entry["cells"], rows, line_boxes, gt_bbox)
    hs = [b[3] - b[1] for b in (line_boxes or []) if y0 <= (b[1] + b[3]) / 2 <= y1]
    lh = float(np.median(hs)) if hs else 20.0
    for cb, lines in zip(entry["cells"], per):
        if not lines and 6 < cb[3] - cb[1] <= 2.5 * lh and cb[2] - cb[0] > 8:   # detector bỏ sót (nền sọc tối): đọc cả ô như một dòng
            lines.append([cb[0] + 3, cb[1] + 2, cb[2] - 3, cb[3] - 2])
    t = Table([x0, x1], [y0, y1])
    for i, (cb, lines) in enumerate(zip(entry["cells"], per)):
        lines.sort(key=lambda b: (b[1], b[0]))
        dk = []
        for b in lines:
            a = dark[max(int(b[1]) - y0, 0):max(int(b[3]) - y0, 1), max(int(b[0]) - x0, 0):max(int(b[2]) - x0, 1)]
            dk.append(bool(a.size and a.mean() > 0.5))
        t.cells.append({"r": i, "c": 0, "rowspan": 1, "colspan": 1, "bbox": cb, "lines": lines, "dark": dk})
    return t


def nms_cells(dets, thr=0.3, iou=0.5):
    bs = sorted([d for d in dets if d["score"] >= thr], key=lambda d: -d["score"])
    keep = []
    for d in bs:
        b = d["box"]
        ok = True
        for k in keep:
            ix = max(0, min(b[2], k[2]) - max(b[0], k[0])); iy = max(0, min(b[3], k[3]) - max(b[1], k[1]))
            inter = ix * iy
            a1, a2 = (b[2] - b[0]) * (b[3] - b[1]), (k[2] - k[0]) * (k[3] - k[1])
            if inter > iou * min(a1, a2):
                ok = False; break
        if ok:
            keep.append(list(b))
    return keep


def cell_rows(boxes):
    """Gom ô phát hiện thành hàng theo mép trên (ô gộp dọc có mép trên trùng hàng đầu của nó), mỗi hàng xếp trái→phải."""
    if not boxes:
        return []
    hmed = float(np.median([b[3] - b[1] for b in boxes]))
    rows = []
    for b in sorted(boxes, key=lambda b: b[1]):
        if rows and b[1] - rows[-1][0][1] < 0.5 * min(hmed, b[3] - b[1], rows[-1][0][3] - rows[-1][0][1]):
            rows[-1].append(b)
        else:
            rows.append([b])
    return [sorted(r, key=lambda b: b[0]) for r in rows]


def parse_grid(structure):
    """(hàng, cột lưới, rowspan, colspan) của từng <td> theo thứ tự token; cột lưới tính theo ô đã bị gộp chiếm."""
    out, occ, r, c, pend = [], set(), -1, 0, None
    for tok in structure:
        if tok == "<tr>":
            r, c = r + 1, 0
        if tok in ("<td", "<td></td>"):
            pend = [1, 1]
        elif pend is not None and "rowspan" in tok:
            pend[0] = int(re.search(r"\d+", tok).group())
        elif pend is not None and "colspan" in tok:
            pend[1] = int(re.search(r"\d+", tok).group())
        if pend is not None and tok in ("<td></td>", "</td>"):
            r0 = max(r, 0)
            while (r0, c) in occ:
                c += 1
            for dr in range(pend[0]):
                for dc in range(pend[1]):
                    occ.add((r0 + dr, c + dc))
            out.append((r0, c, pend[0], pend[1]))
            c += pend[1]
            pend = None
    return out


def _col_bounds(rows_of_boxes, nc):
    """Ranh giới cột từ các hàng có đúng nc ô (trung vị mép trái/phải từng cột)."""
    full = [r for r in rows_of_boxes if len(r) == nc]
    if not full:
        return None
    L = [float(np.median([r[k][0] for r in full])) for k in range(nc)]
    R = [float(np.median([r[k][2] for r in full])) for k in range(nc)]
    return [L[0]] + [(R[k - 1] + L[k]) / 2 for k in range(1, nc)] + [R[-1]]


def _row_bounds(rows_of_boxes, nr):
    if len(rows_of_boxes) != nr:
        return None
    tops = [min(b[1] for b in r) for r in rows_of_boxes]
    # đáy hàng cuối: ô thấp nhất của hàng (ô gộp dọc có thể kéo dài)
    return tops + [max(b[3] for b in rows_of_boxes[-1])]


def _col_bounds_lines(line_boxes, gt_bbox, nc):
    """Ranh giới cột từ khung dòng chữ: nc-1 thung lũng sâu nhất của độ phủ theo trục x (cách nhau ≥ 5% bề rộng)."""
    x0, y0, x1, y1 = [int(round(v)) for v in gt_bbox]
    W = x1 - x0
    lines = [b for b in line_boxes or [] if y0 <= (b[1] + b[3]) / 2 <= y1]
    if nc < 2 or len(lines) < nc or W < 20:
        return None
    cov = np.zeros(W)
    for b in lines:
        cov[max(int(b[0]) - x0, 0):max(int(b[2]) - x0, 0)] += 1
    cov = np.convolve(cov, np.ones(9) / 9, mode="same")
    margin, sep = int(0.04 * W), int(0.05 * W)
    order = np.argsort(cov[margin:W - margin], kind="stable") + margin
    picks = []
    for i in order:
        if all(abs(i - p) >= sep for p in picks):
            # mở rộng thung lũng phẳng sang hai bên rồi lấy tâm
            lo, hi = i, i
            while lo > margin and cov[lo - 1] <= cov[i]:
                lo -= 1
            while hi < W - margin - 1 and cov[hi + 1] <= cov[i]:
                hi += 1
            c = (lo + hi) // 2
            if all(abs(c - p) >= sep for p in picks):
                picks.append(c)
        if len(picks) == nc - 1:
            break
    if len(picks) < nc - 1:
        return None
    return [float(x0)] + [float(x0 + p) for p in sorted(picks)] + [float(x1)]


def _rescale(vals, lo, hi, a, b):
    return [a + (v - lo) / max(hi - lo, 1e-6) * (b - a) for v in vals]


def fuse_slanext(entry, dets, gt_bbox, ref=None, line_boxes=None):
    """Cấu trúc SLANeXt (token + ô gộp) đặt lên lưới hình học: hàng/cột lấy từ ô detector RT-DETR khi số hàng/cột khớp,
    không khớp thì lấy từ khung ô SLANet_plus (ref), cuối cùng co giãn khung SLANeXt vào khung bảng."""
    grid = parse_grid(entry["structure"])
    if not grid:
        return entry, "empty"
    nr = max(r + rs for r, _, rs, _ in grid)
    nc = max(c + cs for _, c, _, cs in grid)
    x0, y0, x1, y1 = gt_bbox
    det_rows = cell_rows(nms_cells(dets))
    ref_rows = cell_rows([list(b) for b in ref["cells"]]) if ref else []
    how = []
    rb = _row_bounds(det_rows, nr)
    if rb:
        how.append("r:det")
    else:
        rb = _row_bounds(ref_rows, nr)
        if rb:
            how.append("r:ref")
        else:   # co giãn mép trên từng hàng của SLANeXt vào khung bảng
            tops = [min(entry["cells"][i][1] for i, g in enumerate(grid) if g[0] == r) if any(g[0] == r for g in grid) else None
                    for r in range(nr)]
            for r in range(nr):
                if tops[r] is None:
                    tops[r] = tops[r - 1]
            lo, hi = min(tops), max(c[3] for c in entry["cells"])
            rb = sorted(_rescale(tops, lo, hi, y0, y1)) + [y1]
            how.append("r:slx")
    cb = _col_bounds(det_rows, nc)
    if cb:
        how.append("c:det")
    else:
        cb = _col_bounds_lines(line_boxes, gt_bbox, nc)
        if cb:
            how.append("c:lines")
        elif (cb := _col_bounds(ref_rows, nc)):
            how.append("c:ref")
        else:
            lefts = [min(entry["cells"][i][0] for i, g in enumerate(grid) if g[1] == k) if any(g[1] == k for g in grid) else None
                     for k in range(nc)]
            for k in range(nc):
                if lefts[k] is None:
                    lefts[k] = lefts[k - 1]
            lo, hi = min(lefts), max(c[2] for c in entry["cells"])
            cb = sorted(_rescale(lefts, lo, hi, x0, x1)) + [x1]
            how.append("c:slx")
    rb[0], rb[-1] = min(rb[0], y0 + 8), max(rb[-1], y1 - 8)
    cb[0], cb[-1] = min(cb[0], x0 + 8), max(cb[-1], x1 - 8)
    cells = [[cb[c], rb[r], cb[c + cs], rb[r + rs]] for r, c, rs, cs in grid]
    return {**entry, "cells": cells}, " ".join(how)


def choose_structure(slx, slp, dets, gt_bbox, line_boxes=None):
    """Bỏ phiếu số hàng giữa 3 nguồn: dùng SLANeXt + ô detector, trừ khi detector ô và SLANet_plus cùng số hàng
    mà SLANeXt khác cả hai (SLANeXt hay "ảo giác" thêm hàng ở bảng nhiều cột chữ nhỏ) → dùng SLANet_plus."""
    n = lambda e: sum(1 for tok in e["structure"] if tok == "<tr>")  # noqa: E731
    if slx is None:
        return slp, "SLANet_plus"
    if slp is not None and len(cell_rows(nms_cells(dets))) == n(slp) != n(slx):
        return slp, "SLANet_plus (veto)"
    entry, how = fuse_slanext(slx, dets, gt_bbox, slp, line_boxes)
    return entry, "SLANeXt_cd " + how


def grid_from_cells(dets, gt_bbox):
    """Cấu trúc chỉ từ ô phát hiện: hàng theo mép trên; rowspan = số hàng mà ô phủ xuống."""
    boxes = nms_cells(dets)
    rows_det = cell_rows(boxes)
    tops = [min(b[1] for b in r) for r in rows_det]
    hmed = float(np.median([b[3] - b[1] for b in boxes])) if boxes else 0
    cells = []
    for r, row in enumerate(rows_det):
        for b in row:
            span = 1
            while r + span < len(tops) and tops[r + span] < b[3] - 0.4 * hmed:
                span += 1
            cells.append((b, r, span))
    return cells


def slanet_html(entry, texts=None):
    out, k = [], 0
    for tag in entry["structure"]:
        if "</td>" in tag:
            txt = (texts[k] if texts else "")
            out.append("<td>" + txt + "</td>" if tag == "<td></td>" else txt + tag)
            k += 1
        elif tag not in ("<html>", "</html>", "<body>", "</body>"):
            out.append(tag)
    return "".join(out)


def draw(img, t, gt):
    vis = img.copy()
    for x in gt["col_bounds"]:
        cv2.line(vis, (int(x), int(gt["bbox"][1])), (int(x), int(gt["bbox"][3])), (0, 200, 0), 1)
    for y in gt["row_bounds"]:
        cv2.line(vis, (int(gt["bbox"][0]), int(y)), (int(gt["bbox"][2]), int(y)), (0, 200, 0), 1)
    for c in t.cells:
        x0, y0, x1, y1 = map(int, c["bbox"])
        cv2.rectangle(vis, (x0 + 1, y0 + 1), (x1 - 1, y1 - 1), (0, 0, 255), 2)
        for b in c["lines"]:
            cv2.rectangle(vis, (int(b[0]), int(b[1])), (int(b[2]), int(b[3])), (255, 120, 0), 1)
    x0, y0, x1, y1 = map(int, gt["bbox"])
    return vis[max(y0 - 10, 0):y1 + 10, max(x0 - 10, 0):x1 + 10]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=ROOT / "work/n2_data")
    ap.add_argument("--gt", type=Path, default=ROOT / "work/n7_tables/gt.json")
    ap.add_argument("--out", type=Path, default=ROOT / "work/n7_tables")
    ap.add_argument("--struct", nargs="+", default=["esp_raw", "esp_1a", "scan"])
    ap.add_argument("--ocr-src", default="esp_raw", help="ảnh lấy crop OCR cho các biến thể ESP32")
    ap.add_argument("--weights", default=str(ROOT / "work/n5/ckpt/vietocr_ft_mix.pth"))
    ap.add_argument("--tag", default="rule")
    ap.add_argument("--pages", nargs="*", type=int)
    ap.add_argument("--no-ocr", action="store_true")
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--lines", type=Path, help="khung dòng từ detector (det_*.json của n7_paddle); bỏ trống → bản đồ mực")
    ap.add_argument("--method", default="rule", help="rule | tên model trong table_structs.json (SLANet_plus...)")
    ap.add_argument("--structs", type=Path, default=ROOT / "work/n7_tables/table_structs.json")
    ap.add_argument("--celldet", type=Path, default=ROOT / "work/n7_tables/cell_det.json")
    ap.add_argument("--celldet-model", default="RT-DETR-L_wireless_table_cell_det")
    ap.add_argument("--det-union", nargs="*", help="hợp khung dòng detector của các biến thể này (vd. esp_raw esp_1a esp_1b_v1)")
    args = ap.parse_args()
    gts = [t for t in json.loads(args.gt.read_text("utf-8")) if not args.pages or t["page"] in args.pages]
    pred = None
    if not args.no_ocr:
        from n2_eval import load_model
        pred = load_model("vgg_transformer", args.device, args.weights)
    (args.out / "overlays").mkdir(parents=True, exist_ok=True)
    det = json.loads(args.lines.read_text("utf-8")) if args.lines else None
    all_structs = json.loads(args.structs.read_text("utf-8")) if args.structs.exists() else {}
    structs = all_structs[args.method] if args.method in all_structs else None
    celldet = {}
    if args.method in ("SLANeXt_cd", "celldet_grid", "SLANeXt_vote"):
        celldet = json.loads(args.celldet.read_text("utf-8"))[args.celldet_model]
    report = {}
    for v in args.struct:
        rows = []
        for gt in gts:
            p = args.data / "pages" / v / f"{gt['page']:06d}.png"
            if not p.exists():
                continue
            img = cv2.imread(str(p))
            valid = None if v == "scan" else valid_mask(img)
            key = f"{gt['page']:06d}"
            lb = None
            if det is not None:
                dv = det.get(v) or det.get(v.replace("_cpu", ""))
                lb = [d["box"] for d in dv.get(key, [])] if dv else None
                if args.det_union and v != "scan":
                    lb = merge_boxes([d["box"] for u in args.det_union for d in det.get(u, {}).get(key, [])])
            t0 = time.time()
            if args.method == "gt":   # oracle: cấu trúc đúng, chỉ đo phần đọc nội dung (dòng detector + VietOCR)
                entry = {"cells": [c["bbox"] for c in gt["cells"]]}
                t = slanet_table(entry, img, lb, gt["bbox"], rows=[c["r"] for c in gt["cells"]])
                for c, g in zip(t.cells, gt["cells"]):
                    c.update(r=g["r"], c=g["c"], rowspan=g["rowspan"])
                t.row_bounds = gt["row_bounds"]
                html_of = lambda tt: tt.to_html()  # noqa: E731
                rec = {"page": gt["page"], "split": gt["split"], "rows": [gt["n_rows"]] * 2,
                       "cols": [gt["n_cols"]] * 2, "teds_s": 1.0}
            elif args.method in ("SLANeXt_cd", "celldet_grid", "SLANeXt_vote"):
                dets = celldet.get(f"{v.replace('_cpu', '')}/{key}", [])
                if args.method in ("SLANeXt_cd", "SLANeXt_vote"):
                    entry0 = all_structs["SLANeXt_wireless"].get(f"{v.replace('_cpu', '')}/{key}")
                    if entry0 is None:
                        continue
                    if args.method == "SLANeXt_vote":
                        entry, how = choose_structure(entry0, all_structs.get("SLANet_plus", {}).get(f"{v.replace('_cpu', '')}/{key}"),
                                                      dets, gt["bbox"], lb)
                    else:
                        entry, how = fuse_slanext(entry0, dets, gt["bbox"], all_structs.get("SLANet_plus", {}).get(f"{v.replace('_cpu', '')}/{key}"), lb)
                    t = slanet_table(entry, img, lb, gt["bbox"])
                    html_of = lambda tt, e=entry: slanet_html(e, [c.get("text", "") for c in tt.cells])  # noqa: E731
                    n_rows = sum(1 for tok in entry["structure"] if tok == "<tr>")
                    rec = {"page": gt["page"], "split": gt["split"], "rows": [n_rows, gt["n_rows"]], "cols": [None, gt["n_cols"]],
                           "teds_s": round(teds(slanet_html(entry), gt["html"], True), 4), "fuse": how}
                else:
                    gc = grid_from_cells(dets, gt["bbox"])
                    entry = {"cells": [b for b, _, _ in gc]}
                    t = slanet_table(entry, img, lb, gt["bbox"], rows=[r for _, r, _ in gc])
                    order = {}
                    for c, (b, r, span) in zip(t.cells, gc):
                        order[r] = order.get(r, -1) + 1
                        c.update(r=r, c=order[r], rowspan=span)
                    n_rows = len({r for _, r, _ in gc})
                    t.row_bounds = list(range(n_rows + 1))
                    html_of = lambda tt: tt.to_html()  # noqa: E731
                    rec = {"page": gt["page"], "split": gt["split"], "rows": [n_rows, gt["n_rows"]], "cols": [None, gt["n_cols"]],
                           "teds_s": round(teds(t.to_html(), gt["html"], True), 4)}
            elif structs is not None:
                entry = structs.get(f"{v.replace('_cpu', '')}/{key}")
                if entry is None:
                    continue
                t = slanet_table(entry, img, lb, gt["bbox"])
                html_of = lambda tt: slanet_html(entry, [c.get("text", "") for c in tt.cells])  # noqa: E731
                n_rows = sum(1 for tok in entry["structure"] if tok == "<tr>")
                rec = {"page": gt["page"], "split": gt["split"], "rows": [n_rows, gt["n_rows"]],
                       "cols": [None, gt["n_cols"]], "teds_s": round(teds(slanet_html(entry), gt["html"], True), 4)}
            else:
                t = recognize_structure(img, gt["bbox"], valid, lb)
                html_of = lambda tt: tt.to_html()  # noqa: E731
                rec = {"page": gt["page"], "split": gt["split"], "rows": [t.n_rows, gt["n_rows"]],
                       "cols": [len(t.col_bounds) - 1, gt["n_cols"]],
                       "teds_s": round(teds(t.to_html(), gt["html"], structure_only=True), 4)}
            if pred is not None:
                src = img if v == "scan" else cv2.imread(str(args.data / "pages" / args.ocr_src / f"{gt['page']:06d}.png"))
                ocr_table(t, src, pred)
                rec["teds"] = round(teds(html_of(t), gt["html"]), 4)
                ref, hyp = table_text(gt["cells"]), table_text(t.cells)
                rec["cer"] = round(Levenshtein.distance(ref, hyp) / max(len(ref), 1), 4)
                rec["chars"] = len(ref)
                rec["html"] = html_of(t)
            rec["sec"] = round(time.time() - t0, 2)
            rows.append(rec)
            cv2.imwrite(str(args.out / "overlays" / f"{gt['page']:06d}_{v}.jpg"), draw(img, t, gt),
                        [cv2.IMWRITE_JPEG_QUALITY, 85])
            print(v, {k: rec[k] for k in rec if k != "html"}, flush=True)
        agg = {}
        for name, sel in [("test", [r for r in rows if r["split"] == "test"]), ("all", rows)]:
            if not sel:
                continue
            a = {"tables": len(sel), "teds_s": round(float(np.mean([r["teds_s"] for r in sel])), 4),
                 "grid_exact": sum(r["rows"][0] == r["rows"][1] and r["cols"][0] == r["cols"][1] for r in sel)}
            if pred is not None:
                a["teds"] = round(float(np.mean([r["teds"] for r in sel])), 4)
                a["cer"] = round(sum(r["cer"] * r["chars"] for r in sel) / sum(r["chars"] for r in sel), 4)
            agg[name] = a
        report[v] = {"mean": agg, "tables": rows}
        print(v, "MEAN", json.dumps(agg), flush=True)
    (args.out / f"report_{args.tag}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
