# Intelligent Document Digitization — technical handoff v1.0

This package is a design specification, not a running application or trained model distribution. Vietnamese full specification: `PRODUCT_SPECIFICATION.md`.

## Start here
1. Read `AGENTS.md`, PRD/SRS/SDD and AI/Dataset/Experiment specs in `docs/`.
2. Complete G0 audit using `configs/model_manifest.template.yaml`; preserve both checkpoints and verify dataset rights.
3. Review `contracts/document_ir.schema.json` and validated synthetic `document_ir.example.json`, `openapi.yaml` (OpenAPI 3.1), `schema.sql` (proposed DDL; migrate/test on PostgreSQL), traceability/tasks CSV.
4. Use `configs/profile.proposed.yaml` only after resolving real model refs and calibration. Evaluation template is blank until actual results.
5. `diagrams/` contains editable Graphviz DOT sources and PNGs.

## Implementation prerequisites
Python/PyTorch/VietOCR/M4 source and weights, DB/Paddle and table candidate weights, GPU/CPU environment, Node/React, PostgreSQL, Redis, LibreOffice and Docker Compose. Pin versions after G0. Do not run arbitrary untrusted checkpoints. No checkpoints or user documents included.

## Validation status
JSON Schema and basic IR semantic fixture validated; 35 API component examples checked against schemas (run `python contracts/validate_contracts.py`, requires jsonschema and PyYAML). API/SQL are design-level; runtime integration, DB migration, actual OCR benchmark and performance tests have not been run. See Chapter 15 for gates and blockers.
