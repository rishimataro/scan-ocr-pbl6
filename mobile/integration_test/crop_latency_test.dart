// T042: SC-005 / SC-006 timings on a REAL phone (quickstart V9). Not runnable on a desktop test host: it needs the
// device camera pointed at a sheet of paper.
//
//   flutter test integration_test/crop_latency_test.dart -d <android-device-id>
//
// What is measured (LatencyLog):
// - edgeFrameMs: time the background isolate spends detecting the page in one preview frame (long side 480 px).
//   This is the dominant part of the outline update delay; it excludes the camera pipeline and one UI frame (~16 ms).
// - cropShownMs: shutter tap -> cropped preview ready (takePicture + decode + detect + rectify), just before the
//   crop screen is pushed.
// Results are printed and reported as test data so they can be copied into outputs/f03/ as evidence.
import 'package:docscan/capture/live_capture_screen.dart';
import 'package:docscan/crop/latency.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';

void main() {
  final binding = IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('live outline and crop latency on device', (tester) async {
    LatencyLog.instance.clear();
    await tester.pumpWidget(const MaterialApp(home: LiveCaptureScreen(pageNumber: 1)));
    // Point the phone at a page for ~10 s (the outline should follow it).
    final end = DateTime.now().add(const Duration(seconds: 10));
    while (DateTime.now().isBefore(end)) {
      await tester.pump(const Duration(milliseconds: 100));
    }
    final frames = List<int>.of(LatencyLog.instance.edgeFrameMs);
    expect(frames, isNotEmpty, reason: 'no preview frame was analysed: camera permission or device issue');

    await tester.tap(find.byKey(const Key('shutter')));
    final shotEnd = DateTime.now().add(const Duration(seconds: 15));
    while (LatencyLog.instance.cropShownMs.isEmpty && DateTime.now().isBefore(shotEnd)) {
      await tester.pump(const Duration(milliseconds: 50));
    }
    final crops = List<int>.of(LatencyLog.instance.cropShownMs);
    expect(crops, isNotEmpty, reason: 'no cropped image within 15 s');

    final data = {
      'edge_frames': frames.length,
      'edge_ms_p50': LatencyLog.percentile(frames, 50),
      'edge_ms_p95': LatencyLog.percentile(frames, 95),
      'crop_shown_ms': crops.first,
      'targets': {'SC-005_ms': 100, 'SC-006_ms': 1000},
    };
    binding.reportData = data;
    debugPrint('F03_LATENCY $data');
    expect(LatencyLog.percentile(frames, 95), lessThanOrEqualTo(100), reason: 'SC-005');
    expect(crops.first, lessThanOrEqualTo(1000), reason: 'SC-006');
  });
}
