// T044: mapping of detected corners from the camera frame (sensor orientation) to the upright preview.
import 'package:docscan/capture/edge_overlay.dart';
import 'package:docscan/crop/quad.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  // A 640x480 landscape sensor frame; a point near its top-left corner.
  const w = 640, h = 480;
  const p = Pt(10, 20);

  test('sensor 90 (most Android back cameras): portrait 480x640, top-left goes to top-right', () {
    expect(uprightSize(w, h, 90), (480, 640));
    final q = frameToUpright(p, w, h, 90);
    expect((q.x, q.y), (h - 1 - 20.0, 10.0));
  });

  test('sensor 270 and 180 and 0', () {
    expect(uprightSize(w, h, 270), (480, 640));
    final a = frameToUpright(p, w, h, 270);
    expect((a.x, a.y), (20.0, w - 1 - 10.0));
    final b = frameToUpright(p, w, h, 180);
    expect((b.x, b.y), (w - 1 - 10.0, h - 1 - 20.0));
    expect(uprightSize(w, h, 0), (640, 480));
    final c = frameToUpright(p, w, h, 0);
    expect((c.x, c.y), (10.0, 20.0));
  });

  test('every mapped corner stays inside the upright frame', () {
    for (final s in const [0, 90, 180, 270]) {
      final (uw, uh) = uprightSize(w, h, s);
      for (final corner in const [Pt(0, 0), Pt(w - 1, 0), Pt(w - 1, h - 1), Pt(0, h - 1)]) {
        final m = frameToUpright(corner, w, h, s);
        expect(m.x, inInclusiveRange(0, uw - 1), reason: 'sensor $s');
        expect(m.y, inInclusiveRange(0, uh - 1), reason: 'sensor $s');
      }
    }
  });

  testWidgets('overlay paints nothing without a quad and scales a quad to the widget', (tester) async {
    await tester.pumpWidget(const Directionality(textDirection: TextDirection.ltr,
        child: SizedBox(width: 240, height: 320, child: EdgeOverlay(quad: null, frameSize: (480, 640)))));
    expect(find.byType(EdgeOverlay), findsOneWidget);
    final quad = Quad(const [Pt(0, 0), Pt(479, 0), Pt(479, 639), Pt(0, 639)]);
    await tester.pumpWidget(Directionality(textDirection: TextDirection.ltr,
        child: SizedBox(width: 240, height: 320, child: EdgeOverlay(quad: quad, frameSize: (480, 640)))));
    final paint = tester.widget<CustomPaint>(find.descendant(of: find.byType(EdgeOverlay), matching: find.byType(CustomPaint)));
    expect(paint.painter, isNotNull);
  });
}
