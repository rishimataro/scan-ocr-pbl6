"""Safely unpack and index a Drive-hosted VietOCR synthetic dataset archive."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import shutil
import unicodedata
import uuid
import zipfile
from pathlib import Path, PurePosixPath


IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
ANNOTATION_SUFFIXES = {".txt", ".tsv", ".csv", ".jsonl", ".json", ".parquet"}
IMAGE_FIELDS = ("image", "image_path", "image_file", "img", "path", "filename", "file_name", "file")
TEXT_FIELDS = ("text", "transcription", "transcript", "label", "ground_truth", "gt", "caption", "sentence")
SPLIT_FIELDS = ("split", "subset", "partition", "set")
EVAL_SPLITS = {"val", "valid", "validation", "dev", "test", "eval", "evaluation", "benchmark"}


def _atomic_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporary, path)


def _safe_target(root: Path, archive_name: str) -> Path:
    name = archive_name.replace("\\", "/")
    relative = PurePosixPath(name)
    if relative.is_absolute() or any(part in ("", ".", "..") for part in relative.parts):
        raise ValueError(f"Đường dẫn không an toàn trong ZIP: {archive_name!r}")
    target = (root / Path(*relative.parts)).resolve()
    if root.resolve() not in target.parents:
        raise ValueError(f"Đường dẫn ZIP vượt khỏi thư mục đích: {archive_name!r}")
    return target


def extract_zip_resumable(archive: Path, destination: Path, identity: dict, quota_free: int | None = None):
    """Extract atomically per member so rerunning after interruption skips completed files."""
    archive, destination = Path(archive), Path(destination)
    if not archive.is_file():
        raise FileNotFoundError(f"Không tìm thấy archive VietOCR Synthetic Dataset: {archive}")
    destination.mkdir(parents=True, exist_ok=True)
    marker = destination / "extraction_manifest.json"
    if marker.is_file():
        previous = json.loads(marker.read_text(encoding="utf-8"))
        complete = previous.get("complete") is True and previous.get("identity") == identity
        complete = complete and all(
            (_safe_target(destination, item["path"]).is_file()
             and _safe_target(destination, item["path"]).stat().st_size == item["size"])
            for item in previous.get("files", [])
        )
        if complete:
            return previous

    with zipfile.ZipFile(archive) as zipped:
        members = [item for item in zipped.infolist() if not item.is_dir()]
        total_bytes = sum(item.file_size for item in members)
        if not members:
            raise ValueError("Archive không chứa file dữ liệu nào.")
        targets = [(item, _safe_target(destination, item.filename)) for item in members]
        remaining_bytes = sum(item.file_size for item, target in targets
                              if not target.is_file() or target.stat().st_size != item.file_size)
        if quota_free is not None and remaining_bytes > quota_free:
            raise OSError(f"Còn cần {remaining_bytes / 2**30:.1f} GiB để tiếp tục giải nén, "
                          f"Drive còn {quota_free / 2**30:.1f} GiB.")
        inventory = []
        for index, (item, target) in enumerate(targets, 1):
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.is_file() or target.stat().st_size != item.file_size:
                temporary = target.with_name(f".{target.name}.{uuid.uuid4().hex}.part")
                try:
                    with zipped.open(item) as source, temporary.open("xb") as output:
                        shutil.copyfileobj(source, output, length=8 * 1024 * 1024)
                        output.flush()
                        os.fsync(output.fileno())
                    if temporary.stat().st_size != item.file_size:
                        raise OSError(f"Kích thước giải nén sai: {item.filename}")
                    os.replace(temporary, target)
                finally:
                    temporary.unlink(missing_ok=True)
            inventory.append({"path": item.filename, "size": item.file_size, "crc32": f"{item.CRC:08x}"})
            if index % 500 == 0:
                print(f"Đã giải nén {index:,}/{len(members):,} file", flush=True)
        result = {"identity": identity, "complete": True, "files": inventory,
                  "file_count": len(members), "uncompressed_bytes": total_bytes}
        _atomic_json(marker, result)
        return result


def _field(record: dict, names):
    lowered = {str(key).strip().lower(): value for key, value in record.items()}
    for name in names:
        value = lowered.get(name)
        if isinstance(value, dict):
            value = value.get("path") or value.get("name") or value.get("filename")
        if isinstance(value, (str, int)) and str(value).strip():
            return str(value).strip()
    return ""


def _json_records(value):
    if isinstance(value, list):
        for item in value:
            yield from _json_records(item)
    elif isinstance(value, dict):
        if _field(value, IMAGE_FIELDS) and _field(value, TEXT_FIELDS):
            yield value
        else:
            for item in value.values():
                if isinstance(item, (list, dict)):
                    yield from _json_records(item)


def _delimited_records(path: Path):
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        sample = handle.read(8192)
        handle.seek(0)
        first_line = next((line for line in sample.splitlines() if line.strip()), "")
        if path.suffix.lower() == ".tsv" or "\t" in first_line:
            delimiter = "\t"
        elif path.suffix.lower() == ".txt" and "|" in first_line:
            delimiter = "|"
        elif path.suffix.lower() == ".txt" and ";" in first_line:
            delimiter = ";"
        else:
            delimiter = ","
        reader = csv.reader(handle, delimiter=delimiter)
        first = next(reader, None)
        if not first:
            return
        header = [cell.strip().lower() for cell in first]
        if any(field in header for field in IMAGE_FIELDS) and any(field in header for field in TEXT_FIELDS):
            for values in reader:
                if values:
                    record = dict(zip(header, values, strict=False))
                    text_field = next(field for field in TEXT_FIELDS if field in header)
                    if len(values) > len(header):
                        record[text_field] = delimiter.join(values[header.index(text_field):])
                    yield record
            return
        if len(first) >= 2:
            yield {"image": first[0].strip(), "text": delimiter.join(first[1:]).strip()}
        for values in reader:
            if len(values) >= 2:
                yield {"image": values[0].strip(), "text": delimiter.join(values[1:]).strip()}
            elif values:
                line = values[0].strip()
                separator = next((item for item in ("|", ";") if item in line), None)
                pair = line.split(separator, 1) if separator else line.split(maxsplit=1)
                if len(pair) == 2:
                    yield {"image": pair[0].strip(), "text": pair[1].strip()}


def _parquet_records(path: Path):
    import pyarrow.parquet as pq

    parquet = pq.ParquetFile(path)
    for batch in parquet.iter_batches(batch_size=256):
        for record in batch.to_pylist():
            yield record


def _annotation_records(path: Path):
    suffix = path.suffix.lower()
    if suffix == ".parquet":
        yield from _parquet_records(path)
    elif suffix == ".jsonl":
        with path.open("r", encoding="utf-8-sig") as handle:
            for line in handle:
                if line.strip():
                    item = json.loads(line)
                    yield from _json_records(item)
    elif suffix == ".json":
        if path.stat().st_size > 256 * 1024 * 1024:
            raise ValueError(f"JSON lớn hơn 256 MiB, cần chuyển thành JSONL/CSV trước: {path}")
        yield from _json_records(json.loads(path.read_text(encoding="utf-8-sig")))
    else:
        yield from _delimited_records(path)


def _resolve_image(root: Path, annotation: Path, raw_path: str):
    relative = PurePosixPath(raw_path.replace("\\", "/"))
    if relative.is_absolute() or any(part == ".." for part in relative.parts):
        return None
    candidates = (root / Path(*relative.parts), annotation.parent / Path(*relative.parts))
    for candidate in candidates:
        resolved = candidate.resolve()
        if root.resolve() in resolved.parents and resolved.is_file() and resolved.suffix.lower() in IMAGE_SUFFIXES:
            return resolved
    return None


def _is_eval_record(split: str, path: Path, image: Path, root: Path):
    parts = (*path.relative_to(root).parts, *image.relative_to(root).parts)
    tokens = {token for part in parts for token in re.split(r"[^a-z0-9]+", part.lower()) if token}
    named_eval = path.stem.lower() in EVAL_SPLITS or bool(tokens.intersection(EVAL_SPLITS))
    return split.strip().lower() in EVAL_SPLITS or named_eval or bool(tokens.intersection(EVAL_SPLITS))


def discover_synthetic_rows(root: Path, vocab, max_chars=120):
    """Index common CSV/TSV/TXT/JSONL annotation formats; ignore explicit val/test files."""
    root = Path(root).resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Không tìm thấy thư mục dữ liệu đã giải nén: {root}")
    annotations = sorted(path for path in root.rglob("*")
                         if path.is_file() and path.suffix.lower() in ANNOTATION_SUFFIXES
                         and not (set(part.lower() for part in path.relative_to(root).parts)
                                  & {"readme", "license", "licence", "docs"}))
    accepted, seen_paths = [], {}
    stats = {"annotation_files": len(annotations), "records": 0, "missing_images": 0,
             "excluded_eval": 0, "excluded_oov": 0, "excluded_empty_or_long": 0, "duplicates": 0}
    vocab_chars = set(vocab)
    for annotation in annotations:
        for record in _annotation_records(annotation):
            stats["records"] += 1
            image_ref, text = _field(record, IMAGE_FIELDS), _field(record, TEXT_FIELDS)
            image = _resolve_image(root, annotation, image_ref) if image_ref else None
            if image is None:
                stats["missing_images"] += 1
                continue
            if _is_eval_record(_field(record, SPLIT_FIELDS), annotation, image, root):
                stats["excluded_eval"] += 1
                continue
            text = " ".join(unicodedata.normalize("NFC", text).split())
            if not text or len(text) > max_chars:
                stats["excluded_empty_or_long"] += 1
                continue
            if any(char not in vocab_chars for char in text):
                stats["excluded_oov"] += 1
                continue
            relative = image.relative_to(root).as_posix()
            if relative in seen_paths:
                if seen_paths[relative] != text:
                    raise ValueError(f"Hai nhãn khác nhau cho cùng ảnh: {relative}")
                stats["duplicates"] += 1
                continue
            seen_paths[relative] = text
            digest = hashlib.sha256(f"{relative}\0{text}".encode("utf-8")).hexdigest()
            accepted.append({"id": digest[:24], "path": str(image), "text": text,
                             "group": PurePosixPath(relative).parent.as_posix()})
    if not accepted:
        samples = [path.relative_to(root).as_posix() for path in annotations[:20]]
        raise ValueError("Không tìm thấy cặp ảnh/nhãn train có thể dùng. "
                         f"Đã quét {len(annotations)} file annotation: {samples}")
    stats["accepted"] = len(accepted)
    return accepted, stats


def exclude_protected_duplicates(rows, protected_rows):
    """Drop synthetic rows matching protected book validation/test by exact text or image bytes."""
    protected_text = {" ".join(unicodedata.normalize("NFC", row["text"]).split()) for row in protected_rows}
    protected_hashes = set()
    for row in protected_rows:
        with Path(row["path"]).open("rb") as stream:
            protected_hashes.add(hashlib.file_digest(stream, "sha256").hexdigest())
    result, seen_hashes = [], set()
    removed = {"protected_text": 0, "protected_image": 0, "synthetic_image_duplicate": 0}
    for row in rows:
        normalized = " ".join(unicodedata.normalize("NFC", row["text"]).split())
        if normalized in protected_text:
            removed["protected_text"] += 1
            continue
        with Path(row["path"]).open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if digest in protected_hashes:
            removed["protected_image"] += 1
        elif digest in seen_hashes:
            removed["synthetic_image_duplicate"] += 1
        else:
            seen_hashes.add(digest)
            result.append(row)
    if not result:
        raise ValueError("Không còn mẫu train synthetic sau khi loại trùng với gold book.")
    return result, removed

