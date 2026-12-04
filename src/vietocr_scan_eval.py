"""Blind line review and fixed-set evaluation for the standalone VietOCR Colab."""
from __future__ import annotations

import base64
import csv
import hashlib
import html
import io
import json
import os
import random
import re
import tempfile
import unicodedata
from collections import defaultdict
from pathlib import Path

import numpy as np


def _index(rows):
    indexed = {row["id"]: row for row in rows}
    if len(indexed) != len(rows):
        raise ValueError("ID dòng bị trùng trong cùng tập.")
    return indexed


def _digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False).encode("utf-8")).hexdigest()


def _sample(rows, n, seed, split):
    # val/test are sampled before looking at pseudo labels, including empty/rejected labels.
    pool = sorted(_index(rows))
    rng = random.Random(f"{seed}/{split}")
    if split == "train":
        return rng.sample(pool, min(n, len(pool)))
    groups = defaultdict(list)
    indexed = _index(rows)
    for row_id in pool:
        groups[indexed[row_id]["group"]].append(row_id)
    remaining = list(groups.values())
    rng.shuffle(remaining)
    for bucket in remaining:
        rng.shuffle(bucket)
    chosen = []
    while remaining and len(chosen) < n:
        chosen.extend(bucket.pop() for bucket in remaining[:n - len(chosen)])
        remaining = [bucket for bucket in remaining if bucket]
    return chosen


def _write(path, content, encoding="utf-8"):
    with tempfile.NamedTemporaryFile("w", encoding=encoding, newline="", dir=path.parent,
                                     delete=False) as file:
        tmp = Path(file.name)
        try:
            file.write(content)
            file.flush()
            os.fsync(file.fileno())
        except BaseException:
            file.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def _contact_sheet(rows):
    body = ["<!doctype html><html lang='vi'><meta charset='utf-8'><title>Duyệt dòng chữ</title>",
            "<style>body{max-width:1100px;margin:auto;font:16px system-ui}img{max-width:100%;}"
            "figure{margin:1em 0}</style><h1>Duyệt từng dòng chữ</h1>"
            "<p>Chép nguyên văn chữ, dấu và dấu câu vào CSV cùng tên theo ID. "
            "Dùng trạng thái <b>ok</b> cho dòng đã chép. Với crop không đọc được hoặc "
            "sai vùng, chọn <b>skip</b> và ghi lý do vào cột note.</p>"]
    for row in rows:
        path = Path(row["path"])
        mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                ".webp": "image/webp"}.get(path.suffix.lower())
        if mime is None:
            raise ValueError(f"Định dạng ảnh không được hỗ trợ: {path}")
        image = base64.b64encode(path.read_bytes()).decode("ascii")
        row_id = html.escape(str(row["id"]), quote=True)
        body.append(f"<figure><figcaption>{row_id}</figcaption>"
                    f"<img loading='lazy' alt='{row_id}' src='data:{mime};base64,{image}'></figure>")
    return "\n".join(body) + "</html>"


def _prepare_sheet(rows, folder, split, n, seed):
    ids = _sample(rows, n, seed, split)
    indexed = _index(rows)
    population = sorted((r["id"], r["group"], r["text"]) for r in rows)
    receipt = {"ids": ids, "seed": seed, "size": n, "population": _digest(population)}
    receipt_path = folder / f"{split}.sample.json"
    csv_path, html_path = folder / f"{split}.csv", folder / f"{split}.html"
    if receipt_path.exists():
        if json.loads(receipt_path.read_text("utf-8")) != receipt:
            raise ValueError(f"Mẫu {split} đã thay đổi. Chọn thư mục review mới để giữ bản đã duyệt.")
    elif csv_path.exists() or html_path.exists():
        raise ValueError(f"Thiếu danh sách ID gốc cho {csv_path}. Chọn thư mục review mới.")
    else:
        _write(receipt_path, json.dumps(receipt, ensure_ascii=False))
    if not csv_path.exists():
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer)
        writer.writerow(["id", "status", "transcription", "note"])
        writer.writerows((item, "", "", "") for item in ids)
        _write(csv_path, buffer.getvalue(), "utf-8-sig")
    if not html_path.exists():
        _write(html_path, _contact_sheet([indexed[i] for i in ids]))


def prepare_reviews(splits, review_dir, seed=42, train_n=200, gold_n=300):
    """Create reusable, blind image sheets and empty transcription CSVs; preserve edits."""
    folder = Path(review_dir)
    folder.mkdir(parents=True, exist_ok=True)
    if min(train_n, gold_n) < 1:
        raise ValueError("Cỡ mẫu phải dương.")
    for split in ("train", "val", "test"):
        if splits.get(split):
            _prepare_sheet(splits[split], folder, split, train_n if split == "train" else gold_n, seed)


def _read_review(rows, review_dir, split):
    folder = Path(review_dir)
    indexed = _index(rows)
    sample = json.loads((folder / f"{split}.sample.json").read_text("utf-8"))
    if sample["population"] != _digest(sorted((r["id"], r["group"], r["text"]) for r in rows)):
        raise ValueError(f"Danh sách dòng của tập {split} đã thay đổi.")
    with (folder / f"{split}.csv").open(encoding="utf-8-sig", newline="") as file:
        annotations = list(csv.DictReader(file))
    if sorted(a["id"] for a in annotations) != sorted(sample["ids"]):
        raise ValueError(f"ID trong {split}.csv khác mẫu đã khóa. Giữ nguyên toàn bộ hàng.")
    checked = []
    for ann in annotations:
        status = ann["status"].strip().lower()
        txt = unicodedata.normalize("NFC", ann["transcription"].strip())
        if status not in ("", "ok", "skip"):
            raise ValueError(f"Trạng thái không hợp lệ tại ID {ann['id']}.")
        if status == "ok" and (not txt or not txt.isprintable()):
            raise ValueError(f"ID {ann['id']} cần bản chép tay trên một dòng.")
        if status == "skip" and not ann["note"].strip():
            raise ValueError(f"ID {ann['id']} thiếu lý do bỏ qua.")
        checked.append((indexed[ann["id"]], status, txt))
    return checked


def select_evaluation(rows, review_dir, split, allow_pseudo=False):
    """Choose complete reviewed labels, or explicitly labelled pseudo validation."""
    if split not in ("val", "test"):
        raise ValueError("Chọn val hoặc test.")
    checked = _read_review(rows, review_dir, split)
    if checked and all(status for _, status, _ in checked):
        valid = [dict(row, text=text) for row, status, text in checked if status == "ok"]
        if not valid:
            raise ValueError(f"Không có dòng đọc được trong {split}.csv.")
        return valid, "gold"
    if split == "val" and allow_pseudo:
        pseudo = [row for row in rows if row["text"].strip()]
        if pseudo:
            return pseudo, "pseudo"
    raise ValueError(f"Hoàn thành {split}.csv và đánh dấu ok hoặc skip cho mọi ID trước khi chấm.")


def audit_summary(train_rows, review_dir):
    checked = _read_review(train_rows, review_dir, "train")
    n = len(checked)
    done = sum(bool(status) for _, status, _ in checked)
    correct = sum(status == "ok" and unicodedata.normalize("NFC", row["text"]) == txt
                  for row, status, txt in checked)
    return {"size": n, "reviewed": done, "complete": bool(n and done == n),
            "correct": correct, "exact": correct / n if n else 0.,
            "accepted": bool(n and done == n and correct / n >= .95)}


# Same open-syllable equivalences as n2_eval.normalize_tone, including its q exception.
_SHIFTS = {}
for _base, _v, _o in [("oa", "àáảãạ", "òóỏõọ"), ("oe", "èéẻẽẹ", "òóỏõọ"),
                       ("uy", "ỳýỷỹỵ", "ùúủũụ")]:
    for _new, _old in zip(_v, _o):
        _src, _dst = _base[0] + _new, _old + _base[1]
        for _case in (str.lower, str.title, str.upper):
            _SHIFTS[_case(_src)] = _case(_dst)
_TONE_RE = re.compile(r"(?<![qQ])(" + "|".join(map(re.escape, _SHIFTS)) + r")(?![^\W\d_])")


def _normalize(s):
    return _TONE_RE.sub(lambda m: _SHIFTS[m.group(0)], unicodedata.normalize("NFC", s))


def _strip(s):
    stripped = "".join(c for c in unicodedata.normalize("NFD", s).translate(str.maketrans("đĐ", "dD"))
                       if unicodedata.category(c) != "Mn")
    return unicodedata.normalize("NFC", stripped)


try:
    from rapidfuzz.distance.Levenshtein import distance as _distance
except ImportError:
    def _distance(a, b):
        prev = list(range(len(b) + 1))
        for i, x in enumerate(a, 1):
            curr = [i]
            for j, y in enumerate(b, 1):
                curr.append(min(curr[-1] + 1, prev[j] + 1, prev[j - 1] + (x != y)))
            prev = curr
        return prev[-1]


def score_predictions(rows, predictions):
    """Character/word micro averages using the same references across systems."""
    if not rows or len(predictions) != len(rows):
        raise ValueError("Số dự đoán phải bằng số dòng có nhãn và lớn hơn 0.")
    errors = chars = no_accent_errors = unaccented_chars = word_errors = words = exact = 0
    for row, pred in zip(rows, predictions):
        ref, hyp = _normalize(row["text"]), _normalize(pred)
        if not ref.strip():
            raise ValueError(f"Thiếu nhãn tham chiếu tại {row['id']}.")
        errors += _distance(ref, hyp)
        chars += len(ref)
        no_accent_errors += _distance(_strip(ref), _strip(hyp))
        unaccented_chars += len(_strip(ref))
        word_errors += _distance(ref.split(), hyp.split())
        words += len(ref.split())
        exact += ref == hyp
    return {"lines": len(rows), "exact_lines": exact, "exact": exact/len(rows),
            "char_edits": errors, "chars": chars, "cer": errors/chars,
            "cer_no_accents": no_accent_errors/max(1, unaccented_chars),
            "word_edits": word_errors, "words": words, "wer": word_errors/words}


def compare_predictions(rows, baseline, candidate, seed=42):
    """Final scan test on human labels, paired resampling of whole groups."""
    before, after = score_predictions(rows, baseline), score_predictions(rows, candidate)
    grouped = defaultdict(lambda: [0, 0])
    for row, base, new in zip(rows, baseline, candidate):
        ref = _normalize(row["text"])
        bucket = grouped[row["group"]]
        bucket[0] += _distance(ref, _normalize(new)) - _distance(ref, _normalize(base))
        bucket[1] += len(ref)
    ci = None
    if len(grouped) >= 2:
        groups = np.array(list(grouped.values()), dtype=np.int64)
        rng = np.random.default_rng(seed)
        draws = groups[rng.integers(len(groups), size=(2000, len(groups)))].sum(axis=1)
        ci = np.quantile(draws[:, 0] / draws[:, 1], [.025, .975]).tolist()
    relative = 1 - after["cer"]/before["cer"] if before["cer"] else None
    target_met = before["cer"] > 0 and 10*after["char_edits"] <= 9*before["char_edits"]
    return {"baseline": before, "candidate": after, "groups": len(grouped),
            "delta_cer": after["cer"] - before["cer"], "relative_cer_reduction": relative,
            "delta_cer_ci95": ci, "target_met": target_met,
            "passed": bool(target_met and ci and ci[1] < 0 and len(rows) >= 300)}


def load_camera_rows(root, split):
    """Read the existing project's extracted N2 labels and crop paths, if supplied."""
    if split not in ("val", "test"):
        raise ValueError("Bộ kiểm tra camera chỉ nhận val hoặc test.")
    if not root:
        return {}
    base = Path(root).resolve(strict=True)
    result = {}
    for variant in ("esp_raw", "m4_nafnet_all"):
        path = base / "labels" / f"{split}_{variant}.txt"
        if not path.exists():
            continue
        rows = []
        for line in path.read_text("utf-8-sig").splitlines():
            if not line.strip():
                continue
            relative, text = line.split("\t", 1)
            crop = (base / relative).resolve()
            if not crop.is_relative_to(base) or not text.strip():
                raise ValueError(f"Nhãn hoặc đường dẫn không hợp lệ trong {path}.")
            if not crop.is_file():
                raise FileNotFoundError(crop)
            rows.append({"id": crop.stem, "group": crop.stem.split("_")[0],
                         "text": text, "path": str(crop)})
        if not rows:
            raise ValueError(f"Manifest rỗng: {path}")
        _index(rows)
        result[variant] = rows
    if len(result) == 2:
        refs = [{r["id"]: r["text"] for r in rows} for rows in result.values()]
        if refs[0] != refs[1]:
            raise ValueError("Hai manifest camera có ID hoặc nhãn khác nhau.")
    return result
