// In-app timing log for SC-005 (edge detection per preview frame) and SC-006 (shutter -> cropped image on screen).
// Read by mobile/integration_test/crop_latency_test.dart on a real device; never sent to the server.
class LatencyLog {
  LatencyLog._();
  static final instance = LatencyLog._();

  final edgeFrameMs = <int>[];
  final cropShownMs = <int>[];

  void clear() {
    edgeFrameMs.clear();
    cropShownMs.clear();
  }

  static int percentile(List<int> values, double p) {
    if (values.isEmpty) return -1;
    final sorted = [...values]..sort();
    final index = ((p / 100) * (sorted.length - 1)).round();
    return sorted[index];
  }
}
