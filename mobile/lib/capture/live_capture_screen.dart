// US2: camera with the live page outline (T044); the shutter returns the cropped page (T045) via the crop editor.
// SC-005/SC-006 timings go to LatencyLog for the on-device integration test (T042).
import 'dart:async';

import 'package:camera/camera.dart';
import 'package:flutter/material.dart';

import '../crop/crop_editor_screen.dart';
import '../crop/crop_pipeline.dart';
import '../crop/latency.dart';
import '../crop/quad.dart';
import '../jobs/job_repository.dart';
import 'edge_overlay.dart';

class LiveCaptureScreen extends StatefulWidget {
  const LiveCaptureScreen({super.key, required this.pageNumber});
  final int pageNumber;

  @override
  State<LiveCaptureScreen> createState() => _LiveCaptureScreenState();
}

class _LiveCaptureScreenState extends State<LiveCaptureScreen> {
  CameraController? _controller;
  final _worker = EdgeDetectorWorker();
  Quad? _quad;
  (int, int) _frame = (1, 1);
  String? _error;
  bool _shooting = false;

  @override
  void initState() {
    super.initState();
    _open();
  }

  Future<void> _open() async {
    try {
      final cameras = await availableCameras();
      final back = cameras.firstWhere((c) => c.lensDirection == CameraLensDirection.back, orElse: () => cameras.first);
      final controller = CameraController(back, ResolutionPreset.veryHigh, enableAudio: false,
          imageFormatGroup: ImageFormatGroup.yuv420);
      await controller.initialize();
      await _worker.start();
      await controller.startImageStream((frame) => _onFrame(frame, back.sensorOrientation));
      if (!mounted) return;
      setState(() => _controller = controller);
    } on CameraException catch (e) {
      setState(() => _error = 'Không mở được máy ảnh (${e.code}). Hãy cấp quyền máy ảnh hoặc chọn ảnh từ thư viện.');
    }
  }

  Future<void> _onFrame(CameraImage frame, int sensorOrientation) async {
    if (_worker.busy || _shooting) return;
    final y = frame.planes.first;
    final result = await _worker.detect(y.bytes, frame.width, frame.height, y.bytesPerRow);
    if (result == null || !mounted) return;
    LatencyLog.instance.edgeFrameMs.add(result.elapsedMs);
    final q = result.quad;
    setState(() {
      _frame = uprightSize(frame.width, frame.height, sensorOrientation);
      _quad = q == null
          ? null
          : Quad([for (final p in q.points) frameToUpright(p, frame.width, frame.height, sensorOrientation)]);
    });
  }

  Future<void> _shoot() async {
    final controller = _controller;
    if (controller == null || _shooting) return;
    setState(() => _shooting = true);
    final watch = Stopwatch()..start();
    try {
      await controller.stopImageStream();
      final file = await controller.takePicture();
      final draft = await prepareCapture(await file.readAsBytes(), 'image/jpeg');
      if (!mounted) return;
      LatencyLog.instance.cropShownMs.add(watch.elapsedMilliseconds);
      final page = await Navigator.of(context).push<PageImage>(MaterialPageRoute(
          builder: (_) => CropEditorScreen(draft: draft, name: 'trang-${widget.pageNumber}.jpg')));
      if (!mounted) return;
      if (page != null) {
        Navigator.of(context).pop(page);
        return;
      }
      await controller.startImageStream((frame) => _onFrame(frame, controller.description.sensorOrientation));
    } on CameraException catch (e) {
      setState(() => _error = 'Chụp không thành công (${e.code}).');
    } finally {
      if (mounted) setState(() => _shooting = false);
    }
  }

  @override
  void dispose() {
    _worker.dispose();
    _controller?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final controller = _controller;
    return Scaffold(
      backgroundColor: Colors.black,
      appBar: AppBar(title: Text('Chụp trang ${widget.pageNumber}')),
      body: _error != null
          ? Center(child: Padding(padding: const EdgeInsets.all(24),
              child: Text(_error!, style: const TextStyle(color: Colors.white))))
          : controller == null
              ? const Center(child: CircularProgressIndicator())
              : Center(
                  child: AspectRatio(
                    aspectRatio: _frame != (1, 1) ? _frame.$1 / _frame.$2 : 1 / controller.value.aspectRatio,
                    child: Stack(fit: StackFit.expand, children: [
                      CameraPreview(controller),
                      EdgeOverlay(quad: _quad, frameSize: _frame),
                      if (_quad == null)
                        const Align(
                          alignment: Alignment.topCenter,
                          child: Padding(
                            padding: EdgeInsets.all(12),
                            child: Chip(label: Text('Đưa cả trang giấy vào khung hình')),
                          ),
                        ),
                    ]),
                  ),
                ),
      floatingActionButtonLocation: FloatingActionButtonLocation.centerFloat,
      floatingActionButton: FloatingActionButton.large(
        key: const Key('shutter'),
        onPressed: controller == null || _shooting ? null : _shoot,
        child: _shooting ? const CircularProgressIndicator() : const Icon(Icons.camera),
      ),
    );
  }
}
