"""Chuẩn bị crop một dòng từ ảnh và transcript theo đoạn. Drive giữ bản có thể tái lập."""
from __future__ import annotations

import hashlib
import itertools
import json
import os
import random
import re
import shutil
import tempfile
import unicodedata
import uuid
import zipfile
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path, PurePosixPath

import cv2
import numpy as np


def _norm(text):
    chars = str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'", "–": "-", "—": "-", "…": "..."})
    return " ".join(unicodedata.normalize("NFC", text).translate(chars).split())


def _key(text):
    return tuple(re.findall(r"\w+", _norm(text).casefold()))


def _digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _save_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + "." + uuid.uuid4().hex + ".tmp")
    with temp.open("w", encoding="utf-8", newline="\n") as stream:
        stream.write(text)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, path)


def _json(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True)


def _read_shard(path):
    import pyarrow.parquet as pq

    for batch in pq.ParquetFile(path).iter_batches(columns=["image", "label"], batch_size=8):
        for row in batch.to_pylist():
            image = row["image"]
            blob = image.get("bytes") if isinstance(image, dict) else image
            if not isinstance(blob, bytes) or not isinstance(row["label"], str):
                raise ValueError(f"Không đọc được cột image.bytes hoặc label trong {path.name}.")
            yield blob, row["label"]


def group_sources(items, seed):
    """Group exact reduced pixels, identical labels and close overlapping word shingles."""
    entries = sorted(items, key=lambda item: item["source"])
    parents = list(range(len(entries)))
    exact = {}
    postings = defaultdict(list)
    signatures = []

    def root(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    for i, row in enumerate(entries):
        words = _key(row["label"])
        for signature in (("pixels", row["pixels"]), ("text", words)):
            if signature[1]:
                prior = exact.setdefault(signature, i)
                parents[root(i)] = root(prior)
        grams = set(zip(words, words[1:], words[2:]))
        counts = Counter(j for g in grams for j in postings[g])
        for j, overlap in counts.items():
            smaller = min(len(signatures[j]), len(grams))
            union = len(signatures[j]) + len(grams) - overlap
            if overlap >= 3 and (overlap >= 0.60 * union or
                                 (overlap >= 7 and overlap >= 0.85 * smaller)):
                parents[root(i)] = root(j)
        for g in grams:
            postings[g].append(i)
        signatures.append(grams)
    clusters = defaultdict(list)
    for i, row in enumerate(entries):
        clusters[root(i)].append(row["source"])
    groups = sorted(min(ids) for ids in clusters.values())
    if len(groups) < 3:
        raise ValueError("Cần ít nhất ba cụm tài liệu độc lập để chia train/val/test.")
    random.Random(seed).shuffle(groups)
    hold = max(1, round(len(groups) * 0.10))
    splits = {g: "val" if i < hold else "test" if i < 2 * hold else "train"
              for i, g in enumerate(groups)}
    return {item: (min(ids), splits[min(ids)]) for ids in clusters.values() for item in ids}


def _source_id(path, index):
    return f"{path.stem}-{index:05d}"


def _index(raw_files):
    result = []
    for path in raw_files:
        for i, (blob, label) in enumerate(_read_shard(path)):
            gray = cv2.imdecode(np.frombuffer(blob, np.uint8), cv2.IMREAD_REDUCED_GRAYSCALE_8)
            if gray is None:
                raise ValueError(f"Ảnh lỗi tại {_source_id(path, i)}")
            thumb = cv2.resize(gray, (64, 64), interpolation=cv2.INTER_AREA)
            result.append({"source": _source_id(path, i), "label": label,
                           "pixels": hashlib.sha256(thumb.tobytes()).hexdigest()})
    return result


def align_lines(hypotheses, label):
    """Project boundaries of matched character runs to word boundaries in the reference."""
    normalized = [_norm(h).lower() for h in hypotheses]
    hyp = " ".join(normalized)
    ref = _norm(label)
    if not ref or not hyp.strip():
        return [""] * len(normalized)
    # Vietnamese lowercasing preserves offsets for the model's alphabet.
    lower = ref.lower()
    if len(lower) != len(ref):
        return [""] * len(normalized)
    matcher = SequenceMatcher(None, hyp, lower, autojunk=False)
    if matcher.ratio() < 0.55:
        return [""] * len(normalized)
    blocks = [b for b in matcher.get_matching_blocks() if b.size]
    candidates = [0, *[i for i, c in enumerate(ref) if c == " "], len(ref)]
    cuts = [0]
    offset = -1
    for h in normalized[:-1]:
        offset += len(h) + 1
        left = max((b.a + b.size, b.b + b.size) for b in blocks if b.a + b.size <= offset) \
            if any(b.a + b.size <= offset for b in blocks) else (0, 0)
        right = next(((b.a, b.b) for b in blocks if b.a >= offset), (len(hyp), len(ref)))
        exact = next((b.b + offset - b.a for b in blocks if b.a <= offset < b.a + b.size), None)
        fraction = (offset - left[0]) / max(1, right[0] - left[0])
        target = exact if exact is not None else left[1] + fraction * (right[1] - left[1])
        cuts.append(min((k for k in candidates if k >= cuts[-1]), key=lambda k: abs(k-target)))
    cuts.append(len(ref))
    labels = []
    for h, a, b in zip(normalized, cuts, cuts[1:]):
        candidate = ref[a:b].strip()
        score = SequenceMatcher(None, h, candidate.lower(), autojunk=False).ratio()
        labels.append(candidate if h and score >= 0.84 else "")
    return labels


def _boxes(bgr):
    from ocr_pipeline import detect_lines

    boxes = []
    for raw in detect_lines(bgr):
        x0, y0, x1, y1 = map(int, raw)
        w, h = x1-x0, y1-y0
        # Wide lines are split only where a whole inter-word gap can be found.
        gray = cv2.cvtColor(bgr[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
        _, ink = cv2.threshold(gray, 0, 1, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
        cuts = [0]
        for k in range(1, int(np.ceil(w / (15*h)))):
            center = round(k*w/np.ceil(w/(15*h)))
            lo, hi = max(cuts[-1]+h, center-2*h), min(w-h, center+2*h)
            free = np.flatnonzero(ink[:,lo:hi].sum(axis=0) == 0) + lo
            groups = np.split(free, np.flatnonzero(np.diff(free)>1)+1)
            gaps = [g for g in groups if len(g) >= max(2, h//12)]
            if gaps:
                gap = max(gaps, key=len)
                cuts.append(int(gap[len(gap)//2]))
        cuts.append(w)
        boxes.extend((x0+a, y0, x0+b, y1) for a,b in zip(cuts,cuts[1:]))
    return boxes


def _write_page(archive, source, blob, label, group, split, recognize, vocab, max_chars):
    from PIL import Image

    bgr = cv2.imdecode(np.frombuffer(blob, np.uint8), cv2.IMREAD_COLOR)
    if bgr is None:
        raise ValueError(f"Ảnh hỏng tại {source}")
    boxes = _boxes(bgr)
    if not boxes:
        return [{"id": source, "source": source, "group": group, "split": split,
                 "reason": "no_lines", "text": "", "bbox": None, "label_raw": label}]
    crops = [bgr[y0:y1,x0:x1] for x0,y0,x1,y1 in boxes]
    hypotheses = []
    for start in range(0, len(crops), 16):
        batch = [Image.fromarray(cv2.cvtColor(a, cv2.COLOR_BGR2RGB)) for a in crops[start:start+16]]
        hypotheses.extend(recognize(batch))
    if len(hypotheses) != len(crops):
        raise ValueError(f"Số dự đoán và số crop không khớp ở {source}")
    labels = align_lines(hypotheses, label)
    rows = []
    for i,(box, crop, hyp, text) in enumerate(zip(boxes, crops, hypotheses, labels)):
        rid = f"{source}-l{i:03d}"
        reason = "aligned"
        if not text:
            reason = "uncertain_alignment"
        elif len(text) > max_chars:
            reason = "too_long"
        elif set(text) - vocab:
            reason = "outside_vocab"
        ok, png = cv2.imencode(".png", crop)
        if not ok:
            raise OSError(f"Không mã hóa được crop {rid}")
        archive.writestr(f"{rid}.png", png.tobytes())
        rows.append({"id": rid, "source": source, "group": group, "split": split,
                     "text": text if reason == "aligned" else "", "reason": reason,
                     "bbox": list(box), "hypothesis": hyp, "aligned_text": text})
    return rows


def _read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _part_paths(data_dir, part):
    if not re.fullmatch(r"[\w.-]+-part-\d{4}", part):
        raise ValueError("Tên gói crop không hợp lệ.")
    shard = part.rsplit("-part-", 1)[0]
    folder = Path(data_dir) / "parts" / shard
    return folder / (part + ".zip"), folder / (part + ".json")


def _part_info(data_dir, part, signature):
    try:
        archive_path, receipt_path = _part_paths(data_dir, part)
        receipt = _read_json(receipt_path)
        relative = archive_path.relative_to(data_dir).as_posix()
        if (receipt["signature"] == signature and receipt["file"] == relative and
                _digest(archive_path) == receipt["sha256"]):
            return receipt
    except (FileNotFoundError, json.JSONDecodeError, KeyError):
        pass
    return None


def _commit_part(data_dir, local, name, signature, rows):
    digest = _digest(local)
    archive_path, receipt_path = _part_paths(data_dir, name)
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    upload = archive_path.with_name("." + name + "." + uuid.uuid4().hex + ".tmp")
    with local.open("rb") as src, upload.open("xb") as dst:
        shutil.copyfileobj(src, dst, 1 << 20)
        dst.flush()
        os.fsync(dst.fileno())
    if _digest(upload) != digest:
        raise OSError(f"Drive chưa ghi đủ {name}. Chạy lại ô chuẩn bị dữ liệu.")
    os.replace(upload, archive_path)
    info = {"file": archive_path.relative_to(data_dir).as_posix(),
            "sha256": digest, "signature": signature,
            "accepted": dict(Counter(r["split"] for r in rows if r["text"])),
            "reason_counts": dict(Counter(r["reason"] for r in rows))}
    _save_text(receipt_path, _json(info))
    return info


def _prepare_part(data_dir, work_dir, part, pages, split_of, recognize, vocab, max_chars, signature):
    rows = []
    with tempfile.TemporaryDirectory(dir=work_dir) as temp:
        local = Path(temp) / "part.zip"
        with zipfile.ZipFile(local, "w", allowZip64=True) as archive:
            for source, blob, label in pages:
                group, split = split_of[source]
                rows.extend(_write_page(archive, source, blob, label, group, split,
                                        recognize, vocab, max_chars))
            archive.writestr("manifest.json", _json(rows), compress_type=zipfile.ZIP_DEFLATED)
        return _commit_part(data_dir, local, part, signature, rows)


def _build_parts(paths, options, chosen, split_of, data_dir, work_dir, recognize, signature):
    parts = []
    part_size = 32
    vocab = set(options["vocab"])
    for path in paths:
        prefix = path.stem + "-"
        sources = sorted(s for s in split_of if s.startswith(prefix))
        if not any(s in chosen for s in sources):
            continue
        plan = []
        for start in range(0, len(sources), part_size):
            subset = sources[start:start+part_size]
            if any(s in chosen for s in subset):
                name = f"{path.stem}-part-{start//part_size:04d}"
                plan.append((start, subset, name, _part_info(data_dir, name, signature)))
        if all(receipt for _, _, _, receipt in plan):
            parts.extend(receipt for _, _, _, receipt in plan)
            continue
        with_stream = iter(_read_shard(path))
        consumed = 0
        for start, subset, name, receipt in plan:
            for _ in itertools.islice(with_stream, start-consumed):
                pass
            batch = list(itertools.islice(with_stream, len(subset)))
            if len(batch) != len(subset):
                raise ValueError(f"Số hàng thay đổi trong {path.name}")
            consumed = start + len(batch)
            if receipt is None:
                pages = [(s, blob, label) for s,(blob,label) in zip(subset,batch) if s in chosen]
                receipt = _prepare_part(data_dir, work_dir, name, pages, split_of, recognize,
                                        vocab, options["max_chars"], signature)
                print(f"{name} · {receipt['accepted']}", flush=True)
            parts.append(receipt)
    return parts


def prepare_data(raw_dir, data_dir, work_dir, recognize, vocab, seed=42, max_chars=120,
                 recognizer_id="vgg_transformer", pilot_only=False):
    """Commit independent 32-source crop packs on Drive. Incomplete packs are regenerated."""
    raw_dir, data_dir, work_dir = map(Path, (raw_dir, data_dir, work_dir))
    paths = sorted((raw_dir/"data").glob("train-*.parquet"))
    if not paths:
        raise FileNotFoundError(f"Không có data/train-*.parquet trong {raw_dir}")
    data_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)
    snapshot = raw_dir/"snapshot.json"
    raw_key = _digest(snapshot) if snapshot.exists() else [_digest(p) for p in paths]
    options = {"version": 1, "raw": raw_key, "seed": seed, "vocab": vocab, "max_chars": max_chars,
               "teacher": recognizer_id, "pilot": pilot_only}
    signature = hashlib.sha256(_json(options).encode()).hexdigest()
    config_path = data_dir/"config.json"
    if config_path.exists() and _read_json(config_path) != options:
        raise ValueError("Thư mục dataset dùng cấu hình khác. Chọn version dữ liệu mới.")
    _save_text(config_path, _json(options))
    index_path = data_dir/"sources.json"
    if not index_path.is_file():
        items = _index(paths)
        split_of = group_sources(items, seed)
        _save_text(index_path, _json([{**r, "group":split_of[r["source"]][0],
                                      "split":split_of[r["source"]][1]} for r in items]))
    sources = _read_json(index_path)
    split_of = {r["source"]: (r["group"],r["split"]) for r in sources}
    if pilot_only:
        # Sample across transcript lengths to include short headings and dense paragraphs.
        ordered = sorted((r for r in sources if r["split"]=="train"),
                         key=lambda r: (len(r["label"]), r["source"]))
        rng = random.Random(seed)
        n = min(100, len(ordered))
        chosen = {rng.choice(ordered[i*len(ordered)//n:(i+1)*len(ordered)//n])["source"]
                  for i in range(n)}
    else:
        chosen = set(split_of)
    parts = _build_parts(paths, options, chosen, split_of, data_dir, work_dir, recognize, signature)
    accepted = Counter()
    reasons = Counter()
    for part in parts:
        accepted.update(part["accepted"])
        reasons.update(part["reason_counts"])
    if not accepted["train"]:
        raise ValueError("Không có dòng train đạt kiểm tra. Xem manifest trong các gói crop.")
    info = {"signature": signature, "sources_sha256": _digest(index_path), "parts": parts,
            "source_count":len(chosen), "accepted":dict(accepted), "reason_counts":dict(reasons)}
    _save_text(data_dir/"dataset.json", _json(info))


def _local_rows(data_dir, part, destination):
    filename = part["file"]
    relative = PurePosixPath(filename)
    if (len(relative.parts) != 3 or relative.parts[0] != "parts"
            or not re.fullmatch(r"[\w.-]+\.zip", relative.name)):
        raise ValueError("Tên gói crop không hợp lệ.")
    part_name = relative.name[:-4]
    archive_path, _ = _part_paths(data_dir, part_name)
    if relative.as_posix() != archive_path.relative_to(data_dir).as_posix():
        raise ValueError("Đường dẫn gói crop không khớp tên shard.")
    local = destination / part_name
    local.mkdir(parents=True, exist_ok=True)
    marker = local/".verified"
    manifest = local/"manifest.json"
    if marker.exists() and manifest.exists() and marker.read_text() == part["sha256"]:
        rows = _read_json(manifest)
        if all((local/(r["id"]+".png")).is_file() for r in rows if r["bbox"]):
            return rows, local
    with tempfile.TemporaryDirectory(dir=destination) as tmp:
        cached = Path(tmp)/"archive.zip"
        shutil.copyfile(archive_path, cached)
        if _digest(cached) != part["sha256"]:
            raise ValueError(f"Checksum sai ở {filename}. Chạy lại ô chuẩn bị dữ liệu.")
        with zipfile.ZipFile(cached) as archive:
            rows = json.loads(archive.read("manifest.json"))
            for row in rows:
                if not re.fullmatch(r"[\w-]+", row["id"]):
                    raise ValueError("ID crop không hợp lệ.")
                if row["bbox"]:
                    name = row["id"]+".png"
                    (local/name).write_bytes(archive.read(name))
        _save_text(manifest, _json(rows))
        _save_text(marker, part["sha256"])
    return rows, local


def load_rows(data_dir, work_dir):
    """Restore temporary SSD crops and expose all validation/test candidates for manual review."""
    data_dir = Path(data_dir)
    manifest = _read_json(data_dir/"dataset.json")
    if _digest(data_dir/"sources.json") != manifest["sources_sha256"]:
        raise ValueError("Danh sách nguồn đã thay đổi so với manifest.")
    destination = Path(work_dir).resolve()/manifest["signature"]
    result = {"train":[], "val":[], "test":[]}
    labels = {s: [] for s in result}
    seen = {}
    for part in manifest["parts"]:
        rows, local = _local_rows(data_dir, part, destination)
        for row in rows:
            split, group = row["split"], row["group"]
            if seen.setdefault(group, split) != split:
                raise ValueError(f"Cụm {group} xuất hiện ở nhiều tập.")
            if not row["bbox"] or (not row["text"] and split == "train"):
                continue
            image = local/(row["id"]+".png")
            result[split].append({**row,"path":str(image)})
            if row["text"]:
                labels[split].append(f"{image.relative_to(destination).as_posix()}\t{row['text']}\n")
    for split, lines in labels.items():
        _save_text(data_dir/f"{split}.tsv", "".join(lines))
    return result
