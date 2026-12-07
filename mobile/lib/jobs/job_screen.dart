// FR-010: progress, cancel, Vietnamese errors with retry, and the downloaded DOCX.
import 'dart:async';

import 'package:flutter/material.dart';

import '../quality/quality_banner.dart';
import 'job_repository.dart';
import 'low_confidence_view.dart';

class JobScreen extends StatefulWidget {
  /// Pops with [retakeResult] when the user chooses to retake after a quality warning.
  const JobScreen({super.key, required this.repository, required this.pages});
  static const retakeResult = 'retake';
  final JobRepository repository;
  final List<PageImage> pages;

  @override
  State<JobScreen> createState() => _JobScreenState();
}

class _JobScreenState extends State<JobScreen> {
  JobViewState _state = const JobViewState(JobStage.uploading);
  StreamSubscription<JobViewState>? _subscription;
  bool _scanning = false;
  String? _scanPath;
  String? _scanError;

  Future<void> _scanPdf() async {
    setState(() { _scanning = true; _scanError = null; });
    try {
      final path = await widget.repository.scanPdf();
      if (mounted) setState(() => _scanPath = path);
    } catch (error) {
      if (mounted) setState(() => _scanError = error is StateError ? error.message : 'Không tạo được bản scan.');
    } finally {
      if (mounted) setState(() => _scanning = false);
    }
  }

  @override
  void initState() {
    super.initState();
    _listen(widget.repository.run(widget.pages));
  }

  void _listen(Stream<JobViewState> stream) {
    _subscription?.cancel();
    _subscription = stream.listen((state) {
      if (mounted) setState(() => _state = state);
    });
  }

  @override
  void dispose() {
    _subscription?.cancel();
    super.dispose();
  }

  String get _label => switch (_state.stage) {
        JobStage.uploading => 'Đang tải ảnh lên… ${_state.progress}%',
        JobStage.checkingQuality => 'Đang kiểm tra chất lượng ảnh…',
        JobStage.qualityReview => 'Cần bạn xem lại ảnh',
        JobStage.processing => 'Đang xử lý… ${_state.progress}%',
        JobStage.exporting => 'Đang tạo file Word…',
        JobStage.done => 'Hoàn tất',
        JobStage.failed => 'Có lỗi',
        JobStage.cancelled => 'Đã hủy',
      };

  @override
  Widget build(BuildContext context) {
    final busy = const {JobStage.uploading, JobStage.checkingQuality, JobStage.processing, JobStage.exporting}
        .contains(_state.stage);
    return Scaffold(
      appBar: AppBar(title: const Text('Xử lý tài liệu')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          if (_state.stage == JobStage.qualityReview) ...[
            QualityBanner(
              issues: _state.qualityIssues,
              onRetake: () => Navigator.of(context).pop(JobScreen.retakeResult),
              onProceed: () => _listen(widget.repository.proceed()),
            ),
            const SizedBox(height: 12),
          ],
          Text(_label, style: Theme.of(context).textTheme.titleMedium),
          const SizedBox(height: 8),
          if (busy)
            LinearProgressIndicator(
                value: const {JobStage.exporting, JobStage.checkingQuality}.contains(_state.stage)
                    ? null
                    : _state.progress / 100),
          if (_state.message != null) ...[
            const SizedBox(height: 12),
            Text(_state.message!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
          ],
          const SizedBox(height: 16),
          if (_state.stage == JobStage.processing)
            OutlinedButton(onPressed: widget.repository.cancel, child: const Text('Hủy')),
          if (_state.stage == JobStage.failed || _state.stage == JobStage.cancelled)
            FilledButton(onPressed: () => _listen(widget.repository.retry(widget.pages)), child: const Text('Thử lại')),
          if (_state.stage == JobStage.done) ...[
            Text('Đã lưu file Word: ${_state.filePath}'),
            for (final warning in _state.warnings) Text(warning),
            const SizedBox(height: 12),
            OutlinedButton.icon(
                onPressed: _scanning ? null : _scanPdf,
                icon: const Icon(Icons.picture_as_pdf),
                label: Text(_scanning ? 'Đang tạo bản scan…' : 'Tải bản scan (PDF)')),
            if (_scanPath != null) Text('Đã lưu bản scan: $_scanPath'),
            if (_scanError != null) Text(_scanError!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
            const SizedBox(height: 16),
            LowConfidenceView(lines: _state.lowConfidence),
          ],
        ],
      ),
    );
  }
}
