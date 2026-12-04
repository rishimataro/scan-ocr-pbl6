// FR-009: lines the recogniser was unsure about, so the user can check them in the Word file (highlighted yellow).
import 'package:flutter/material.dart';

import '../api/client.dart';

class LowConfidenceView extends StatelessWidget {
  const LowConfidenceView({super.key, required this.lines});
  final List<LowConfidenceLine> lines;

  @override
  Widget build(BuildContext context) {
    if (lines.isEmpty) {
      return const Text('Không có dòng nào cần kiểm tra lại.');
    }
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text('Cần kiểm tra lại ${lines.length} dòng (tô vàng trong file Word):',
            style: Theme.of(context).textTheme.titleSmall),
        for (final line in lines)
          ListTile(
            dense: true,
            leading: const Icon(Icons.warning_amber_rounded, color: Colors.amber),
            title: Text(line.text),
            subtitle: Text('Trang ${line.pageIndex + 1}'
                '${line.confidence == null ? '' : ' · độ tin cậy ${(line.confidence! * 100).round()}%'}'),
          ),
      ],
    );
  }
}
