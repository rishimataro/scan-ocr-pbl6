# F01 task ledger

See [spec](spec.md) and [plan](../../docs/superpowers/plans/2026-11-26-f01-research-foundation.md). User authorized implementation, prohibits training; no commit/push.

- [x] F01-00 Capture preimplementation dirty Git, source hashes, protected metadata and4 deployed checkpoint hashes in ignored `outputs/f01/before.json`.
- [x] F01-01 RED→GREEN manifest/config/vocab/path tests and restricted checkpoint loading (FR08/11,TC-AI02).
- [x] F01-02 RED→GREEN audited contract/CSV negative cases (NFR08,TC-C01/IR01).
- [x] F01-03 Preserve old notebook bytes, repair generic source parity, no cell execution (NFR11,TC-AI02).
- [x] F01-04 Environment/lock inspection and combined nontraining verification CLI (NFR08/11); observed/diagnostic locks only, fresh install remains unverified.
- [x] F01-05 Real checkpoint synthetic CPU smoke; licensed sample BLOCKED and GPU NOT_EXECUTED explicitly (TC-AI02).
- [x] F01-06 Changed-core coverage88%,98 safe regressions passed, independent review, protected before/after comparison and evidence documentation.

Rulings: keep current workspace/uncommitted inputs; retain historical model metrics/normalization; use explicit safe test selection excluding both training modules; do not infer dataset/checkpoint distribution rights; no broad contract/schema migration.

Final evidence: [F01 foundation](../../docs/development/F01_FOUNDATION.md). Completion of implementation/checks does not close the explicitly BLOCKED/NOT_EXECUTED real-page rights, fresh-install or GPU gates; these remain follow-up validation work, not passed acceptance.
