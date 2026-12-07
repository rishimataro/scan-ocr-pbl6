"""Image PDF (T098): the app's scan feature. One raster page per document page, not searchable (SDD export spec,
pdf_kind=image). A ready page is printed from its flattened page ('selected') after the scan enhancement; a failed
page is printed from its original photo, unenhanced. Pages are sized to A4 width with the photo's aspect ratio."""
from __future__ import annotations

import io

import cv2
import numpy as np
from PIL import Image

A4_WIDTH_IN = 8.27


def page_image(data: bytes) -> np.ndarray:
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError('không đọc được ảnh trang')
    return image


def write_image_pdf(ir: dict, read_bytes, enhance=None) -> tuple[bytes, dict]:
    """read_bytes(artifact_id) -> image bytes; enhance(BGR array) -> BGR array, or None to print pages as stored.
    -> (pdf bytes, {'pages': n, 'enhanced': k})."""
    pictures, enhanced = [], 0
    for page in sorted(ir['pages'], key=lambda p: p['page_index']):
        ready = page.get('status') != 'failed' and (page.get('selected') or {}).get('artifact_id')
        source = page['selected'] if ready else page['original']
        image = page_image(read_bytes(source['artifact_id']))
        if ready and enhance is not None:
            image = enhance(image)
            enhanced += 1
        pictures.append(Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB)))
    if not pictures:
        raise ValueError('tài liệu không có trang')
    buffer = io.BytesIO()
    first, rest = pictures[0], pictures[1:]
    # Pillow takes one resolution for the whole file, so each page is resampled to the first page's width
    width = first.width
    rest = [p if p.width == width else p.resize((width, max(1, round(p.height * width / p.width)))) for p in rest]
    first.save(buffer, format='PDF', save_all=True, append_images=rest, resolution=width / A4_WIDTH_IN)
    return buffer.getvalue(), {'pages': len(pictures), 'enhanced': enhanced}
