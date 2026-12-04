"""Small, reusable safeguards for the SmartDoc-QA Colab workflow."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath


def file_hash(path: Path, algorithm: str = "sha256") -> str:
    digest = hashlib.new(algorithm)
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def create_run_dir(parent: Path) -> Path:
    parent = Path(parent)
    parent.mkdir(parents=True, exist_ok=True)
    name = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run = parent / f"{name}_{uuid.uuid4().hex[:8]}"
    run.mkdir(exist_ok=False)
    return run


def _check_member(info: zipfile.ZipInfo) -> None:
    name = info.filename
    path = PurePosixPath(name)
    mode = info.external_attr >> 16
    if (not name or "\\" in name or path.is_absolute() or ".." in path.parts
            or (path.parts and ":" in path.parts[0]) or stat.S_ISLNK(mode)):
        raise ValueError(f"ZIP chứa đường dẫn không an toàn: {name!r}")


def extract_verified_zip(archive: Path, target: Path) -> dict:
    """Verify ZIP contents during extraction, never merge into an existing tree.

    Partial extraction is left in a separately named directory on failure for
    inspection, never mistaken for a completed extraction.
    """
    archive, target = Path(archive), Path(target)
    digest = file_hash(archive)
    marker = target / ".smartdoc_extraction.json"
    if target.exists():
        if not marker.is_file():
            raise ValueError(f"Thư mục đã tồn tại nhưng chưa được xác nhận: {target}")
        state = json.loads(marker.read_text(encoding="utf-8"))
        if state.get("sha256") != digest:
            raise ValueError("Dữ liệu đã giải nén không khớp ZIP hiện tại")
        return state

    target.parent.mkdir(parents=True, exist_ok=True)
    staging = target.with_name(target.name + ".partial-" + uuid.uuid4().hex[:8])
    with zipfile.ZipFile(archive) as source:
        entries = source.infolist()
        for entry in entries:
            _check_member(entry)
        names = [entry.filename.rstrip("/") for entry in entries if not entry.is_dir()]
        if len(names) != len(set(names)) or ".smartdoc_extraction.json" in names:
            raise ValueError("ZIP có đường dẫn trùng hoặc xung đột với tệp trạng thái")
        staging.mkdir(exist_ok=False)
        for entry in entries:
            destination = staging.joinpath(*PurePosixPath(entry.filename).parts)
            if entry.is_dir():
                destination.mkdir(parents=True, exist_ok=True)
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            with source.open(entry) as inp, destination.open("xb") as out:
                shutil.copyfileobj(inp, out, length=8 * 1024 * 1024)
        state = {"sha256": digest, "entries": len(names),
                 "uncompressed_bytes": sum(e.file_size for e in entries)}
        (staging / marker.name).write_text(json.dumps(state, indent=2), encoding="utf-8")
    os.rename(staging, target)
    return state
