// Upload -> process -> export DOCX -> download, with idempotency keys kept for resends (edge case: network loss).
import 'dart:async';
import 'dart:typed_data';

import 'package:http/http.dart' as http;

import '../api/client.dart';

class PageImage {
  PageImage(this.bytes, this.mime, this.name);
  final Uint8List bytes;
  final String mime;
  final String name;
}

enum JobStage { uploading, processing, exporting, done, failed, cancelled }

class JobViewState {
  const JobViewState(this.stage, {this.progress = 0, this.message, this.filePath, this.lowConfidence = const [],
      this.warnings = const []});
  final JobStage stage;
  final int progress;
  final String? message;
  final String? filePath;
  final List<LowConfidenceLine> lowConfidence;
  final List<String> warnings;
}

typedef SaveFile = Future<String> Function(String name, List<int> bytes);

const _networkMessage = 'Mất kết nối tới máy chủ. Ảnh vẫn được giữ trên máy; hãy bấm "Thử lại".';

class JobRepository {
  JobRepository({required this.api, required this.save, this.pollInterval = const Duration(seconds: 1)});
  final ScanApi api;
  final SaveFile save;
  final Duration pollInterval;

  String? _documentId;
  String? _jobId;
  final _pageKeys = <int, String>{};
  final _uploaded = <int>{};
  String? _jobKey;

  /// Upload every page not yet uploaded (same keys on resend), then process and export.
  Stream<JobViewState> run(List<PageImage> pages, {String title = 'Bản quét'}) async* {
    try {
      yield const JobViewState(JobStage.uploading);
      _documentId ??= await api.createDocument(title);
      for (var i = 0; i < pages.length; i++) {
        if (_uploaded.contains(i)) continue;
        final page = pages[i];
        await api.uploadPage(_documentId!, page.bytes, page.name, page.mime,
            idempotencyKey: _pageKeys.putIfAbsent(i, newIdempotencyKey));
        _uploaded.add(i);
        yield JobViewState(JobStage.uploading, progress: (100 * (i + 1) / pages.length).round());
      }
      final job = await api.createJob(_documentId!, idempotencyKey: _jobKey ??= newIdempotencyKey());
      _jobId = job.id;
      yield* _follow(job);
    } on ApiProblem catch (problem) {
      yield JobViewState(JobStage.failed, message: problem.detail.isEmpty ? 'Lỗi máy chủ (${problem.code}).' : problem.detail);
    } on http.ClientException {
      yield const JobViewState(JobStage.failed, message: _networkMessage);
    }
  }

  /// Retry: a failed job gets a server-side retry; an interrupted upload resends with the same keys.
  Stream<JobViewState> retry(List<PageImage> pages) async* {
    if (_jobId == null) {
      yield* run(pages);
      return;
    }
    try {
      final child = await api.retryJob(_jobId!, idempotencyKey: newIdempotencyKey());
      _jobId = child.id;
      yield* _follow(child);
    } on ApiProblem catch (problem) {
      yield JobViewState(JobStage.failed, message: problem.detail);
    } on http.ClientException {
      yield const JobViewState(JobStage.failed, message: _networkMessage);
    }
  }

  Future<void> cancel() async {
    if (_jobId != null) await api.cancelJob(_jobId!);
  }

  Future<JobInfo> _waitFor(JobInfo job, JobStage stage, StreamController<JobViewState>? sink) async {
    while (!job.finished) {
      await Future<void>.delayed(pollInterval);
      job = await api.getJob(job.id);
      sink?.add(JobViewState(stage, progress: job.progress));
    }
    return job;
  }

  Stream<JobViewState> _follow(JobInfo job) async* {
    yield JobViewState(JobStage.processing, progress: job.progress);
    while (!job.finished) {
      await Future<void>.delayed(pollInterval);
      job = await api.getJob(job.id);
      yield JobViewState(JobStage.processing, progress: job.progress);
    }
    if (job.status == 'CANCELLED') {
      yield const JobViewState(JobStage.cancelled, message: 'Đã hủy.');
      return;
    }
    if (job.status == 'FAILED' || job.revisionId == null) {
      yield JobViewState(JobStage.failed,
          message: job.warnings.isNotEmpty ? job.warnings.join('\n') : 'Xử lý thất bại. Hãy thử lại.');
      return;
    }
    yield const JobViewState(JobStage.exporting);
    var export = await api.createDocxExport(_documentId!, job.revisionId!,
        idempotencyKey: newIdempotencyKey(), allowPartial: job.status == 'PARTIAL');
    export = await _waitFor(export, JobStage.exporting, null);
    if (export.status != 'SUCCEEDED' || export.outputId == null) {
      yield const JobViewState(JobStage.failed, message: 'Không tạo được file Word. Hãy thử lại.');
      return;
    }
    final info = await api.getExport(export.outputId!);
    final bytes = await api.download(info.id);
    final path = await save('scan-${info.id.substring(0, 8)}.docx', bytes);
    yield JobViewState(JobStage.done, progress: 100, filePath: path, lowConfidence: info.lowConfidence,
        warnings: [...job.warnings, ...info.warnings]);
  }
}
