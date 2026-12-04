// FR-001/FR-002: take photos with the live page outline (US2) or pick from the gallery; every page goes through the
// automatic crop and the 4-corner editor before it is added.
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';

import '../crop/crop_editor_screen.dart';
import '../crop/crop_pipeline.dart';
import '../jobs/job_repository.dart';
import 'live_capture_screen.dart';

typedef OpenJob = void Function(BuildContext context, List<PageImage> pages);

class CaptureScreen extends StatefulWidget {
  const CaptureScreen({super.key, required this.onSubmit, ImagePicker? picker}) : _picker = picker;
  final OpenJob onSubmit;
  final ImagePicker? _picker;

  @override
  State<CaptureScreen> createState() => _CaptureScreenState();
}

class _CaptureScreenState extends State<CaptureScreen> {
  static const maxPages = 40;
  final _pages = <PageImage>[];
  late final ImagePicker _picker = widget._picker ?? ImagePicker();

  Future<void> _camera() async {
    if (_pages.length >= maxPages) return;
    final page = await Navigator.of(context).push<PageImage>(
        MaterialPageRoute(builder: (_) => LiveCaptureScreen(pageNumber: _pages.length + 1)));
    if (page != null && mounted) setState(() => _pages.add(page));
  }

  Future<void> _gallery() async {
    final files = await _picker.pickMultiImage(limit: maxPages - _pages.length);
    for (final file in files) {
      if (_pages.length >= maxPages || !mounted) break;
      final mime = file.name.toLowerCase().endsWith('.png') ? 'image/png' : 'image/jpeg';
      final CaptureDraft draft;
      try {
        draft = await prepareCapture(await file.readAsBytes(), mime);
      } on FormatException {
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Không đọc được ảnh ${file.name}.')));
        }
        continue;
      }
      if (!mounted) return;
      final page = await Navigator.of(context).push<PageImage>(
          MaterialPageRoute(builder: (_) => CropEditorScreen(draft: draft, name: file.name)));
      if (page != null && mounted) setState(() => _pages.add(page));
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Quét tài liệu')),
      body: _pages.isEmpty
          ? const Center(child: Text('Chụp hoặc chọn ảnh trang tài liệu.'))
          : GridView.count(
              crossAxisCount: 3,
              padding: const EdgeInsets.all(8),
              mainAxisSpacing: 8,
              crossAxisSpacing: 8,
              children: [
                for (var i = 0; i < _pages.length; i++)
                  Stack(fit: StackFit.expand, children: [
                    Image.memory(_pages[i].preview ?? _pages[i].bytes, fit: BoxFit.cover),
                    Positioned(
                      right: 0,
                      top: 0,
                      child: IconButton.filledTonal(
                        tooltip: 'Bỏ trang',
                        icon: const Icon(Icons.close),
                        onPressed: () => setState(() => _pages.removeAt(i)),
                      ),
                    ),
                    Positioned(left: 4, bottom: 4, child: Chip(label: Text('${i + 1}'))),
                  ]),
              ],
            ),
      bottomNavigationBar: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Row(children: [
            Expanded(child: OutlinedButton.icon(onPressed: _camera, icon: const Icon(Icons.photo_camera),
                label: const Text('Chụp'))),
            const SizedBox(width: 8),
            Expanded(child: OutlinedButton.icon(onPressed: _gallery, icon: const Icon(Icons.photo_library),
                label: const Text('Thư viện'))),
            const SizedBox(width: 8),
            Expanded(child: FilledButton(
                onPressed: _pages.isEmpty ? null : () => widget.onSubmit(context, List.of(_pages)),
                child: Text('Gửi (${_pages.length})'))),
          ]),
        ),
      ),
    );
  }
}
