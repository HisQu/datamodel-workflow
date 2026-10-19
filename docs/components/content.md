# C-B · Project content

Status: draft for M1 · Owner: module B (`dmw.content`) · Container: DMW server ·
Language: Python 3.13

Built now (M1): the Git-based versioned item store, change sets as branches with
all-or-nothing merge, and corpus import with user-defined segmentation. Outlined only:
triple-level diff and ontology checks (M2), reviews and the conflict check (M5).

## Responsibility

Keep every versioned item of a project in Git, so that every version is fixed and every
reference to it opens exactly the content it named.

## Satisfies

FR-CORPUS-1 to 4, FR-VERSION-1, 2 and 4 (M1); FR-VERSION-7 (seam now, M2); FR-VERSION-3
and 5 (state and storage now, M5); NFR-2, NFR-3, NFR-4, NFR-16 (identity and versions).

## Owns

- The Git repositories under `content.repositories_root_directory`, and every ref in them.
- The record of each **collection** (one Git repository: a corpus, or a project's
  content), the **item location index** and the **change-set records**, in MongoDB.
- The on-disk formats `dmw-corpus/1`, `dmw-corpus-document/1` and `dmw-segmentation/1`.

Not owned: who may do what (module A decides; the API checks before calling B), review
comments and issues (M5, here), extracted data (module D).

## Decisions

### D-1 · One bare repository per collection

```
<root>/<collection id>.git      one per corpus, and one for the project's content (M2)
```

- Bare repositories: the server writes objects directly and never needs a working tree.
- Each corpus is separate from the project content (architecture §4.1), so a large
  corpus never slows ontology work, and a corpus can be shared or mirrored on its own.
- The path follows from the collection ID alone. Which project and kind a collection
  belongs to is in its record (MongoDB, `content_collections`). The path is flat and short
  on purpose: libgit2 on Windows fails on paths over 260 characters, and a repository's
  own lock files add about 70 (C-1: DMW must run on a local PC). A first layout nested by
  project and kind failed exactly so.
- Any Git tool can clone a repository (FR-VERSION-2). Large-corpus risk: architecture §10.

### D-2 · What a reference names

| Reference | Text form | Names | Used for |
|---|---|---|---|
| `VersionRef` (kernel) | `<item id>@<blob id>` | the exact bytes of one item version | a document, later an ontology module or a prompt |
| `SegmentRef` (kernel, new) | `<item id>@<blob id>#<segment path>` | one segment in that document version | text evidence for annotations and extractions |
| `CollectionVersionRef` (kernel, new) | `<collection id>@<commit id>` | the whole collection at one commit | "corpus version 7", what a Thread or check ran on |

An item reference names the **blob**, not the commit, because:

- The blob ID is the hash of the content. Equal content gives an equal reference in every
  corpus version, so "unchanged documents keep their hashes" holds for references too
  (FR-CORPUS-3), and a reader can verify the bytes against the reference (NFR-4).
- Resolving needs no path and no history walk, and renames cannot break it (NFR-16).
- What a result was made from in context (which corpus version) is a separate,
  explicit fact: a `CollectionVersionRef`. Mixing both into one reference would make
  equal content look different.

A blob ID alone does not say which item it belongs to. Each document file carries its
item ID, and resolution checks it, so `<item A>@<blob of item B>` is "not found", never
B's text. Every handed-out reference names a blob reachable from a ref DMW never deletes
(main, an open change-set branch, or an archive ref, D-5), so Git's garbage collection
cannot remove it.

`SegmentRef` and `CollectionVersionRef` live in the kernel next to `VersionRef`, because
Threads (C) and knowledge data (D) store them.

### D-3 · Items, files and stable IDs

- An item's ID is an `ItemId` (UUIDv7), given once when the item is created.
- Its file path follows from its ID only: `documents/<last two hex digits>/<item id>.json`.
  A rename changes the document's `key` (its display name, such as RG's `3/57`), never
  its path or ID. The two-digit shard comes from the random end of the UUID; it keeps
  Git trees small, so one changed document rewrites one shard of about 1/256 of the
  corpus (FR-VERSION-2).
- Re-import matches input to items by `key`: same key, same item.
- The item location index (MongoDB) maps `item id → collection id`, so a bare
  `VersionRef` resolves without context. It is written before the commit that introduces
  the item, so a committed item is always locatable. An index entry without a commit is
  harmless: resolving it finds no blob.

Corpus tree at each commit:

```
corpus.json                          format, collection ID, segmentation configuration
documents/<shard>/<item id>.json     one file per document
```

### D-4 · Deterministic serialisation

All files are UTF-8 JSON with sorted keys, two-space indent, `ensure_ascii` off and one
trailing newline. No timestamps or import metadata go into item files. So identical
content always gives identical bytes and the same blob ID, and only changed documents
get new hashes (FR-CORPUS-3). Text is stored exactly as given: no Unicode or line-ending
normalisation (v1 kept exact text too: `legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/core/text_references.py`).

Document file (`dmw-corpus-document/1`):

```json
{
  "format": "dmw-corpus-document/1",
  "item_id": "0192f0c1-…",
  "key": "3/57",
  "metadata": {"title": "Fictional entry"},
  "text": "Head text.\n1. First subentry.\n2. Second subentry.",
  "segments": {"type": "entry", "ordinal": null, "start": 0, "end": 49, "children": [
    {"type": "head", "ordinal": null, "start": 0, "end": 10, "children": []},
    {"type": "subentry", "ordinal": 1, "start": 11, "end": 29, "children": []},
    {"type": "subentry", "ordinal": 2, "start": 30, "end": 49, "children": []}]}
}
```

(Shown compact; the stored file has sorted keys and one value per line.)

The text is stored once. Segments are half-open spans in Unicode code points, as in v1
(`…/core/text_references.py`). The document file holds the segments it was cut into, so a
`SegmentRef` resolves from the blob alone, without the configuration.

### D-5 · Change sets are branches; merges are atomic compare-and-swap

- A change set is one branch `refs/heads/change-sets/<change set id>`, started from the
  target branch's head (`main`). It may touch many items (FR-VERSION-4).
- Every ref write is one **reference transaction** (libgit2): lock all refs involved,
  check each holds its expected commit (or does not exist), then update all or none.
  Objects (blobs, trees, commits) are written first and are invisible until a ref points
  at them. So no write is ever half visible, and of two writers expecting the same
  value exactly one wins; the other gets `content_version_conflict` and nothing of it is
  applied. A lock held by another writer is the same conflict.
- Commits to a change set name the head they were made on (`expected head`), so two
  editors never overwrite each other.
- **Merge** names the change-set head the reviewer saw. In one transaction it moves
  `main` from its head to a new merge commit (parents: `main`, change-set head), deletes
  the change-set branch and creates the archive ref
  `refs/dmw/change-sets/<id>/merged`. A commit racing with the merge finds its branch
  gone and fails, so nothing is merged that was not reviewed and nothing is lost.
- The merge is computed item by item (three-way, merge base = common ancestor): an item
  changed on only one side takes that side; changed identically on both sides is fine;
  changed differently on both sides is a **conflict**. Any conflict stops the merge with
  `change_set_merge_conflict`, listing the item paths, and changes nothing. Git's
  line-level merge is never used: merging lines inside a document or a Turtle file can
  give a result nobody wrote. M2 adds a triple-level merge for Turtle items at exactly
  the point where both sides changed one item (`versioning/item_merge.py`).
- Merged commits are never rewritten: DMW has no operation that moves `main` to a commit
  that does not descend from it, and archive refs are never moved or deleted.
- **Scrap** deletes the branch and creates `refs/dmw/change-sets/<id>/scrapped`; reopen
  recreates the branch from it. Send back keeps the branch.

Corpus import in M1 commits straight to `main` with the same compare-and-swap (see
open point P-1).

### D-6 · Segmentation is declarative, versioned configuration

The user describes segment types and how each splits into children. The configuration
is stored in `corpus.json`, so each corpus version fixes its segmentation too. Changing it
re-segments every document from its stored text, in one new version.

```json
{
  "format": "dmw-segmentation/1",
  "document_segment_type": "entry",
  "rules": {
    "entry": {"boundary_pattern": "(?m)^\\d+\\.\\s", "leading_segment_type": "head",
              "repeated_segment_type": "subentry", "trim_whitespace": true}
  }
}
```

- Each match of `boundary_pattern` (a Python regular expression) inside a segment starts a
  new child of `repeated_segment_type`; it runs to the next match or the end. Text before
  the first match becomes the child `leading_segment_type`, if one is declared;
  otherwise it stays only in the parent. With `trim_whitespace`, children's spans shrink
  to exclude surrounding whitespace, and empty children are dropped.
- Types without a rule are leaves. Rules may nest (an RG subentry could split into
  sentences) but may not form a cycle; depth is limited by configuration.
- A flat corpus is `{"format": "dmw-segmentation/1", "document_segment_type": "document",
  "rules": {}}`: the document is one segment.
- **Segment path**, the user-visible reference: the types and ordinals from the document
  down, such as `head`, `subentry.2` or `subentry.2/sentence.1`. The leading child has no
  ordinal; repeated children count from 1. The user's type names make the references
  (FR-CORPUS-2).

v1 stored RG entries as ordered sections with a subentry index
(`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/corpus/revision_encoding.py`,
`…/annotation/entity_normalization.py`), with the split in code; here the split is data.

### D-7 · Import input

JSON Lines, UTF-8, one document per line:

```json
{"key": "3/57", "text": "Head text.\n1. First subentry.", "metadata": {"title": "…"}}
```

`key` is 1 to 200 characters and unique in the input; `text` is not empty; `metadata`
is optional, string to string. Over HTTP the same records arrive as a JSON array, or as a
raw `application/x-ndjson` body. Modes:

- `replace_all`: the input is the whole corpus; documents whose key is missing are
  removed.
- `upsert`: listed documents are added or updated; the others stay.

An import that changes nothing creates no version and returns the current one.

## Provided interface

Exported from `dmw.content` only; build with `build_content_module(settings, connection)`.
Calls are async; Git work runs in a worker thread. "Not found" is always
`resource_not_found` with `details.resource_kind` (`corpus`, `collection`,
`collection_version`, `item_version`, `segment`, `change_set`), the shared code of
module A's records.

| Service · operation | Input | Output | Errors | Idempotent |
|---|---|---|---|---|
| `corpora.create_corpus` | project, name, segmentation, actor | `CorpusOverview` (record, first version) | `segmentation_configuration_invalid`, `invalid_value` | no |
| `corpora.list_corpora` · `corpus` · `corpus_overview` · `latest_version` | project or corpus | records, latest `CollectionVersionRef` | not found | yes |
| `corpora.import_documents` | corpus, `CorpusImportRequest` (records, mode, optional segmentation), optional expected version, actor | `CorpusImportResult`: version, created or not, added/modified/removed/unchanged item IDs | not found, `corpus_import_invalid`, `content_limit_exceeded`, `content_version_conflict` | yes for equal input |
| `corpora.parse_json_lines_import` | bytes | records | `corpus_import_invalid`, `content_limit_exceeded` | yes |
| `corpora.list_documents` | `CollectionVersionRef`, offset, limit | `DocumentListing` (key, `VersionRef`), creation order | not found, `invalid_value` | yes |
| `corpora.open_document` | `VersionRef` | `DocumentVersion` | not found | yes |
| `corpora.open_document_in_version` | `CollectionVersionRef`, item ID | `DocumentVersion` | not found | yes |
| `corpora.open_segment` | `SegmentRef` | `SegmentVersion` (type, span, exact text) | not found | yes |
| `corpora.corpus_of_item` | item ID | the corpus record (for permission checks) | not found | yes |
| `collection_versions.list_versions` · `resolve_version` | collection, limit or commit | `CollectionVersion`s, newest first (first-parent history of `main`) | not found | yes |
| `collection_versions.diff_versions` | collection, from and to commit | `ItemChange`s (path, added/modified/removed, blob IDs) | not found | yes |
| `change_sets.open_change_set` · `commit_to_change_set` · `merge_change_set` · `send_back_change_set` · `resubmit_change_set` · `scrap_change_set` · `reopen_change_set` | change set; expected or reviewed head where it writes; actor, reason | `ChangeSetRecord` (commit: the new head) | not found, `illegal_state_transition`, `content_version_conflict`, `change_set_merge_conflict` | merge, scrap, reopen: a repeat completes a half-recorded one |

HTTP (`dmw.api.routes.content`), all behind module A's session; creating and importing
need `propose_change` in the project, reading needs `read_project`:
`POST /projects/{project}/corpora`, `GET /projects/{project}/corpora`,
`GET /corpora/{corpus}`, `POST /corpora/{corpus}/imports` (JSON),
`POST /corpora/{corpus}/imports/json-lines?mode=…&expected_version=…`
(`application/x-ndjson`, read only up to the byte limit), `GET /corpora/{corpus}/versions`,
`GET /corpora/{corpus}/versions/{commit}/documents`, `GET /content/documents/{version ref}`,
`GET /content/documents/{version ref}/segments/{segment path}`. Change-set routes follow
with reviews (M2/M5).

**Later (outline only):**

| Operation | Milestone | Shape |
|---|---|---|
| `diff_items_by_triples` | M2 | per item kind, an `ItemContentDiff` port: Turtle items give added/removed triples; reformatting gives none (FR-VERSION-7). |
| `run_checks` | M2 | change-set head → module D's check contract → check reports linked to the commit. |
| `record_review_decision` | M5 | merge, send back or scrap with reviewer, time, reason (FR-VERSION-3); stored in the change-set history below. |
| `run_conflict_check` | M5 | changed terms × connected items → findings at levels conflict/check/info, rules as configuration (§6.10). |
| comments and issues | M5 | records in MongoDB pointing at any `VersionRef`, `SegmentRef`, `CollectionVersionRef` or change set. |

## Required interfaces (ports)

| Port | Provider | Smallest interface |
|---|---|---|
| `VersionStore` | pygit2 adapter (here) | write blobs, trees and commits; read a file or blob; list files; diff two commits by file; merge base; first-parent log; atomic multi-ref compare-and-swap. |
| `CollectionRecords`, `ItemLocations`, `ChangeSetRecords` | MongoDB adapters (here, collections `content_collections`, `content_item_locations`, `content_change_sets`) over the kernel's `DocumentCollection` port | insert, find, list, conditional replace on a revision number; indexes created once by `ensure_ready`. |
| Identity and permission | module A, through the API | B receives the acting `UserId`; it never checks permissions itself. |

## Invariants

1. A merged commit, and every blob it reaches, never changes or disappears.
2. Identical document content gives identical bytes and blob ID.
3. Re-importing changes the blobs of changed documents only, plus `corpus.json` if the
   segmentation changed.
4. Following a `VersionRef` or `SegmentRef` gives byte-identical content forever, after
   any later change.
5. A merge applies all items of a change set or none; `main` only ever moves forward.
6. Of concurrent writers expecting the same ref value, exactly one succeeds; the others
   get `content_version_conflict` and leave nothing behind.
7. Every child segment's span lies inside its parent's; siblings do not overlap.

## States and lifecycle

Change set, with the kernel `StateMachine`:

```mermaid
stateDiagram-v2
  [*] --> open: open
  open --> sent_back: send_back
  sent_back --> open: resubmit
  open --> merged: merge
  open --> scrapped: scrap
  sent_back --> scrapped: scrap
  scrapped --> open: reopen
  merged --> [*]
```

- Commits are allowed in `open` and `sent_back`. `merged` is final.
- Record (MongoDB, `content_change_sets`): ID, collection, target branch, base commit,
  state, revision, merged head and merge commit, and a history of
  `{event, actor, at, reason}`. M5's review decisions are these history entries.
- Writes go Git first, then the record, conditional on its revision. Git decides who
  won. If the server stops between the two, the record lags; the next `merge` or `scrap`
  call sees the archive ref and completes the record, so nothing is left half done.

## Configuration

Section `content` in `configuration_defaults.toml`:

| Setting | Default | Range |
|---|---|---|
| `repositories_root_directory` | `data/content-repositories` | a writable directory; keep it short on Windows (D-1) |
| `main_branch_name` | `main` | a valid branch name |
| `committer_name`, `committer_email` | `DMW`, `dmw@dmw.invalid` | not empty |
| `synchronise_writes_to_disk` | `true` | fsync of objects and refs |
| `maximum_import_bytes` | 67108864 (64 MiB) | ≥ 1 |
| `maximum_documents_per_import` | 100000 | ≥ 1 |
| `maximum_document_characters` | 1000000 | ≥ 1 |
| `maximum_segment_depth` | 8 | 1 to 32 |
| `maximum_boundary_pattern_length` | 500 | ≥ 1 |
| `maximum_listed_items` | 500 | ≥ 1, page size cap |

## Quality

- **NFR-2, 4, 16:** see D-2 to D-5. Commit authors are user IDs, never names or e-mail
  addresses, so a mirrored repository holds no personal data.
- **NFR-10:** an import is bounded by its byte, document and size limits. Re-import reads
  every document of the current version once to match keys; at RG's size (tens of
  thousands of small files) that is seconds. A key index can be added later without
  changing the format.
- **Failure behaviour:** unknown libgit2 errors become `content_store_failed` with the
  cause logged; a stored file that does not parse is `stored_content_invalid`. Nothing is
  retried silently. Writes order Git before records: a crash leaves at most an unused
  repository or branch, never a record that points at nothing.
- **Security:** boundary patterns are user input run by Python's `re`, which has no
  timeout; pattern length and document size are limited, and patterns come only from
  project members (P-3).

## Testing

Offline (temporary directories): deterministic serialisation; re-import keeps unchanged
blob IDs; historic references stay exact; all-or-nothing merge and item-level conflicts;
concurrent ref updates and merges from several threads (exactly one wins); RG-like and
flat segmentation (fictional text); merged versions immutable; reference parsing.
With MongoDB (`DMW_TEST_MONGO_URL`, databases `test_content_*`): records and the API.

## Open points

Proposed here, to be numbered in [open-questions.md](../open-questions.md):

- **P-1 · Does a corpus update need review?** M1 commits imports straight to `main`, and
  any member who may `propose_change` may import. Option: every re-import opens a change
  set that a corpus curator merges. The machinery exists.
- **P-2 · Structured input.** M1 splits text by patterns only. Should pre-split input
  (a list of sections per document, as v1 had) be accepted, and segments taken from it?
- **P-3 · Pattern safety.** Run segmentation in a separate process with a time limit, or
  restrict patterns to a safe subset, before untrusted users can define them?
- **P-4 · Segment count rules.** Should the configuration say, for example, "an entry has
  exactly one head", and flag documents that break it at import?
- **P-5 · Version IRIs (NFR-2).** The resolvable IRI form of each reference waits for
  the FAIR details in Q-27.

## Carry-over

None. v1 is cited as evidence only; no carry-over row is needed.
