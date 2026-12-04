// T038: single-page flow. The fake server lives ONLY in this test's HTTP layer (package:http/testing.dart);
// production code talks to the real /api/v1 server.
import 'dart:convert';
import 'dart:typed_data';

import 'package:docscan/api/client.dart';
import 'package:docscan/jobs/job_repository.dart';
import 'package:docscan/jobs/job_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

class MemoryTokens implements TokenStore {
  String? value;
  @override
  Future<String?> read() async => value;
  @override
  Future<void> write(String? token) async => value = token;
}

const docId = '00000000-0000-4000-8000-000000000001';
const pageId = '00000000-0000-4000-8000-000000000002';
const jobId = '00000000-0000-4000-8000-000000000003';
const revId = '00000000-0000-4000-8000-000000000004';
const exportJobId = '00000000-0000-4000-8000-000000000005';
const exportId = '00000000-0000-4000-8000-000000000006';

Map<String, dynamic> job(String id, String status, {int progress = 0, List<String> warnings = const [],
    String? revision, String? output, String? error}) => {
      'id': id, 'kind': id == exportJobId ? 'export' : 'process', 'status': status, 'progress': progress,
      'document_id': docId, 'warnings': warnings, 'revision_id': revision, 'output_id': output, 'error_code': error,
    };

MockClient fakeServer({required List<Map<String, dynamic>> processStates, required List<String> seen}) {
  var poll = 0;
  return MockClient((request) async {
    final path = request.url.path.replaceFirst('/api/v1', '');
    seen.add('${request.method} $path');
    if (path != '/auth/device') {
      expect(request.headers['Authorization'], 'Bearer tok-123');
    }
    http.Response json(Object body, int status) => http.Response.bytes(utf8.encode(jsonEncode(body)), status,
        headers: {'content-type': 'application/json'});
    switch ('${request.method} $path') {
      case 'POST /auth/device':
        return json({'token': 'tok-123', 'expires_at': '2026-12-11T00:00:00Z', 'user_id': 'u'}, 201);
      case 'POST /documents':
        return json({'id': docId, 'title': 'Bản quét', 'locale': 'vi-VN', 'lifecycle': 'ACTIVE', 'state': 'DRAFT',
          'current_revision_id': null, 'created_at': 'x', 'updated_at': 'x'}, 201);
      case 'POST /documents/$docId/sources':
        expect(request.headers['Idempotency-Key'], isNotNull);
        return json({'source_ids': ['s'], 'pages': [{'id': pageId, 'page_index': 0, 'width_px': 4, 'height_px': 4,
          'original_artifact_id': 'a', 'prepare': {}}], 'warnings': []}, 201);
      case 'POST /documents/$docId/jobs':
        return json(job(jobId, 'QUEUED'), 202);
      case 'GET /jobs/$jobId':
        final state = processStates[poll < processStates.length ? poll : processStates.length - 1];
        poll++;
        return json(state, 200);
      case 'POST /jobs/$jobId/retry':
        return json(job(jobId, 'QUEUED'), 202);
      case 'POST /documents/$docId/exports':
        return json(job(exportJobId, 'QUEUED'), 202);
      case 'GET /jobs/$exportJobId':
        return json(job(exportJobId, 'SUCCEEDED', progress: 100, revision: revId, output: exportId), 200);
      case 'GET /exports/$exportId':
        return json({'id': exportId, 'document_id': docId, 'revision_id': revId, 'format': 'docx', 'mode': 'editable',
          'pdf_kind': null, 'sha256': 'a' * 64, 'warnings': [], 'diagnostics': {'low_confidence_lines': [
            {'page_index': 0, 'line_id': 'p0-e1-l2', 'text': 'Độc lập - Tự do', 'confidence': 0.42}]}}, 200);
      case 'GET /exports/$exportId/download':
        return http.Response.bytes([80, 75, 3, 4], 200);
    }
    return json({'type': 'urn:x', 'title': 'NOT_FOUND', 'status': 404, 'code': 'NOT_FOUND', 'detail': 'no',
      'request_id': 'r', 'errors': []}, 404);
  });
}

Widget app(JobRepository repository) => MaterialApp(
    home: JobScreen(repository: repository, pages: [PageImage(Uint8List.fromList([1, 2, 3]), 'image/jpeg', 'a.jpg')]));

void main() {
  testWidgets('one page: upload, process, export, show low-confidence line', (tester) async {
    final seen = <String>[];
    final saved = <String, List<int>>{};
    final repository = JobRepository(
      api: ScanApi(baseUrl: Uri.parse('https://scan.test/api/v1'),
          client: fakeServer(seen: seen, processStates: [
            job(jobId, 'RUNNING', progress: 40),
            job(jobId, 'SUCCEEDED', progress: 100, revision: revId),
          ]),
          tokens: MemoryTokens()),
      pollInterval: Duration.zero,
      save: (name, bytes) async { saved[name] = bytes; return '/docs/$name'; },
    );
    await tester.pumpWidget(app(repository));
    await tester.pumpAndSettle();
    expect(find.text('Hoàn tất'), findsOneWidget);
    expect(find.textContaining('/docs/'), findsOneWidget);
    expect(find.text('Độc lập - Tự do'), findsOneWidget);
    expect(saved.values.single, [80, 75, 3, 4]);
    expect(seen, containsAllInOrder(['POST /auth/device', 'POST /documents', 'POST /documents/$docId/sources',
      'POST /documents/$docId/jobs', 'GET /jobs/$jobId', 'POST /documents/$docId/exports',
      'GET /exports/$exportId/download']));
  });

  testWidgets('failed job shows Vietnamese message and retry button', (tester) async {
    final repository = JobRepository(
      api: ScanApi(baseUrl: Uri.parse('https://scan.test/api/v1'),
          client: fakeServer(processStates: [
            job(jobId, 'FAILED', warnings: ['Không đọc được ảnh trang 1: tệp hỏng.'], error: 'ALL_PAGES_FAILED'),
          ], seen: <String>[]),
          tokens: MemoryTokens()),
      pollInterval: Duration.zero,
      save: (name, bytes) async => '/docs/$name',
    );
    await tester.pumpWidget(app(repository));
    await tester.pumpAndSettle();
    expect(find.textContaining('Không đọc được ảnh trang 1'), findsOneWidget);
    expect(find.widgetWithText(FilledButton, 'Thử lại'), findsOneWidget);
  });

  test('problem+json becomes ApiProblem with code', () async {
    final api = ScanApi(baseUrl: Uri.parse('https://scan.test/api/v1'),
        client: MockClient((r) async => http.Response.bytes(utf8.encode(jsonEncode({'type': 'x', 'title': 'AUTH_REQUIRED',
          'status': 401, 'code': 'AUTH_REQUIRED', 'detail': 'Cần token', 'request_id': 'r', 'errors': []})), 401,
          headers: {'content-type': 'application/problem+json'})),
        tokens: MemoryTokens()..value = 'old');
    await expectLater(api.getJob(jobId), throwsA(isA<ApiProblem>().having((p) => p.code, 'code', 'AUTH_REQUIRED')));
  });
}
