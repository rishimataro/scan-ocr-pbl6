"""TEDS (Tree-Edit-Distance-based Similarity, Zhong et al. 2020) cho bảng HTML, rút gọn từ bản PubTabNet.

TEDS = 1 - TED(T_pred, T_gt) / max(|T_pred|, |T_gt|). Đổi nhãn nút <td> tốn 1 nếu khác rowspan/colspan,
ngược lại tốn khoảng cách Levenshtein chuẩn hóa giữa nội dung (structure_only=True bỏ qua nội dung → TEDS-S).
"""
from __future__ import annotations

import unicodedata

from apted import APTED, Config
from apted.helpers import Tree
from lxml import html as lhtml
from rapidfuzz.distance import Levenshtein


class TableTree(Tree):
    def __init__(self, tag, colspan=None, rowspan=None, content=None, *children):
        self.tag, self.colspan, self.rowspan, self.content = tag, colspan, rowspan, content
        self.children = list(children)

    def bracket(self):
        return "{%s%s}" % (self.tag, "".join(c.bracket() for c in self.children))


class CustomConfig(Config):
    def rename(self, a, b):
        if a.tag != b.tag or a.colspan != b.colspan or a.rowspan != b.rowspan:
            return 1.0
        if a.tag == "td" and (a.content or b.content):
            return Levenshtein.normalized_distance(a.content or "", b.content or "")
        return 0.0


def _tree(node, structure_only):
    if node.tag == "td":
        text = "" if structure_only else unicodedata.normalize("NFC", " ".join(node.text_content().split()))
        return TableTree("td", int(node.attrib.get("colspan", 1)), int(node.attrib.get("rowspan", 1)), text)
    t = TableTree(node.tag, None, None, None)
    if node.tag == "table":   # bỏ qua lớp bọc thead/tbody: chỉ so hàng và ô
        t.children = [_tree(tr, structure_only) for tr in node.iter("tr")]
    else:
        t.children = [_tree(td, structure_only) for td in node if td.tag == "td"]
    return t


def _table(h):
    root = lhtml.fromstring(h)
    return root if root.tag == "table" else next(root.iter("table"))


def _count(t):
    return 1 + sum(_count(c) for c in t.children)


def teds(pred_html: str, gt_html: str, structure_only=False) -> float:
    if not pred_html:
        return 0.0
    p, g = (_tree(_table(h), structure_only) for h in (pred_html, gt_html))
    n = max(_count(p), _count(g))
    return 1.0 - APTED(p, g, CustomConfig()).compute_edit_distance() / n
