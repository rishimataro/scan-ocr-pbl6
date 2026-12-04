// FR-002 / T045: show the cropped page; let the user drag the 4 corners when the automatic crop is wrong or missing
// (US2-AS2). The corners go to operation 5 with the original photo; the on-device warp is only the preview.
import 'dart:typed_data';

import 'package:flutter/material.dart';

import '../jobs/job_repository.dart';
import 'crop_pipeline.dart';
import 'quad.dart';

typedef Rectifier = Future<Uint8List> Function(Uint8List bytes, Quad quad);

class CropEditorScreen extends StatefulWidget {
  const CropEditorScreen({super.key, required this.draft, required this.name, this.rectifier = rectifyInBackground});
  final CaptureDraft draft;
  final String name;
  final Rectifier rectifier;

  @override
  State<CropEditorScreen> createState() => _CropEditorScreenState();
}

class _CropEditorScreenState extends State<CropEditorScreen> {
  late Quad _quad = widget.draft.detected ?? Quad.full(widget.draft.width, widget.draft.height);
  late bool _editing = widget.draft.detected == null;
  late Uint8List? _preview = widget.draft.preview;
  bool _busy = false;

  String? get _error => _quad.validate(widget.draft.width, widget.draft.height);

  Future<void> _applyEdit() async {
    setState(() => _busy = true);
    final preview = await widget.rectifier(widget.draft.upload, _quad);
    if (!mounted) return;
    setState(() {
      _preview = preview;
      _editing = false;
      _busy = false;
    });
  }

  void _accept() {
    Navigator.of(context).pop(PageImage(widget.draft.upload, widget.draft.mime, widget.name,
        corners: _quad.toJson(), preview: _preview));
  }

  @override
  Widget build(BuildContext context) {
    final missing = widget.draft.detected == null;
    return Scaffold(
      appBar: AppBar(title: Text(_editing ? 'Chỉnh 4 góc trang' : 'Ảnh đã cắt')),
      body: Column(children: [
        if (_editing && missing)
          const MaterialBanner(
            content: Text('Không tìm thấy mép trang. Hãy kéo 4 góc vào đúng mép trang giấy.'),
            leading: Icon(Icons.crop_free),
            actions: [SizedBox.shrink()],
          ),
        Expanded(
          child: Padding(
            padding: const EdgeInsets.all(12),
            child: _editing
                ? CornerEditor(
                    image: widget.draft.upload,
                    width: widget.draft.width,
                    height: widget.draft.height,
                    quad: _quad,
                    onChanged: (q) => setState(() => _quad = q),
                  )
                : Center(child: Image.memory(_preview!, key: const Key('cropped-preview'), fit: BoxFit.contain)),
          ),
        ),
        if (_editing && _error != null)
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16),
            child: Text(_error!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
          ),
      ]),
      bottomNavigationBar: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: _editing
              ? Row(children: [
                  Expanded(
                    child: OutlinedButton(
                      onPressed: () => setState(() => _quad = Quad.full(widget.draft.width, widget.draft.height)),
                      child: const Text('Cả ảnh'),
                    ),
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: FilledButton(
                      onPressed: _error != null || _busy ? null : _applyEdit,
                      child: _busy
                          ? const SizedBox.square(dimension: 18, child: CircularProgressIndicator(strokeWidth: 2))
                          : const Text('Cắt theo 4 góc'),
                    ),
                  ),
                ])
              : Row(children: [
                  Expanded(
                    child: OutlinedButton.icon(
                      onPressed: () => setState(() => _editing = true),
                      icon: const Icon(Icons.crop),
                      label: const Text('Chỉnh góc'),
                    ),
                  ),
                  const SizedBox(width: 8),
                  Expanded(child: FilledButton(onPressed: _accept, child: const Text('Dùng ảnh này'))),
                ]),
        ),
      ),
    );
  }
}

/// The photo with the quad drawn on top and 4 draggable handles. Coordinates stay in image pixels.
class CornerEditor extends StatelessWidget {
  const CornerEditor({super.key, required this.image, required this.width, required this.height, required this.quad,
      required this.onChanged});
  final Uint8List image;
  final int width;
  final int height;
  final Quad quad;
  final ValueChanged<Quad> onChanged;

  static const handleSize = 44.0;           // Material minimum touch target

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(builder: (context, box) {
      final scale = [box.maxWidth / width, box.maxHeight / height].reduce((a, b) => a < b ? a : b);
      final shown = Size(width * scale, height * scale);
      return Center(
        child: SizedBox.fromSize(
          size: shown,
          child: Stack(clipBehavior: Clip.none, children: [
            Positioned.fill(child: Image.memory(image, fit: BoxFit.fill, gaplessPlayback: true)),
            Positioned.fill(child: CustomPaint(painter: QuadPainter(quad.scale(scale), fill: true))),
            for (var i = 0; i < 4; i++)
              Positioned(
                left: quad.points[i].x * scale - handleSize / 2,
                top: quad.points[i].y * scale - handleSize / 2,
                child: GestureDetector(
                  key: Key('corner-$i'),
                  behavior: HitTestBehavior.opaque,
                  onPanUpdate: (d) {
                    final p = quad.points[i] + Pt(d.delta.dx / scale, d.delta.dy / scale);
                    onChanged(quad.withPoint(
                        i, Pt(p.x.clamp(0, width - 1.0).toDouble(), p.y.clamp(0, height - 1.0).toDouble())));
                  },
                  child: SizedBox.square(
                    dimension: handleSize,
                    child: Center(
                      child: Container(
                        width: 22,
                        height: 22,
                        decoration: BoxDecoration(
                          color: Colors.white,
                          shape: BoxShape.circle,
                          border: Border.all(color: Theme.of(context).colorScheme.primary, width: 3),
                        ),
                      ),
                    ),
                  ),
                ),
              ),
          ]),
        ),
      );
    });
  }
}

class QuadPainter extends CustomPainter {
  QuadPainter(this.quad, {this.fill = false, this.color = const Color(0xFF3F51B5)});
  final Quad? quad;
  final bool fill;
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final q = quad;
    if (q == null) return;
    final path = Path()..moveTo(q.tl.x, q.tl.y);
    for (final p in q.points.skip(1)) {
      path.lineTo(p.x, p.y);
    }
    path.close();
    if (fill) canvas.drawPath(path, Paint()..color = color.withValues(alpha: 0.15));
    canvas.drawPath(path, Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = 3);
  }

  @override
  bool shouldRepaint(QuadPainter old) => old.quad != quad || old.fill != fill || old.color != color;
}
