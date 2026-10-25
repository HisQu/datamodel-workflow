# One-time CQ Manager import

A one-time script, `import_questions.py`, that submits a CQ Manager CSV export of competency
questions to DMW's review-only import route. It keeps no live connection to the CQ Manager.

Read-only source clones live in `components/` beside `v2/`. No source data or
sample datasets were opened or reused. The fixture was written from scratch.

Sources inspected:

- `HisQu/CQ-Manager-Frontend` at `1fe254c3a3bc53d2989210ee5739fcb9d16ca8e2`,
  `src/components/ExportCqModal.vue` and `src/locales/{en,de}.json`.
- `HisQu/CQ-Manager-Backend` at `16d86ad3377e4899d35eeee91e8b5de523b62fac`,
  `src/app/domain/questions/{dtos,models,controller}.py`.

There is no export HTTP endpoint. The frontend builds `competency-questions.csv`
(`text/csv;charset=utf-8`) or Markdown in the browser, with selected, translated
column labels. CSV quotes commas, quotes and newlines; tags are joined by `, `.
Fields offered: question, type, tags, rating, group, catalogue, catalogue identifier,
author, comment, reference, anchor, example answer and ID. There is no status column.
Authors are display labels, not DMW accounts. Reference and anchor are source links.
The backend's camel-case DTO has `sparqlQuery`; the download does **not** include it.

Use CSV, choose English or German, and select **Question, ID, Tags, Example answer**.
ID is not selected by default. Other columns are optional and kept in provenance.
Markdown and downloads without IDs cannot give reliable one-time identity and are refused.
The optional `SPARQL` CSV column is a DMW extension for a separately prepared snapshot;
it is not claimed to be emitted by the current CQ Manager download.

`Question` → question text; `Example answer` → example answer; comma-separated `Tags`
→ sorted unique tags; optional `SPARQL` → query. Provenance stores `CQ Manager`,
the supplied export date, original ID and other selected source columns. Source ratings,
authors and status labels never become DMW approvals, permissions or expected query results.
Missing optional fields become null/empty. Existing DMW question files remain readable.

The server route is `POST /api/projects/{project_id}/content/competency-question-imports`,
body `{"csv":"<file contents>","export_date":"2026-10-20"}`. It requires
`propose_change`, opens an ordinary checked project change set, and returns its view.
Curators review and merge through the existing Reviews flow. JSON `null` means no new
original IDs. IDs already in main or open/sent-back proposals are skipped, even if the
wording or date changes. Scrapped proposals do not block a fresh import. This is a
one-time migration, not synchronization or a way to overwrite edited DMW questions.

The server route is needed because tool proposals currently target one item and do
not resolve a batch's original IDs against main and pending review branches. Parsing
still uses the existing item models and proposing uses the existing change-set service.
The route accepts at most 5 million characters and 1,000 rows; normal edit limits apply
(200 items per proposal by default). Split larger exports into disjoint ID batches.

Run the standard-library client from `v2/`; it prompts for a DMW password and sends the
chosen local file only to that DMW server. Use HTTPS for a remote server.

```powershell
python tools/cq-manager/import_questions.py --server http://127.0.0.1:8000 --project <project-UUID> --email ada.fictional@example.invalid --export-date 2026-10-20 --file server/tests/content/fixtures/cq-manager-fictional.csv
```

All fixtures and tests use invented Cloudvale dragons and libraries. Nothing connects
to a live CQ Manager, reads a CQ database, or writes to the upstream repositories.
