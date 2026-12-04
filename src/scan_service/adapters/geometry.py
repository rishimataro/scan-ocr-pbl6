"""Corner validation and perspective rectification (FR-002), reusing src/dewarp.py without modifying it.

Convention: `corners` are 4 points [x, y] in ORIGINAL image pixels, ordered TL, TR, BR, BL.
`rotation` (0/90/180/270, clockwise) is applied after rectification.
"""
from __future__ import annotations

import numpy as np

ROTATIONS = (0, 90, 180, 270)


class GeometryError(ValueError):
    pass


def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def validate_corners(corners, width: int, height: int) -> list:
    if corners is None:
        return None
    if len(corners) != 4 or any(len(p) != 2 for p in corners):
        raise GeometryError('Cần đúng 4 góc [x, y].')
    pts = [(float(x), float(y)) for x, y in corners]
    if any(not (np.isfinite(x) and np.isfinite(y)) for x, y in pts):
        raise GeometryError('Tọa độ góc không hợp lệ.')
    if any(not (0 <= x <= width - 1 and 0 <= y <= height - 1) for x, y in pts):
        raise GeometryError('Góc nằm ngoài ảnh.')
    turns = [_cross(pts[i], pts[(i + 1) % 4], pts[(i + 2) % 4]) for i in range(4)]
    # image y grows downwards, so TL->TR->BR->BL is clockwise on screen = positive cross products
    if not all(t > 0 for t in turns):
        raise GeometryError('4 góc phải tạo tứ giác lồi theo thứ tự TL-TR-BR-BL.')
    tl, tr, br, bl = pts
    if not (tl[0] < tr[0] and bl[0] < br[0] and tl[1] < bl[1] and tr[1] < br[1]):
        raise GeometryError('Thứ tự góc phải là TL-TR-BR-BL.')
    area = 0.5 * abs(sum(pts[i][0] * pts[(i + 1) % 4][1] - pts[(i + 1) % 4][0] * pts[i][1] for i in range(4)))
    if area < 0.05 * width * height:
        raise GeometryError('Vùng chọn quá nhỏ (< 5% ảnh).')
    return [[round(x, 2), round(y, 2)] for x, y in pts]


def validate_prepare(rotation, corners, width, height) -> dict:
    if rotation not in ROTATIONS:
        raise GeometryError('rotation phải là 0, 90, 180 hoặc 270.')
    return {'rotation': int(rotation), 'corners': validate_corners(corners, width, height)}


def _rotation_matrix(rotation, w, h):
    """3x3 matrix mapping (x, y) in a w*h image to the image rotated clockwise by `rotation`."""
    if rotation == 0:
        return np.eye(3)
    if rotation == 90:
        return np.array([[0, -1, h - 1], [1, 0, 0], [0, 0, 1]], float)
    if rotation == 180:
        return np.array([[-1, 0, w - 1], [0, -1, h - 1], [0, 0, 1]], float)
    return np.array([[0, 1, 0], [-1, 0, w - 1], [0, 0, 1]], float)


def rectify(img_bgr: np.ndarray, corners=None, rotation=0, auto=True):
    """Return (image, H_source_to_canonical, info). Never mutates the input."""
    import cv2
    from dewarp import find_page_quad
    h, w = img_bgr.shape[:2]
    info = {'corners_source': 'none'}
    quad = None
    if corners is not None:
        quad = np.float32(corners)
        info['corners_source'] = 'user'
    elif auto:
        found = find_page_quad(img_bgr)
        if found is not None:
            quad = np.float32(found)
            info['corners_source'] = 'auto'
    if quad is not None:
        tl, tr, br, bl = quad
        out_w = max(2, int(round(max(np.linalg.norm(tr - tl), np.linalg.norm(br - bl)))))
        out_h = max(2, int(round(max(np.linalg.norm(bl - tl), np.linalg.norm(br - tr)))))
        H = cv2.getPerspectiveTransform(quad, np.float32([[0, 0], [out_w - 1, 0], [out_w - 1, out_h - 1], [0, out_h - 1]]))
        image = cv2.warpPerspective(img_bgr, H, (out_w, out_h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        H = H.astype(float)
    else:
        image, H = img_bgr.copy(), np.eye(3)
    if rotation:
        R = _rotation_matrix(rotation, image.shape[1], image.shape[0])
        code = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}[rotation]
        image = cv2.rotate(image, code)
        H = R @ H
    info['rotation'] = int(rotation)
    info['quad'] = None if quad is None else quad.round(2).tolist()
    return np.ascontiguousarray(image), H / H[2, 2], info
