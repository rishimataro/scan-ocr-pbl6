# F02 task ledger

- [x] F02-00 Capture preservation baseline and define scoped contract/interfaces.
- [x] F02-01 Metadata schema/path/hash/exclusive-write boundaries, negative tests.
- [x] F02-02 N2/DocLayNet read-only inventories and transitive leakage/candidate screening.
- [x] F02-03 Blind double-review/adjudication and receipt-verified immutable freeze.
- [x] F02-04 Versioned text metrics and clustered/paired statistics.
- [x] F02-05 CLI/integration/protocol documentation and synthetic end-to-end demonstration.
- [x] F02-06 Explicit safe regression, scoped coverage, independent review and preservation evidence.

Closure evidence (04/12/2026, commit `8467a1b`): `scripts/verify_f02.py` exit 0 — 196 safelisted tests + 3 SmartDoc workflow tests OK, `selection=explicit_nontraining_only`; scoped coverage 90% (`outputs/f02/coverage.json`); real N2/DocLayNet inventories and leakage reports in `outputs/f02/`; preservation recheck against `outputs/f02/before.json`: 4/4 checkpoint SHA-256 and 107/107 protected metadata SHA-256 unchanged. F02-06 "independent review" was the read-only audit of 04/12 (`docs/audit/2026-12-04/`), not a second human reviewer.

Actual real independent gold/test: **BLOCKED, not supplied**, per user response. No real independent benchmark or >90% claim is authorized by passing fixture tests. Structural metric adapters and annotation are deferred to their owning features. See [spec](spec.md) and [plan](plan.md).
