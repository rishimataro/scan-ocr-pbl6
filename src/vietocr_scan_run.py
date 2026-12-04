"""Persistent identity and source snapshot for one Colab training run."""
import hashlib
import json
import os
import re
import uuid
from pathlib import Path


def run_directory(root, run_id):
    if not isinstance(run_id, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}", run_id):
        raise ValueError("RUN_ID phải là tên ngắn chỉ gồm chữ ASCII, số, dấu gạch ngang hoặc gạch dưới.")
    return Path(root) / "runs" / run_id


def write_json(path, document):
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(document, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def digest(value):
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def archive_run(run, settings, source_directory):
    """Bind training options and the exact executable sources before accessing checkpoints."""
    run = Path(run)
    destination = run / "code"
    destination.mkdir(parents=True, exist_ok=True)
    files = sorted(Path(source_directory).glob("*.py"))
    if not files:
        raise ValueError("Thiếu mã nguồn để lưu lại đợt train.")
    sources = {file.name: hashlib.sha256(file.read_bytes()).hexdigest() for file in files}
    record = {"settings": settings, "sources": sources}
    signature = digest(record)
    marker = run / "run.json"
    if marker.exists() and json.loads(marker.read_text("utf-8")) != record:
        raise ValueError("RUN_ID này có dữ liệu, cấu hình hoặc mã nguồn khác. Khôi phục cấu hình cũ hoặc đặt RUN_ID mới.")
    for file in files:
        target = destination / file.name
        if target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() == sources[file.name]:
            continue
        temporary = target.with_name(f".{target.name}.{uuid.uuid4().hex}.tmp")
        temporary.write_bytes(file.read_bytes())
        if hashlib.sha256(temporary.read_bytes()).hexdigest() != sources[file.name]:
            raise OSError(f"Lỗi xác minh mã trên Drive: {target}")
        os.replace(temporary, target)
    if not marker.exists():
        write_json(marker, record)
    return signature
