// T039: corner detection (FR-002, US2-AS2) and the IoU helper for SC-003.
// Fixtures come from scripts/make_crop_fixtures.py, which also records what src/dewarp.py:find_page_quad returns, so
// this test checks the Dart port against the Python reference. Synthetic images: not a crop-accuracy claim.
//
// The OpenCV tests need the native dartcv library. On a phone it is built with the app; on a desktop test host set
// DARTCV_LIB_PATH to a built dartcv.dll/.so (see mobile/README.md). Without it those tests are SKIPPED with
// that reason; the pure-Dart geometry tests always run.
import 'dart:convert';
import 'dart:ffi';
import 'dart:io';
import 'dart:typed_data';

import 'package:docscan/crop/corner_detector.dart';
import 'package:docscan/crop/outline.dart';
import 'package:docscan/crop/quad.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:opencv_dart/opencv_dart.dart' as cv;

Quad? _quad(Object? json) => json == null
    ? null
    : Quad([for (final p in json as List) Pt((p as List)[0].toDouble(), p[1].toDouble())]);

String? _nativeSkipReason() {
  final path = Platform.environment['DARTCV_LIB_PATH'];
  if (path == null || path.isEmpty) return 'DARTCV_LIB_PATH chưa đặt: test OpenCV cần thư viện dartcv native';
  try {
    DynamicLibrary.open(path);
    return null;
  } catch (error) {
    return 'Không nạp được $path: $error';
  }
}

void main() {
  group('Quad geometry (pure Dart)', () {
    test('ordering follows src/dewarp.py _order', () {
      final q = Quad.ordered(const [Pt(90, 10), Pt(5, 95), Pt(100, 100), Pt(0, 0)]);
      expect(q.points.map((p) => '${p.x},${p.y}').toList(), ['0.0,0.0', '90.0,10.0', '100.0,100.0', '5.0,95.0']);
    });

    test('IoU is 1 for identical quads, 0 for disjoint, 0.5 for half overlap', () {
      final a = Quad.full(101, 101);
      expect(quadIoU(a, a), closeTo(1, 1e-9));
      final far = Quad(const [Pt(200, 200), Pt(300, 200), Pt(300, 300), Pt(200, 300)]);
      expect(quadIoU(a, far), 0);
      final half = Quad(const [Pt(0, 0), Pt(100, 0), Pt(100, 50), Pt(0, 50)]);
      expect(quadIoU(a, half), closeTo(0.5, 1e-9));
    });

    test('validate mirrors the server rules', () {
      const w = 400, h = 300;
      expect(Quad(const [Pt(20, 10), Pt(380, 30), Pt(370, 290), Pt(30, 280)]).validate(w, h), isNull);
      expect(Quad(const [Pt(-5, 0), Pt(380, 30), Pt(370, 290), Pt(30, 280)]).validate(w, h), contains('ngoài ảnh'));
      expect(Quad(const [Pt(20, 10), Pt(370, 290), Pt(380, 30), Pt(30, 280)]).validate(w, h), contains('lồi'));
      expect(Quad(const [Pt(0, 0), Pt(10, 0), Pt(10, 10), Pt(0, 10)]).validate(w, h), contains('5%'));
    });

    test('rectified size matches the server formula', () {
      final q = Quad(const [Pt(0, 0), Pt(300, 0), Pt(310, 400), Pt(0, 420)]);
      expect(q.rectifiedSize, (311, 420)); // max(300, |BR-BL| = 310.6) rounds to 311
    });
  });

  final skip = _nativeSkipReason();
  group('CornerDetector (opencv_dart)', () {
    final dir = Directory('test/fixtures/crop');
    final fixtures = jsonDecode(File('${dir.path}/fixtures.json').readAsStringSync()) as List;
    const detector = CornerDetector();

    for (final f in fixtures.cast<Map<String, dynamic>>()) {
      final name = f['name'] as String;
      test('$name: same result as src/dewarp.py', () {
        final bytes = File('${dir.path}/$name.png').readAsBytesSync();
        final found = detector.detectEncoded(bytes);
        final truth = _quad(f['truth']);
        final python = _quad(f['python']);
        if (python == null) {
          expect(found, isNull, reason: 'no page -> null (US2-AS2: use the whole image)');
          return;
        }
        expect(found, isNotNull);
        expect(found!.validate(f['width'] as int, f['height'] as int), isNull, reason: 'convex, ordered, inside');
        expect(quadIoU(found, python), greaterThan(0.98), reason: 'parity with the Python reference');
        expect(quadIoU(found, truth!), greaterThan(0.95), reason: 'close to the synthetic page');
      });
    }

    test('luminance-plane input (camera Y plane with row padding) finds the same page', () {
      final bytes = File('${dir.path}/page_dark_desk.png').readAsBytesSync();
      final fromEncoded = detector.detectEncoded(bytes)!;
      final gray = _grayPlane(bytes, stridePad: 32);
      final fromGray = detector.detectGray(gray.$1, gray.$2, gray.$3, rowStride: gray.$2 + 32);
      expect(fromGray, isNotNull);
      expect(quadIoU(fromGray!, fromEncoded), greaterThan(0.98));
    });

    test('rectifyEncoded returns a JPEG of the rectified size', () {
      final bytes = File('${dir.path}/page_tilted_wood.png').readAsBytesSync();
      final quad = detector.detectEncoded(bytes)!;
      final jpeg = rectifyEncoded(bytes, quad);
      expect(jpeg.sublist(0, 2), [0xFF, 0xD8]);
    });

    test('T099: rectifyOutlineEncoded cuts along a bent edge (Coons patch), size from the arc lengths', () {
      final bytes = File('${dir.path}/page_tilted_wood.png').readAsBytesSync();
      final quad = detector.detectEncoded(bytes)!;
      final top = (quad.tl + quad.tr).scale(0.5);
      final bent = Outline.straight(quad).withMid(0, top + const Pt(0, -10));
      final jpeg = rectifyOutlineEncoded(bytes, bent);
      expect(jpeg.sublist(0, 2), [0xFF, 0xD8]);
      final img = cv.imdecode(jpeg, cv.IMREAD_COLOR);
      final src = cv.imdecode(bytes, cv.IMREAD_COLOR);
      final (w, h) = bent.outputSize(src.cols, src.rows);
      expect((img.cols, img.rows), (w, h));
      img.dispose();
      src.dispose();
    });
  }, skip: skip);
}

/// Decode with OpenCV to a padded 8-bit plane, like a camera Y plane whose rows are longer than the width.
(Uint8List, int, int) _grayPlane(Uint8List encoded, {int stridePad = 0}) {
  final gray = cv.imdecode(encoded, cv.IMREAD_GRAYSCALE);
  final w = gray.cols, h = gray.rows, stride = w + stridePad;
  final src = gray.data;
  final out = Uint8List(stride * h);
  for (var y = 0; y < h; y++) {
    out.setRange(y * stride, y * stride + w, src, y * w);
  }
  gray.dispose();
  return (out, w, h);
}
