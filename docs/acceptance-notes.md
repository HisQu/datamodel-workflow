# Acceptance notes

## FR-MODEL-3 — met (2026-10-20)

Competency questions are reviewed, versioned DMW items with optional SPARQL and
example answer (content D-10). A CQ Manager CSV export now imports as a checked
project change set. The fictional export is shaped by the frontend's actual
download code, not by a made-up JSON interchange format.

Evidence: `server/tests/content/project/test_question_imports.py` and
`test_question_import_routes.py`: mapping, versioned provenance, optional query,
malformed-input refusal without side effects, permission checks, no main write
before curator merge, and original-ID idempotency before and after merge.

C-7 is respected: this reads an explicit snapshot once, with no live connection.
The upstream frontend's CSV does not export SPARQL; DMW accepts an optional
`SPARQL` extension column. Export Question and ID explicitly, as ID is not selected
by default. See [source pins and format](../tools/cq-manager/README.md) and the
[fictional demo](demo/2026-10-21/README.md#import-competency-questions-from-the-cq-manager).
