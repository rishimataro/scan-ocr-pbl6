// T099: page outline shaped by the user with points along each edge (curled paper), not only 4 corners.
// Convention matches the server (validate_outline in src/scan_service/adapters/geometry.py and coons_warp in
// src/scan_service/adapters/dewarp.py): 4 edges top tl->tr, right tr->br, bottom br->bl, left bl->tl, 2..33 points
// each, in ORIGINAL image pixels, every edge starting at its corner and ending at the next one.
// Each edge is a quadratic curve through its two corners and one handle in the middle of the edge (pure Dart).
import 'dart:math' as math;
import 'dart:typed_data';

import 'quad.dart';

class Outline {
  /// [bends]: for each edge, the offset of its middle handle from the straight midpoint (zero = straight edge).
  Outline(this.corners, List<Pt> bends) : bends = List.unmodifiable(bends) {
    if (bends.length != 4) throw ArgumentError('Outline needs 4 bends');
  }

  factory Outline.straight(Quad corners) => Outline(corners, const [Pt(0, 0), Pt(0, 0), Pt(0, 0), Pt(0, 0)]);

  /// Points sent per edge (the server accepts 2..33).
  static const samples = 9;

  final Quad corners;
  final List<Pt> bends;

  Pt _start(int edge) => corners.points[edge];
  Pt _end(int edge) => corners.points[(edge + 1) % 4];
  Pt _midpoint(int edge) => (_start(edge) + _end(edge)).scale(0.5);

  /// Where the middle handle of [edge] is drawn.
  Pt mid(int edge) => _midpoint(edge) + bends[edge];

  bool get isStraight => bends.every((b) => b.x.abs() < 0.5 && b.y.abs() < 0.5);

  Outline withCorner(int index, Pt p) => Outline(corners.withPoint(index, p), bends);
  Outline withMid(int edge, Pt p) =>
      Outline(corners, [for (var i = 0; i < 4; i++) i == edge ? p - _midpoint(edge) : bends[i]]);
  Outline scale(double s) => Outline(corners.scale(s), [for (final b in bends) b.scale(s)]);

  /// [samples] points along [edge], through its middle handle, clamped inside a width x height image.
  List<Pt> edge(int edge, int width, int height) {
    final a = _start(edge), b = _end(edge);
    final c = mid(edge).scale(2) - (a + b).scale(0.5);             // control point: the curve passes mid at t = 0.5
    Pt clamp(Pt p) => Pt(p.x.clamp(0, width - 1.0).toDouble(), p.y.clamp(0, height - 1.0).toDouble());
    return [
      for (var k = 0; k < samples; k++)
        if (k == 0)
          a
        else if (k == samples - 1)
          b
        else
          clamp(_bezier(a, c, b, k / (samples - 1))),
    ];
  }

  List<List<Pt>> edgesPts(int width, int height) => [for (var i = 0; i < 4; i++) edge(i, width, height)];

  /// The `outline` field of operation 5.
  List<List<List<double>>> toJson(int width, int height) =>
      [for (final e in edgesPts(width, height)) [for (final p in e) p.toJson()]];

  /// Size of the page cut along the outline: the longer arc length of opposite edges, as coons_warp on the server.
  (int, int) outputSize(int width, int height) {
    final e = edgesPts(width, height);
    final w = math.max(_length(e[0]), _length(e[2])).round() + 1;
    final h = math.max(_length(e[1]), _length(e[3])).round() + 1;
    return (math.max(2, w), math.max(2, h));
  }

  /// The quad rule first (validate_corners), then the handles and the curved edges.
  String? validate(int width, int height) {
    final quadError = corners.validate(width, height);
    if (quadError != null) return quadError;
    for (var i = 0; i < 4; i++) {
      final m = mid(i);
      if (m.x < 0 || m.y < 0 || m.x > width - 1 || m.y > height - 1) return 'Điểm giữa cạnh nằm ngoài ảnh.';
    }
    final ring = [for (final e in edgesPts(width, height)) ...e.take(e.length - 1)];
    if (_selfIntersects(ring) || polygonArea(ring) <= 0) return 'Các cạnh cắt nhau; hãy kéo điểm giữa cạnh về gần mép.';
    return null;
  }
}

Pt _bezier(Pt a, Pt c, Pt b, double t) {
  final u = 1 - t;
  return a.scale(u * u) + c.scale(2 * u * t) + b.scale(t * t);
}

double _length(List<Pt> curve) {
  var s = 0.0;
  for (var i = 1; i < curve.length; i++) {
    s += curve[i].distanceTo(curve[i - 1]);
  }
  return s;
}

bool _segmentsCross(Pt p1, Pt p2, Pt q1, Pt q2) {
  double cross(Pt o, Pt a, Pt b) => (a.x - o.x) * (b.y - o.y) - (a.y - o.y) * (b.x - o.x);
  final d1 = cross(q1, q2, p1), d2 = cross(q1, q2, p2), d3 = cross(p1, p2, q1), d4 = cross(p1, p2, q2);
  return ((d1 > 0 && d2 < 0) || (d1 < 0 && d2 > 0)) && ((d3 > 0 && d4 < 0) || (d3 < 0 && d4 > 0));
}

bool _selfIntersects(List<Pt> ring) {
  final n = ring.length;
  for (var i = 0; i < n; i++) {
    for (var j = i + 2; j < n; j++) {
      if (i == 0 && j == n - 1) continue;                          // neighbours through the closing segment
      if (_segmentsCross(ring[i], ring[(i + 1) % n], ring[j], ring[(j + 1) % n])) return true;
    }
  }
  return false;
}

/// [count] points evenly spaced along the polyline by arc length (_resample on the server).
List<Pt> resample(List<Pt> curve, int count) {
  final seg = <double>[0];
  for (var i = 1; i < curve.length; i++) {
    seg.add(seg.last + curve[i].distanceTo(curve[i - 1]));
  }
  final total = math.max(seg.last, 1e-9);
  final out = <Pt>[];
  var k = 0;
  for (var j = 0; j < count; j++) {
    final s = count == 1 ? 0.0 : total * j / (count - 1);
    while (k < curve.length - 2 && seg[k + 1] < s) {
      k++;
    }
    final span = seg[k + 1] - seg[k];
    final t = span <= 0 ? 0.0 : ((s - seg[k]) / span).clamp(0.0, 1.0);
    out.add(curve[k] + (curve[k + 1] - curve[k]).scale(t));
  }
  return out;
}

/// Coons patch maps (coons_warp on the server): for each output pixel (row-major, outW x outH), the source x and y.
({Float32List x, Float32List y}) coonsMaps(List<List<Pt>> edges, int outW, int outH) {
  final top = edges[0], right = edges[1];
  final bottom = edges[2].reversed.toList(), left = edges[3].reversed.toList();   // bl->br, tl->bl
  final t = resample(top, outW), b = resample(bottom, outW);
  final l = resample(left, outH), r = resample(right, outH);
  final p00 = top.first, p10 = top.last, p01 = bottom.first, p11 = bottom.last;
  final mx = Float32List(outW * outH), my = Float32List(outW * outH);
  for (var row = 0; row < outH; row++) {
    final v = outH == 1 ? 0.0 : row / (outH - 1);
    for (var col = 0; col < outW; col++) {
      final u = outW == 1 ? 0.0 : col / (outW - 1);
      final i = row * outW + col;
      mx[i] = (1 - v) * t[col].x + v * b[col].x + (1 - u) * l[row].x + u * r[row].x -
          ((1 - u) * (1 - v) * p00.x + u * (1 - v) * p10.x + (1 - u) * v * p01.x + u * v * p11.x);
      my[i] = (1 - v) * t[col].y + v * b[col].y + (1 - u) * l[row].y + u * r[row].y -
          ((1 - u) * (1 - v) * p00.y + u * (1 - v) * p10.y + (1 - u) * v * p01.y + u * v * p11.y);
    }
  }
  return (x: mx, y: my);
}
