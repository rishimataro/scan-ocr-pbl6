"""N7: nhãn cấu trúc bảng (ground truth) cho 6 bảng của bộ dữ liệu, trong hệ tọa độ render (144 DPI, như pages/).

Cấu trúc (cột, hàng, ô gộp) khai báo tay trong TABLES sau khi xem ảnh render; nội dung ô lấy tự động từ lớp text PDF
(cùng cách lấy nhãn dòng của N2). Kết quả: work/n7_tables/gt.json (+ HTML để xem nhanh).

  .venv-ocr/Scripts/python.exe -X utf8 pbl6_pipeline/n7_table_gt.py
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from n2_build_data import SPLITS, clean_text, pdf_line_text  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

# bbox: khung bảng; cols: tọa độ x ranh giới giữa các cột; rows: "auto" (mỗi dòng chữ một hàng) hoặc ranh giới y
# (gồm cả mép trên/dưới); rowspan0: các nhóm hàng (chỉ số hàng) gộp ở cột 0; override: {(r, c): text}
TABLES = {
    4: {"bbox": [160, 305, 900, 1432], "cols": [230, 395], "rows": "auto"},
    5: {"bbox": [105, 305, 1060, 1300], "cols": [180, 335], "rows": "auto"},
    11: {"bbox": [109, 238, 1025, 1290], "cols": [310, 915],
         "rows": [238, 312, 410, 520, 650, 845, 1150, 1290], "rowspan0": [[1, 2, 3], [4, 5, 6]],
         "override": {(0, 2): "Khung thời gian (NH, TH)"}},
    12: {"bbox": [160, 238, 1075, 1380], "cols": [360, 975],
         "rows": [238, 312, 555, 668, 757, 910, 1070, 1380], "rowspan0": [[1, 2, 3, 4], [5, 6]],
         "override": {(0, 2): "Khung thời gian (NH, TH)"}},
    44: {"bbox": [168, 918, 1066, 1302], "cols": [480, 660], "rows": "auto"},
    45: {"bbox": [86, 201, 1019, 578], "cols": [190, 247, 463, 558, 617, 692, 742, 800, 857, 942],
         "rows": [201, 295, 578]},
}


def split_of(page):
    for s, pages in SPLITS.items():
        if page in pages:
            return s
    return "train"


def inside(b, box):
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    return box[0] <= cx <= box[2] and box[1] <= cy <= box[3]


def auto_rows(lines, box):
    """Gom dòng chữ thành hàng theo tâm y; ranh giới là trung điểm giữa hai hàng kề nhau."""
    ls = sorted(lines, key=lambda l: (l["bbox"][1] + l["bbox"][3]) / 2)
    hmed = float(np.median([l["bbox"][3] - l["bbox"][1] for l in ls]))
    groups = []
    for l in ls:
        yc = (l["bbox"][1] + l["bbox"][3]) / 2
        if groups and yc - groups[-1]["yc"] < 0.6 * hmed:
            groups[-1]["y1"] = max(groups[-1]["y1"], l["bbox"][3])
        else:
            groups.append({"yc": yc, "y0": l["bbox"][1], "y1": l["bbox"][3]})
    bounds = [box[1]] + [(a["y1"] + b["y0"]) / 2 for a, b in zip(groups, groups[1:])] + [box[3]]
    return [round(v, 1) for v in bounds]


def cell_text(lines):
    """Nối các dòng trong ô theo thứ tự đọc (trên→dưới, trái→phải trong cùng một dòng)."""
    if not lines:
        return ""
    hmed = float(np.median([l["bbox"][3] - l["bbox"][1] for l in lines]))
    ls = sorted(lines, key=lambda l: (l["bbox"][1] + l["bbox"][3]) / 2)
    rows, cur = [], [ls[0]]
    for l in ls[1:]:
        if (l["bbox"][1] + l["bbox"][3]) / 2 - (cur[-1]["bbox"][1] + cur[-1]["bbox"][3]) / 2 < 0.5 * hmed:
            cur.append(l)
        else:
            rows.append(cur); cur = [l]
    rows.append(cur)
    return " ".join(" ".join(l["text"] for l in sorted(r, key=lambda l: l["bbox"][0])) for r in rows).strip()


def to_html(cells, n_rows):
    out = ["<table>"]
    for r in range(n_rows):
        out.append("<tr>")
        for c in sorted((c for c in cells if c["r"] == r), key=lambda c: c["c"]):
            span = f' rowspan="{c["rowspan"]}"' if c["rowspan"] > 1 else ""
            out.append(f"<td{span}>{html.escape(c['text'])}</td>")
        out.append("</tr>")
    out.append("</table>")
    return "".join(out)


def build_table(page, spec, lines_json, textpage, page_h_pt):
    box = spec["bbox"]
    lines = []
    for l in lines_json:
        if not inside(l["bbox"], box):
            continue
        t = clean_text(pdf_line_text(textpage, page_h_pt, l["bbox"])) or clean_text(l.get("text", ""))
        if t:
            lines.append({"bbox": l["bbox"], "text": t})
    xs = [box[0]] + spec["cols"] + [box[2]]
    ys = auto_rows(lines, box) if spec["rows"] == "auto" else spec["rows"]
    n_rows, n_cols = len(ys) - 1, len(xs) - 1
    covered = {}
    for grp in spec.get("rowspan0", []):
        for r in grp[1:]:
            covered[(r, 0)] = grp[0]
    span_of = {grp[0]: len(grp) for grp in spec.get("rowspan0", [])}
    cells = []
    for r in range(n_rows):
        for c in range(n_cols):
            if (r, c) in covered:
                continue
            rs = span_of.get(r, 1) if c == 0 else 1
            cb = [xs[c], ys[r], xs[c + 1], ys[r + rs]]
            text = spec.get("override", {}).get((r, c)) or cell_text([l for l in lines if inside(l["bbox"], cb)])
            cells.append({"r": r, "c": c, "rowspan": rs, "colspan": 1, "bbox": [round(v, 1) for v in cb], "text": text})
    return {"page": page, "split": split_of(page), "bbox": box, "col_bounds": xs, "row_bounds": ys,
            "n_rows": n_rows, "n_cols": n_cols, "cells": cells, "html": to_html(cells, n_rows)}


def main():
    import pypdfium2 as pdfium
    ap = argparse.ArgumentParser()
    ap.add_argument("--n1", type=Path, default=ROOT / "work/n1_alignment")
    ap.add_argument("--pdf", type=Path, default=ROOT / "data" / "P17878411dab3c0b918424157e400ddf99c.pdf")
    ap.add_argument("--out", type=Path, default=ROOT / "work/n7_tables")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    doc = pdfium.PdfDocument(str(args.pdf))
    tables = []
    for page, spec in TABLES.items():
        lj = json.loads((args.n1 / "lines" / f"{page:06d}.json").read_text("utf-8"))
        pdf_page = doc[lj["pdf_page"] - 1]
        t = build_table(page, spec, lj["lines"], pdf_page.get_textpage(), pdf_page.get_size()[1])
        tables.append(t)
        print(f"trang {page} ({t['split']}): {t['n_rows']}x{t['n_cols']}, {len(t['cells'])} ô, "
              f"{sum(1 for c in t['cells'] if not c['text'])} ô trống")
    (args.out / "gt.json").write_text(json.dumps(tables, ensure_ascii=False, indent=1), encoding="utf-8")
    (args.out / "gt.html").write_text(
        "<meta charset='utf-8'><style>td{border:1px solid #999;padding:2px 4px;font:12px sans-serif;vertical-align:top}"
        "table{border-collapse:collapse;margin:12px 0}</style>"
        + "".join(f"<h3>Trang {t['page']} ({t['split']})</h3>{t['html']}" for t in tables), encoding="utf-8")


if __name__ == "__main__":
    main()
