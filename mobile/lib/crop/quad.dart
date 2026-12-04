// Page quadrilateral geometry shared by the detector, the overlay and the crop editor (pure Dart, no plugins).
// Convention matches the server (src/scan_service/adapters/geometry.py): 4 points in ORIGINAL image pixels,
// ordered TL, TR, BR, BL.
import 'dart:math' as math;

class Pt {
  const Pt(this.x, this.y);
  final double x;
  final double y;

  Pt operator +(Pt o) => Pt(x + o.x, y + o.y);
  Pt operator -(Pt o) => Pt(x - o.x, y - o.y);
  Pt scale(double sx, [double? sy]) => Pt(x * sx, y * (sy ?? sx));
  double distanceTo(Pt o) => math.sqrt((x - o.x) * (x - o.x) + (y - o.y) * (y - o.y));

  List<double> toJson() => [x, y];

  @override
  String toString() => 'Pt(${x.toStringAsFixed(1)}, ${y.toStringAsFixed(1)})';
}

double _cross(Pt o, Pt a, Pt b) => (a.x - o.x) * (b.y - o.y) - (a.y - o.y) * (b.x - o.x);

/// Signed shoelace area (positive for TL-TR-BR-BL in image coordinates, where y grows downwards).
double polygonArea(List<Pt> p) {
  var s = 0.0;
  for (var i = 0; i < p.length; i++) {
    final a = p[i], b = p[(i + 1) % p.length];
    s += a.x * b.y - b.x * a.y;
  }
  return s / 2;
}

class Quad {
  Quad(List<Pt> points) : points = List.unmodifiable(points) {
    if (points.length != 4) throw ArgumentError('Quad needs 4 points');
  }

  /// Same rule as `_order` in src/dewarp.py: TL = min(x+y), TR = min(y-x), BR = max(x+y), BL = max(y-x).
  factory Quad.ordered(List<Pt> pts) {
    Pt pick(double Function(Pt) key, bool max) =>
        pts.reduce((a, b) => (max ? key(b) > key(a) : key(b) < key(a)) ? b : a);
    double sum(Pt p) => p.x + p.y;
    double diff(Pt p) => p.y - p.x;
    return Quad([pick(sum, false), pick(diff, false), pick(sum, true), pick(diff, true)]);
  }

  factory Quad.full(int width, int height) => Quad([
        const Pt(0, 0),
        Pt(width - 1.0, 0),
        Pt(width - 1.0, height - 1.0),
        Pt(0, height - 1.0),
      ]);

  final List<Pt> points;
  Pt get tl => points[0];
  Pt get tr => points[1];
  Pt get br => points[2];
  Pt get bl => points[3];

  double get area => polygonArea(points).abs();

  Quad scale(double sx, [double? sy]) => Quad([for (final p in points) p.scale(sx, sy)]);
  Quad withPoint(int index, Pt p) => Quad([for (var i = 0; i < 4; i++) i == index ? p : points[i]]);

  /// Output size of the rectified page: same as rectify() on the server and dewarp_corners().
  (int, int) get rectifiedSize {
    final w = math.max(tr.distanceTo(tl), br.distanceTo(bl)).round();
    final h = math.max(bl.distanceTo(tl), br.distanceTo(tr)).round();
    return (math.max(2, w), math.max(2, h));
  }

  /// Server rule (validate_corners): convex, TL-TR-BR-BL, inside the image, at least 5% of the image area.
  String? validate(int width, int height) {
    for (final p in points) {
      if (!p.x.isFinite || !p.y.isFinite) return 'Tọa độ góc không hợp lệ.';
      if (p.x < 0 || p.y < 0 || p.x > width - 1 || p.y > height - 1) return 'Góc nằm ngoài ảnh.';
    }
    for (var i = 0; i < 4; i++) {
      if (_cross(points[i], points[(i + 1) % 4], points[(i + 2) % 4]) <= 0) {
        return '4 góc phải tạo tứ giác lồi theo thứ tự TL-TR-BR-BL.';
      }
    }
    if (!(tl.x < tr.x && bl.x < br.x && tl.y < bl.y && tr.y < br.y)) return 'Thứ tự góc phải là TL-TR-BR-BL.';
    if (area < 0.05 * width * height) return 'Vùng chọn quá nhỏ (< 5% ảnh).';
    return null;
  }

  List<List<double>> toJson() => [for (final p in points) p.toJson()];

  @override
  String toString() => 'Quad($points)';
}

/// Intersection-over-union of two convex quads (Sutherland-Hodgman clipping). Used for parity and for SC-003
/// once annotated photos exist.
double quadIoU(Quad a, Quad b) {
  List<Pt> ccw(List<Pt> p) => polygonArea(p) >= 0 ? p : p.reversed.toList();
  final subject = ccw(a.points);
  final clip = ccw(b.points);
  var output = List<Pt>.of(subject);
  for (var i = 0; i < clip.length && output.isNotEmpty; i++) {
    final c1 = clip[i], c2 = clip[(i + 1) % clip.length];
    bool inside(Pt p) => _cross(c1, c2, p) >= 0;
    Pt cut(Pt p, Pt q) {
      final a1 = _cross(c1, c2, p), a2 = _cross(c1, c2, q);
      final t = a1 / (a1 - a2);
      return Pt(p.x + (q.x - p.x) * t, p.y + (q.y - p.y) * t);
    }

    final input = output;
    output = [];
    for (var j = 0; j < input.length; j++) {
      final cur = input[j], prev = input[(j + input.length - 1) % input.length];
      if (inside(cur)) {
        if (!inside(prev)) output.add(cut(prev, cur));
        output.add(cur);
      } else if (inside(prev)) {
        output.add(cut(prev, cur));
      }
    }
  }
  final inter = output.length < 3 ? 0.0 : polygonArea(output).abs();
  final union = a.area + b.area - inter;
  return union <= 0 ? 0 : inter / union;
}
