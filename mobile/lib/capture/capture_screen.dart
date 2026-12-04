// FR-001: take photos with the camera or pick from the gallery (live edge detection comes with US2).
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';

import '../jobs/job_repository.dart';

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

  Future<void> _add(Future<List<XFile>> Function() pick) async {
    final files = await pick();
    for (final file in files) {
      if (_pages.length >= maxPages) break;
      final name = file.name.toLowerCase();
      final mime = name.endsWith('.png') ? 'image/png' : 'image/jpeg';
      _pages.add(PageImage(await file.readAsBytes(), mime, file.name));
    }
    if (mounted) setState(() {});
  }

  Future<List<XFile>> _camera() async {
    final shot = await _picker.pickImage(source: ImageSource.camera, imageQuality: 95);
    return shot == null ? const [] : [shot];
  }

  Future<List<XFile>> _gallery() => _picker.pickMultiImage(imageQuality: 95, limit: maxPages - _pages.length);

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
                    Image.memory(_pages[i].bytes, fit: BoxFit.cover),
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
            Expanded(child: OutlinedButton.icon(onPressed: () => _add(_camera), icon: const Icon(Icons.photo_camera),
                label: const Text('Chụp'))),
            const SizedBox(width: 8),
            Expanded(child: OutlinedButton.icon(onPressed: () => _add(_gallery), icon: const Icon(Icons.photo_library),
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
