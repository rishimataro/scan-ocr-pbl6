// FR-003 / T048: warn about blurred, dark or glaring pages before processing; offer a retake or to go on.
import 'package:flutter/material.dart';

import '../jobs/job_repository.dart';

const qualityFlagText = {
  'blur': 'ảnh bị mờ',
  'dark': 'ảnh quá tối',
  'glare': 'ảnh bị lóa sáng',
};

String describeIssue(PageQualityIssue issue) =>
    'Trang ${issue.pageIndex + 1}: ${issue.flags.map((f) => qualityFlagText[f] ?? f).join(', ')}';

class QualityBanner extends StatelessWidget {
  const QualityBanner({super.key, required this.issues, required this.onRetake, required this.onProceed});
  final List<PageQualityIssue> issues;
  final VoidCallback onRetake;
  final VoidCallback onProceed;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return MaterialBanner(
      backgroundColor: scheme.errorContainer,
      leading: Icon(Icons.warning_amber_rounded, color: scheme.onErrorContainer),
      content: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          Text('Ảnh có thể làm nhận dạng sai:',
              style: TextStyle(fontWeight: FontWeight.w600, color: scheme.onErrorContainer)),
          for (final issue in issues) Text(describeIssue(issue), style: TextStyle(color: scheme.onErrorContainer)),
          const SizedBox(height: 4),
          Text('Nên chụp lại ở nơi đủ sáng, giữ máy chắc tay, tránh đèn chiếu thẳng.',
              style: TextStyle(color: scheme.onErrorContainer)),
        ],
      ),
      actions: [
        TextButton(onPressed: onProceed, child: const Text('Vẫn xử lý')),
        FilledButton(onPressed: onRetake, child: const Text('Chụp lại')),
      ],
    );
  }
}
