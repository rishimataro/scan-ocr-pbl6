"""Prepare verified sharp references for synthetic deblurring, split by document.

The CSV must contain document_id,reference. Each reference must be a relative
path beneath --input, and the user must verify that it is a sharp reference
for that document from the dataset metadata. This tool intentionally does not
infer document IDs, distortions, OCR labels, or real pairs from filenames.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import tempfile
from collections import Counter
from pathlib import Path

import cv2
import numpy as np


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def read_image(path: Path):
    image = cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f'Không đọc được ảnh: {path}')
    return image


def load_references(root: Path, manifest: Path):
    root = root.resolve(strict=True)
    with manifest.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        if not {'document_id', 'reference'}.issubset(reader.fieldnames or []):
            raise ValueError('CSV cần cột document_id,reference')
        rows = list(reader)
    if not rows:
        raise ValueError('CSV không có ảnh tham chiếu')
    refs, seen = [], {}
    for row in rows:
        document, ref = row['document_id'].strip(), row['reference'].strip()
        if not document or not ref or Path(ref).is_absolute():
            raise ValueError('document_id và đường dẫn tương đối reference là bắt buộc')
        path = (root / ref).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError(f'Ảnh không nằm trong thư mục input: {ref}')
        digest = sha256_file(path)
        if digest in seen:
            raise ValueError(f'Ảnh trùng nội dung: {ref} và {seen[digest]}')
        seen[digest] = ref
        image = read_image(path)
        refs.append({'document_id': document, 'reference': ref, 'sha256': digest,
                     'width': int(image.shape[1]), 'height': int(image.shape[0])})
    return refs


def document_splits(refs, seed):
    docs = sorted({r['document_id'] for r in refs},
                  key=lambda d: hashlib.sha256(f'{seed}:{d}'.encode('utf-8')).digest())
    if len(docs) < 3:
        raise ValueError('Cần tối thiểu 3 tài liệu khác nhau để chia train/val/test')
    val = max(1, math.floor(len(docs) * 0.1))
    test = max(1, math.ceil(len(docs) * 0.2))
    train = len(docs) - val - test
    if train < 1:
        raise ValueError('Không đủ tài liệu để chia train/val/test')
    return {d: ('train' if i < train else 'val' if i < train + val else 'test')
            for i, d in enumerate(docs)}


def prepare(root: Path, manifest: Path, output: Path, seed: int, long_side: int):
    if output.exists():
        raise FileExistsError(f'Không ghi đè thư mục đã có: {output}')
    if long_side < 1:
        raise ValueError('--long-side phải lớn hơn 0')
    root = root.resolve(strict=True)
    refs = load_references(root, manifest)
    splits = document_splits(refs, seed)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.smartdoc-prepare-', dir=str(output.parent)) as temp:
        stage = Path(temp) / 'data'
        for split in ('train', 'val', 'test'):
            (stage / split / 'gt').mkdir(parents=True)
        images = []
        for index, ref in enumerate(refs):
            image = read_image(root / ref['reference'])
            h, w = image.shape[:2]
            if max(h, w) > long_side:
                factor = long_side / max(h, w)
                image = cv2.resize(image, (max(1, round(w * factor)), max(1, round(h * factor))),
                                   interpolation=cv2.INTER_AREA)
            split = splits[ref['document_id']]
            rel = Path(split) / 'gt' / f'{index:06d}_{ref["sha256"][:12]}.png'
            ok, encoded = cv2.imencode('.png', image)
            if not ok:
                raise ValueError(f'Không ghi được ảnh: {ref["reference"]}')
            (stage / rel).write_bytes(encoded.tobytes())
            images.append({**ref, 'split': split, 'output': rel.as_posix()})
        meta = {'seed': seed, 'long_side': long_side, 'reference_manifest_sha256': sha256_file(manifest),
                'split_by': 'document_id', 'documents': splits, 'images': images,
                'warning': 'References and document IDs must be verified against original dataset metadata; no real blurry pairs are constructed.'}
        (stage / 'manifest.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
        # rename refuses a non-empty existing directory on supported local filesystems.
        if output.exists():
            raise FileExistsError(f'Không ghi đè thư mục đã có: {output}')
        os.rename(stage, output)
    print(json.dumps({'documents': dict(Counter(splits.values())),
                      'images': dict(Counter(i['split'] for i in images)),
                      'output': str(output)}, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--input', required=True, type=Path, help='thư mục dữ liệu gốc')
    ap.add_argument('--manifest', required=True, type=Path, help='CSV document_id,reference đã xác minh')
    ap.add_argument('--output', required=True, type=Path, help='thư mục mới, không được tồn tại')
    ap.add_argument('--seed', type=int, default=42)
    ap.add_argument('--long-side', type=int, default=1024)
    args = ap.parse_args()
    prepare(args.input, args.manifest, args.output, args.seed, args.long_side)


if __name__ == '__main__':
    main()
