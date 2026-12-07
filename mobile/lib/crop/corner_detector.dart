// FR-002 / T043: page corner detection on the device with opencv_dart (Apache-2.0).
// Port of `find_page_quad` in src/dewarp.py (do not change one without the other): downscale to `workSide`,
// Gaussian blur, two masks (dilated Canny edges; Otsu threshold + closing), the 5 largest external contours, convex
// hull, approxPolyDP with eps 2/3/5 % of the perimeter, keep the largest 4-point polygon with 20 % < area < 98 %.
// Returns null when no page is found (US2-AS2: the app then uses the whole image and asks for manual corners).
import 'dart:typed_data';

import 'package:opencv_dart/opencv_dart.dart' as cv;

import 'outline.dart';
import 'quad.dart';

class CornerDetector {
  const CornerDetector({this.workSide = 800, this.minArea = 0.2});

  /// Long side of the working image (src/dewarp.py uses 800). Live preview frames may use less (SC-005).
  final int workSide;
  final double minArea;

  /// Encoded JPEG/PNG -> corners in the original image's pixels, or null.
  Quad? detectEncoded(Uint8List bytes) {
    final color = cv.imdecode(bytes, cv.IMREAD_COLOR);
    try {
      if (color.isEmpty) return null;
      return _detect(color, isGray: false);
    } finally {
      color.dispose();
    }
  }

  /// 8-bit luminance plane (e.g. the Y plane of a YUV420 camera frame) -> corners in that plane's pixels, or null.
  Quad? detectGray(Uint8List luma, int width, int height, {int? rowStride}) {
    final stride = rowStride ?? width;
    final Uint8List packed;
    if (stride == width) {
      packed = Uint8List.sublistView(luma, 0, width * height);
    } else {
      packed = Uint8List(width * height);
      for (var y = 0; y < height; y++) {
        packed.setRange(y * width, (y + 1) * width, luma, y * stride);
      }
    }
    final gray = cv.Mat.fromList(height, width, cv.MatType.CV_8UC1, packed);
    try {
      return _detect(gray, isGray: true);
    } finally {
      gray.dispose();
    }
  }

  Quad? _detect(cv.Mat img, {required bool isGray}) {
    final h = img.rows, w = img.cols;
    var s = workSide / (h > w ? h : w);
    final disposables = <cv.Mat>[];
    cv.Mat track(cv.Mat m) {
      disposables.add(m);
      return m;
    }

    try {
      final small = s < 1 ? track(cv.resize(img, (0, 0), fx: s, fy: s, interpolation: cv.INTER_AREA)) : img;
      if (s > 1) s = 1;
      final grayRaw = isGray ? small : track(cv.cvtColor(small, cv.COLOR_BGR2GRAY));
      final gray = track(cv.gaussianBlur(grayRaw, (5, 5), 0));
      final area = gray.rows * gray.cols;
      // Python's cv2 uses morphologyDefaultBorderValue (DBL_MAX) at the border; dartcv defaults to 0, which would
      // erode the image edge during closing and invent a full-frame "page".
      final edges = track(cv.dilate(track(cv.canny(gray, 50, 150)),
          track(cv.getStructuringElement(cv.MORPH_RECT, (5, 5))), borderValue: cv.Scalar.max));
      final (_, otsu) = cv.threshold(gray, 0, 255, cv.THRESH_BINARY + cv.THRESH_OTSU);
      track(otsu);
      final closed = track(cv.morphologyEx(otsu, cv.MORPH_CLOSE,
          track(cv.getStructuringElement(cv.MORPH_RECT, (15, 15))), borderValue: cv.Scalar.max));
      (double, List<Pt>)? best;
      for (final mask in [edges, closed]) {
        final (contours, hierarchy) = cv.findContours(mask, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE);
        final sorted = [for (var i = 0; i < contours.length; i++) contours[i]]
          ..sort((a, b) => cv.contourArea(b).compareTo(cv.contourArea(a)));
        for (final c in sorted.take(5)) {
          final hullMat = cv.convexHull(c);
          final hull = cv.VecPoint.fromMat(hullMat);
          final peri = cv.arcLength(hull, true);
          for (final eps in const [0.02, 0.03, 0.05]) {
            final ap = cv.approxPolyDP(hull, eps * peri, true);
            if (ap.length == 4) {
              final a = cv.contourArea(ap);
              if (a > minArea * area && a < 0.98 * area && (best == null || a > best.$1)) {
                best = (a, [for (final p in ap) Pt(p.x / s, p.y / s)]);
              }
              ap.dispose();
              break;
            }
            ap.dispose();
          }
          hull.dispose();
          hullMat.dispose();
        }
        contours.dispose();
        hierarchy.dispose();
      }
      return best == null ? null : Quad.ordered(best.$2);
    } finally {
      for (final m in disposables) {
        if (!identical(m, img)) m.dispose();
      }
    }
  }
}

/// Perspective-rectify an encoded image to the quad (on-device preview of the crop, SC-006). Returns JPEG bytes.
Uint8List rectifyEncoded(Uint8List bytes, Quad quad, {int jpegQuality = 92}) {
  final src = cv.imdecode(bytes, cv.IMREAD_COLOR);
  final (w, h) = quad.rectifiedSize;
  final from = cv.VecPoint2f.fromList([for (final p in quad.points) cv.Point2f(p.x, p.y)]);
  final to = cv.VecPoint2f.fromList([
    cv.Point2f(0, 0),
    cv.Point2f(w - 1.0, 0),
    cv.Point2f(w - 1.0, h - 1.0),
    cv.Point2f(0, h - 1.0),
  ]);
  final m = cv.getPerspectiveTransform2f(from, to);
  final out = cv.warpPerspective(src, m, (w, h), flags: cv.INTER_CUBIC, borderMode: cv.BORDER_REPLICATE);
  try {
    final (ok, encoded) = cv.imencode('.jpg', out, params: cv.VecI32.fromList([cv.IMWRITE_JPEG_QUALITY, jpegQuality]));
    if (!ok) throw StateError('JPEG encode failed');
    return encoded;
  } finally {
    for (final d in [src, m, out]) {
      d.dispose();
    }
    from.dispose();
    to.dispose();
  }
}

/// T099: cut an encoded image along a curved outline (Coons patch, as coons_warp on the server). Straight outlines
/// use [rectifyEncoded]. The preview is limited to [maxSide] pixels; the server cuts the full photo. Returns JPEG.
Uint8List rectifyOutlineEncoded(Uint8List bytes, Outline outline, {int maxSide = 1600, int jpegQuality = 92}) {
  final src = cv.imdecode(bytes, cv.IMREAD_COLOR);
  final width = src.cols, height = src.rows;
  if (outline.isStraight) {
    src.dispose();
    return rectifyEncoded(bytes, outline.corners, jpegQuality: jpegQuality);
  }
  final (fullW, fullH) = outline.outputSize(width, height);
  final f = [1.0, maxSide / fullW, maxSide / fullH].reduce((a, b) => a < b ? a : b);
  final w = (fullW * f).round().clamp(2, 1 << 15), h = (fullH * f).round().clamp(2, 1 << 15);
  final maps = coonsMaps(outline.edgesPts(width, height), w, h);
  final mapX = cv.Mat.fromList(h, w, cv.MatType.CV_32FC1, maps.x);
  final mapY = cv.Mat.fromList(h, w, cv.MatType.CV_32FC1, maps.y);
  final out = cv.remap(src, mapX, mapY, cv.INTER_LINEAR, borderMode: cv.BORDER_REPLICATE);
  try {
    final (ok, encoded) = cv.imencode('.jpg', out, params: cv.VecI32.fromList([cv.IMWRITE_JPEG_QUALITY, jpegQuality]));
    if (!ok) throw StateError('JPEG encode failed');
    return encoded;
  } finally {
    for (final d in [src, mapX, mapY, out]) {
      d.dispose();
    }
  }
}
