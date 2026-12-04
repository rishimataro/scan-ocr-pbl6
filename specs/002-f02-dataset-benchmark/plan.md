# F02 technical plan

Canonical task-level plan: [2026-11-27-f02-dataset-benchmark](../../docs/superpowers/plans/2026-11-27-f02-dataset-benchmark.md).

Logical boundaries: read-only inventory → source/duplicate eligibility → blind GT/adjudication → immutable protocol lock → supplied prediction scoring. Image data root is separate from derived review/lock bundle. No model loader, training loop, remote service or historical scorer is invoked by these tools.
