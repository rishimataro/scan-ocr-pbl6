// After a capture or a gallery pick: find the page, rectify a preview, and fix the pixels that get uploaded.
// Everything runs in a background isolate so the UI never blocks (SC-006: cropped image within 1 s of the shutter).
//
// Why re-encode the upload: phone JPEGs often carry an EXIF rotation. OpenCV applies it when decoding, the server
// (PIL in src/scan_service/pipeline.py) does not. Re-encoding the decoded pixels (no EXIF) guarantees that the corners
// sent to operation 5 refer to exactly the pixels the server reads.
import 'dart:isolate';
import 'dart:typed_data';

import 'package:opencv_dart/opencv_dart.dart' as cv;

import 'corner_detector.dart';
import 'outline.dart';
import 'quad.dart';

class CaptureDraft {
  CaptureDraft({required this.upload, required this.mime, required this.width, required this.height, this.detected,
      this.preview, required this.elapsedMs});

  /// Bytes to upload (upright pixels, no EXIF), JPEG q95 or PNG.
  final Uint8List upload;
  final String mime;
  final int width;
  final int height;

  /// Corners found on the device, or null (US2-AS2: the user places them by hand).
  final Quad? detected;

  /// Rectified preview (JPEG) when a page was found.
  final Uint8List? preview;

  /// Time spent in this step (decode + detect + rectify), for the SC-006 log.
  final int elapsedMs;
}

CaptureDraft _prepare((Uint8List, String) input) {
  final watch = Stopwatch()..start();
  final (bytes, mime) = input;
  final img = cv.imdecode(bytes, cv.IMREAD_COLOR);
  if (img.isEmpty) {
    img.dispose();
    throw const FormatException('Không đọc được ảnh.');
  }
  final png = mime == 'image/png';
  final (ok, upload) = cv.imencode(png ? '.png' : '.jpg', img,
      params: png ? null : cv.VecI32.fromList([cv.IMWRITE_JPEG_QUALITY, 95]));
  final width = img.cols, height = img.rows;
  img.dispose();
  if (!ok) throw StateError('encode failed');
  final quad = const CornerDetector().detectEncoded(upload);
  final preview = quad == null ? null : rectifyEncoded(upload, quad);
  return CaptureDraft(upload: upload, mime: png ? 'image/png' : 'image/jpeg', width: width, height: height,
      detected: quad, preview: preview, elapsedMs: watch.elapsedMilliseconds);
}

Future<CaptureDraft> prepareCapture(Uint8List bytes, String mime) => Isolate.run(() => _prepare((bytes, mime)));

Future<Uint8List> rectifyInBackground(Uint8List bytes, Outline outline) =>
    Isolate.run(() => rectifyOutlineEncoded(bytes, outline));
