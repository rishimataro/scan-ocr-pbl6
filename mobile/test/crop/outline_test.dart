// T099: the page outline the user shapes with points along each edge (not only 4 corners). Same convention as the
// server (validate_outline in src/scan_service/adapters/geometry.py): 4 edges top tl->tr, right tr->br,
// bottom br->bl, left bl->tl, 2..33 points each, in ORIGINAL image pixels, ends shared with the corners.
import 'package:docscan/crop/outline.dart';
import 'package:docscan/crop/quad.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  final quad = Quad(const [Pt(40, 50), Pt(360, 40), Pt(370, 560), Pt(30, 570)]);

  test('a fresh outline is the quad: straight edges, mids on the edge midpoints', () {
    final o = Outline.straight(quad);
    expect(o.isStraight, isTrue);
    expect(o.mid(0).x, closeTo(200, 1e-9));
    expect(o.mid(0).y, closeTo(45, 1e-9));
    final json = o.toJson(400, 600);
    expect(json, hasLength(4));
    for (var i = 0; i < 4; i++) {
      expect(json[i], hasLength(Outline.samples));
      expect(json[i].first, quad.points[i].toJson(), reason: 'edge $i starts at corner $i');
      expect(json[i].last, quad.points[(i + 1) % 4].toJson(), reason: 'edge $i ends at the next corner');
    }
  });

  test('moving a mid handle bends that edge through the handle, the others stay straight', () {
    final o = Outline.straight(quad).withMid(0, const Pt(200, 15));
    expect(o.isStraight, isFalse);
    final top = o.edge(0, 400, 600);
    final middle = top[top.length ~/ 2];
    expect(middle.x, closeTo(200, 0.5));
    expect(middle.y, closeTo(15, 0.5), reason: 'the curve passes through the handle');
    final right = o.edge(1, 400, 600);
    expect(right[right.length ~/ 2].x, closeTo(365, 0.5), reason: 'the right edge is still straight');
  });

  test('moving a corner keeps the bend of its edges', () {
    final bent = Outline.straight(quad).withMid(0, const Pt(200, 15));
    final moved = bent.withCorner(0, const Pt(60, 70));
    expect(moved.corners.tl.x, 60);
    expect(moved.mid(0).y - (70 + 40) / 2, closeTo(15 - 45, 1e-9), reason: 'same offset from the straight midpoint');
  });

  test('sampled points stay inside the image', () {
    final o = Outline.straight(Quad(const [Pt(0, 0), Pt(399, 0), Pt(399, 599), Pt(0, 599)])).withMid(0, const Pt(200, 0));
    for (final e in o.toJson(400, 600)) {
      for (final p in e) {
        expect(p[0], inInclusiveRange(0, 399));
        expect(p[1], inInclusiveRange(0, 599));
      }
    }
  });

  test('validate: quad rule first, then a handle outside the image or an edge crossing the page', () {
    expect(Outline.straight(quad).validate(400, 600), isNull);
    expect(Outline.straight(quad).withMid(0, const Pt(200, -30)).validate(400, 600), isNotNull);
    expect(Outline.straight(quad).withMid(0, const Pt(200, 590)).validate(400, 600), isNotNull,
        reason: 'the top edge bent past the bottom edge');
    expect(Outline.straight(quad.withPoint(0, const Pt(390, 590))).validate(400, 600), isNotNull);
  });

  test('Coons maps: a straight rectangle maps the output grid onto the rectangle', () {
    final o = Outline.straight(Quad(const [Pt(10, 20), Pt(110, 20), Pt(110, 220), Pt(10, 220)]));
    final (w, h) = o.outputSize(400, 600);
    expect((w, h), (101, 201));
    final maps = coonsMaps(o.edgesPts(400, 600), w, h);
    expect(maps.x, hasLength(w * h));
    expect(maps.x[0], closeTo(10, 1e-3));
    expect(maps.y[0], closeTo(20, 1e-3));
    final last = w * h - 1;
    expect(maps.x[last], closeTo(110, 1e-3));
    expect(maps.y[last], closeTo(220, 1e-3));
    expect(maps.x[50], closeTo(60, 1e-3), reason: 'middle of the top row');
  });

  test('Coons maps follow a bent top edge', () {
    final o = Outline.straight(Quad(const [Pt(10, 40), Pt(110, 40), Pt(110, 240), Pt(10, 240)]))
        .withMid(0, const Pt(60, 20));
    final (w, h) = o.outputSize(400, 600);
    final maps = coonsMaps(o.edgesPts(400, 600), w, h);
    expect(maps.y[w ~/ 2], closeTo(20, 1.0), reason: 'the top row of the output runs along the curve');
  });
}
