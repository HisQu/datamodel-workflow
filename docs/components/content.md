# C-B · Project content

Status: draft for M5 · Owner: module B (`dmw.content`) · Container: DMW server ·
Language: Python 3.13

Built (M1): the Git-based versioned item store, change sets as branches with all-or-nothing
merge, and corpus import with user-defined segmentation. Built (M2): the project content
repository with ontology modules, SHACL shapes and competency questions; the triple-level
diff; checks on change sets through module D's check contract ([checks.md](checks.md));
change-set routes. Built (M3, first half): prompts, label lists, steps and Workflows
([workflows.md](workflows.md), D-14); ontology term and slice reads (D-15); corpus search
(D-16); edits based on a version, and triple patches (D-17). Built (M5): review decisions,
the merge rule with acknowledgements, the conflict check over project items and pinned
processes (saved annotation results are not scanned yet, FR-VERSION-5), comments and issues, few-shot
examples, and save as Workflow: specified in [reviews.md](reviews.md). Open: a triple-level
merge (Q-41).

## Responsibility

Keep every versioned item of a project in Git, so that every version is fixed and every
reference to it opens exactly the content it named.

## Satisfies

FR-CORPUS-1 to 4, FR-MODEL-1 to 4 and 8 (storage, and checks through D), FR-VERSION-1, 2,
4 and 7; FR-VERSION-3, 5 and 6 (with [reviews.md](reviews.md));
NFR-2, NFR-3, NFR-4, NFR-16 (identity and versions); NFR-10 for its part (limits).

## Owns

- The Git repositories under `content.repositories_root_directory`, and every ref in them.
- The record of each **collection** (one Git repository: a corpus, or a project's
  content), the **item location index**, the **change-set records** and the **check
  runs** of change sets, in MongoDB.
- The on-disk formats `dmw-corpus/1`, `dmw-corpus-document/1`, `dmw-segmentation/1`,
  `dmw-project-content/1`, `dmw-ontology-module/1`, `dmw-shapes/1` and
  `dmw-competency-question/1`.
- The item kinds `ontology_module`, `shapes`, `competency_question` and `few_shot_example`
  ([reviews.md R-6](reviews.md#r-6--few-shot-examples-become-an-item-kind)). Module A stores
  these names in curator assignments and never interprets them.
- Review decisions, conflict check runs, comments and issues ([reviews.md](reviews.md)).

Not owned: who may do what (module A decides; the API checks before calling B), how
checks run (module D, behind the check contract), extracted data (module D).

## Decisions

### D-1 · One bare repository per collection

```
<root>/<collection id>.git      one per corpus, and one for each project's content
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
| `VersionRef` (kernel) | `<item id>@<blob id>` | the exact bytes of one item version | a document, an ontology module, a shapes graph, a competency question |
| `SegmentRef` (kernel) | `<item id>@<blob id>#<segment path>` | one segment in that document version | text evidence for annotations and extractions |
| `CollectionVersionRef` (kernel) | `<collection id>@<commit id>` | the whole collection at one commit | "corpus version 7", "data model version 12", what a Thread or check ran on |

An item reference names the **blob**, not the commit, because:

- The blob ID is the hash of the content. Equal content gives an equal reference in every
  collection version, so "unchanged documents keep their hashes" holds for references too
  (FR-CORPUS-3), and a reader can verify the bytes against the reference (NFR-4).
- Resolving needs no path and no history walk, and renames cannot break it (NFR-16).
- What a result was made from in context (which corpus or data model version) is a separate,
  explicit fact: a `CollectionVersionRef`. Mixing both into one reference would make
  equal content look different.

A blob ID alone does not say which item it belongs to. Each item file carries its item
ID, and resolution checks it, so `<item A>@<blob of item B>` is "not found", never B's
content. Every handed-out reference names a blob reachable from a ref DMW never deletes
(main, an open change-set branch, or an archive ref, D-5), so Git's garbage collection
cannot remove it.

### D-3 · Items, files and stable IDs

- An item's ID is an `ItemId` (UUIDv7), given once when the item is created.
- Its file path follows from its kind and ID only:
  `<kind directory>/<last two hex digits>/<item id>.<suffix>`. A rename changes the
  item's display name (a document's `key`, a module's `name`), never its path or ID. The
  two-digit shard comes from the random end of the UUID; it keeps Git trees small, so one
  changed item rewrites one shard of about 1/256 of its kind (FR-VERSION-2).
- Re-import matches input to documents by `key`: same key, same item.
- The item location index (MongoDB) maps `item id → collection id`, so a bare
  `VersionRef` resolves without context. It is written before the commit that introduces
  the item, so a committed item is always locatable. An index entry without a commit is
  harmless: resolving it finds no blob.
- The same index finds a document's latest version from its ID alone: its corpus, then
  the file at that corpus's `main`, read from the tree without listing the corpus.

Corpus tree at each commit:

```
corpus.json                          format, collection ID, segmentation configuration
documents/<shard>/<item id>.json     one file per document
```

### D-4 · Deterministic serialisation

All JSON files are written in the readable layout (Q-133 (b),
`dmw.kernel.json_forms.readable`): UTF-8, sorted keys, two-space indent, a container of
scalars on one line when it fits in 100 columns, non-ASCII characters as they are, one
trailing newline. No timestamps or import metadata go into item files. So identical
content always gives identical bytes and the same blob ID, and only changed items get
new hashes (FR-CORPUS-3). `just check-json-layout` holds every tracked item file to this
layout.

- **Format markers.** Every JSON item kind names its schema in `format`
  (`dmw-corpus-document/1`, `dmw-step/2`, `dmw-artifact/1`, …). The layout is not part of
  that schema: it is part of the item version. A layout change gives every item file a new
  blob ID, so it comes only with a migration that rewrites every item through the writer
  and repins every seed, as Q-133's did on 2026-10-25 (item versions written before it
  were sorted two-space JSON with every member on its own line).
- **Digests over JSON values** (every module, Q-133). A stored digest of a JSON value is
  `sha256-jcs:` and the hexadecimal SHA-256 of its RFC 8785 bytes
  (`dmw.kernel.json_forms.jcs_digest`); its type `JcsDigest` refuses any other prefix.
  `sha256:` stays the SHA-256 of bytes as they are: a file, a text, an N-Quads package. A
  future form gets a new prefix. Each record's spec names its JSON digests; here: a source
  scope's digest is the `sha256-jcs:` of its unit references in order. Document text is stored exactly as given: no Unicode or
line-ending normalisation (v1 kept exact text too:
`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/core/text_references.py`).
RDF items have their own canonical form (D-9).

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
  give a result nobody wrote. Q-41 decides automatic merging for disjoint changed terms
  and per-term resolution otherwise; remaining implementation is tracked separately. The
  seam is the conflict branch in `versioning/item_merge.py`.
- Merged commits are never rewritten: DMW has no operation that moves `main` to a commit
  that does not descend from it, and archive refs are never moved or deleted.
- **Scrap** deletes the branch and creates `refs/dmw/change-sets/<id>/scrapped`; reopen
  recreates the branch from it. Send back keeps the branch.
- **A project's start** is `refs/dmw/start` in its content repository, written once and
  never moved (`services/process/project_starts.py`): the first commit of a project started
  with the DMW library, or the version its creator's own load ended at, such as a seed's
  (ADR-0037 D2). Version labels count from it (ADR-0033, I-7).

Corpus import commits straight to `main` with the same compare-and-swap (Q-30).

### D-6 · Segmentation is declarative, versioned configuration

The user describes segment types and how each splits into children. The configuration
is stored in `corpus.json`, so each corpus version fixes its segmentation too. Changing it
re-segments every document from its stored text, in one new version; a change that comes
with an import makes that same one version. The corpus response carries the
configuration of its latest version, so a replacement can start from it.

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

- `boundary_pattern` is an **RE2** regular expression (Q-32): matching takes time linear
  in the text for every pattern, so no pattern can hang the server. RE2 has no
  lookarounds or backreferences; a pattern using them is rejected on save with
  `segmentation_configuration_invalid`, RE2's reason and the alternative below.
- Each match inside a segment starts a new child of `repeated_segment_type`: at the named
  group `start` if the pattern has one and it took part in the match, otherwise at the
  match. `(?m)(?:^|; )(?P<start>\S)` starts a child at each line and after each "; ",
  where Python would need a lookbehind. A child runs to the next child's start or the
  parent's end. Text before the first child becomes the child `leading_segment_type`, if
  one is declared; otherwise it stays only in the parent. With `trim_whitespace`,
  children's spans shrink to exclude surrounding whitespace, and empty children are
  dropped.
- Patterns match the whole document text bounded to the parent's span, so `^` and `\b`
  see the real line and word starts inside nested segments. The text is encoded to UTF-8
  once per document; offsets are converted back to code points.
- Types without a rule are leaves. Rules may nest (an RG subentry could split into
  sentences) but may not form a cycle; depth is limited by configuration.
- A flat corpus is `{"format": "dmw-segmentation/1", "document_segment_type": "document",
  "rules": {}}`: the document is one segment.
- Frontend display partitioning lives in `frontend/src/api/content/documentSegments.ts`:
  `partitionDisplaySources` is shared by the ordinary tree and graph adapters. Children
  replace only the text they cover; parent prefixes, gaps and suffixes keep whitespace
  and their original document-wide code-point offsets. Each code point appears once.
  `segmentPath` retains source identity for names, links and ancestry. Split parent pieces
  have a deterministic `displayKey` from source path and piece start; leaf consumers may
  use the source path. `continuation` marks later own pieces: source summaries and asides
  attach to the first piece only. `DocumentParts` and `placeEvidence` use piece keys for
  rendering and per-piece UTF-16 geometry. Search's whitespace-stripping own-text policy
  is intentionally separate.
- **Segments from the input** (Q-31, built in MVP 2): a configuration with
  `"source": "input"` and empty `rules` cuts nothing. Every imported document then carries
  its own tree (D-7), which is stored exactly as given. The default `"source": "rules"`
  refuses documents that carry a tree, since a later rule change would re-cut it. Changing
  to `input` keeps the stored trees of documents not in the import (their top segment must
  have the new `document_segment_type`); changing back to `rules` re-cuts them.
- **Segment path**, the user-visible reference: the types and ordinals from the document
  down, such as `head`, `subentry.2` or `subentry.2/sentence.1`. The leading child has no
  ordinal; repeated children count from 1. The user's type names make the references
  (FR-CORPUS-2).

v1 stored RG entries as ordered sections with a subentry index
(`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/corpus/revision_encoding.py`,
`…/annotation/entity_normalization.py`), with the split in code; here the split is data.

- **Key forms** (`key_forms`, optional): other ways people write a document's key, each two templates over the same named numbers, such as `{"short": "{volume}/{entry}", "key": "1{volume:2}{entry:5}"}`: RG writes entry 58 of volume 3 as `3/58` for the key `10300058`. In `short`, `{name}` is a number and whitespace may stand around other characters; in `key`, `{name:N}` is the number padded to N digits. The one search finds a document first when the whole query is its key, in full or short (`by_key`), and the Documents reference field takes one (CO-14). An empty list is not written, so a corpus without forms keeps its bytes.
- **Names of segment kinds** (`segment_labels`, optional; Johannes, 26 Nov 13:28 and 13:40): the corpus's own name for each kind of segment, one per language, such as `{"subentry": [{"language": "de", "text": "Regest"}]}`. The web app names a part by it in the reader's language (then the base language, then English), else by its type. A name for a kind the rules never make is refused. Not written when empty.
- **Citation forms** (`citation_forms`, optional; same decision): ways people cite one part of a document, each `{"short": "{document}<separator>{segment}", "first": N}` (`content/domain/segment_citations.py`). `{document}` is any written key, in full or in a key form; the number counts the document's parts by its rule: `first` is the leading part (the head) if the rule has one, each number after it the next repeated part. RG Online numbers a Petentenvita's head 0 and its regests from 1 (`RG/10/1234/0`, `11001234-1`), so RG declares `{document}/{segment}` and `{document}-{segment}` with `first: 0`. The one search finds the cited document first, with that part as the hit's unit, which it opens (`services/corpus/corpus_keys.py`); a number no part has finds nothing by key. Only a corpus whose rules part the document declares them. Not written when empty.

### D-7 · Import input

JSON Lines, UTF-8, one document per line:

```json
{"key": "3/57", "text": "Head text.\n1. First subentry.", "metadata": {"title": "…"}}
```

`key` is 1 to 200 characters and unique in the input; `text` is not empty; `metadata`
is optional, string to string, stored as given (a converter's page map stays JSON text in
one value). For a corpus whose segments come from the input (D-6), each record also
carries `segments`, the root of its tree in the stored form (D-4). The import checks it
against the text and refuses it with `corpus_import_invalid`, naming the key, the segment
path and the problem: the root has `document_segment_type`, no ordinal and spans the whole
text; every child lies inside its parent, after its previous sibling, and is not empty;
only a first (leading) child may go without an ordinal; ordinals count per type among
siblings from 1, in text order; the depth stays within `maximum_segment_depth`
(`…/corpus/input_segments.py`). Over HTTP the same records arrive as a JSON array, or as a
raw `application/x-ndjson` body. Either can carry a new segmentation (D-6): a field of the
JSON body, or the query parameter `segmentation` (the configuration as JSON text) next to
the JSON Lines body. Modes:

- `replace_all`: the input is the whole corpus; documents whose key is missing are
  removed.
- `upsert`: listed documents are added or updated; the others stay.

An import that changes nothing creates no version and returns the current one.

### D-8 · The project content repository and its item kinds

Each project has at most one project content collection (kind `project_content`),
created with its first change set, or opened empty for a free Thread (`POST
/projects/{project}/content`, as built 2026-10-26). A partial unique index on the project ID keeps it
one; a creator that loses the race uses the winner's and leaves an unused repository.

```
project-content.json                              format, collection ID
ontology-modules/<shard>/<item id>.ttl            one OWL module (dmw-ontology-module/1)
shapes/<shard>/<item id>.ttl                      one SHACL shapes graph (dmw-shapes/1)
competency-questions/<shard>/<item id>.json       one competency question
```

| Item kind | Content | Display name |
|---|---|---|
| `ontology_module` | an RDF graph: classes, properties, axioms, and individuals if the module holds examples | `name` |
| `shapes` | an RDF graph of SHACL shapes, plus the inference its checks use (`none` or `owl_2_rl`, default `none`) | `name` |
| `competency_question` | question text, optional SPARQL, optional example answer, optional expected result, tags, inference (default `owl_2_rl`) | the question |

- Standard modules a project builds on (FR-MODEL-8) are ontology modules like any other,
  so they take part in every check. `owl:imports` is not followed: DMW never fetches
  ontologies from the network, so an imported module must be added as an item.
- Default inference differs by kind on purpose. Shapes usually check what the authors
  wrote ("every class has a label"); inference would add facts nobody wrote. Competency
  questions usually ask about instances through the class hierarchy, which needs
  inference (Q-4).
- Prompts, label lists, steps and Workflows joined in M3 (D-14); few-shot examples in M5
  (`few-shot-examples/`, [reviews.md R-6](reviews.md#r-6--few-shot-examples-become-an-item-kind)).
  Nothing else changed.

### D-9 · RDF items are stored in canonical Turtle

An ontology module or shapes graph is stored as its **graph**, not as the text that was
uploaded. The upload is parsed, its blank nodes are labelled canonically, and the graph
is written in one fixed Turtle form. So identical graphs always give identical bytes and
the same blob ID: reformatting, reordering or relabelling blank nodes changes nothing,
not even the file (FR-VERSION-7, NFR-4). Turtle rather than N-Triples, because a mirrored
repository is read by people and by tools (Protégé, ODK; FR-VERSION-8); the canonical
Turtle is still valid input to any RDF parser.

```turtle
# dmw-ontology-module/1
# item_id: 0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a
# name: Fictional core

@prefix ex: <http://example.invalid/fictional#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

ex:Monk a owl:Class ;
    rdfs:label "Monk"@en ;
    rdfs:subClassOf ex:Person , [
        a owl:Restriction ;
        owl:onProperty ex:livesIn ;
        owl:someValuesFrom ex:Monastery
    ] .
```

- **Header:** comment lines with the format, the item ID (checked on resolution, D-2), the
  name and, for shapes, `inference`. Parsers ignore comments, so the file stays plain
  Turtle.
- **Prefixes:** exactly those the upload declared, sorted. An IRI is written as a
  prefixed name only when its local part is a plain name (letters, digits, `_`, `-`);
  otherwise in full.
- **Canonical blank nodes:** the triples that share blank nodes form a *blank-node
  component* (an OWL restriction, a list, an `owl:AllDisjointClasses` axiom). Each
  component is canonicalised on its own with RDFC-1.0 (W3C), and its labels are derived
  from the SHA-256 of its canonical N-Triples. A component's labels therefore depend on
  that component only: editing one restriction never relabels another. Canonicalising a
  whole graph at once would: pyoxigraph's `Dataset.canonicalize` warns that its labels
  "depend on the current shape of the graph" and are "not suitable for diffs".
- **Order:** subjects, then predicates (`rdf:type` first, as `a`), then objects, each by a
  fixed term order (IRIs, then blank nodes by canonical label, then literals). A blank
  node used once as an object, and not part of a cycle, is written inline as `[ … ]`; a
  well-formed `rdf:List` as `( … )`; other blank nodes get short labels in order of
  appearance.
- **Literals** keep their exact lexical form and datatype (`"01"^^xsd:integer` stays
  `"01"`); strings use `\"`, `\\`, `\n`, `\r`, `\t` and `\uXXXX` escapes for other
  control characters.
- **Not kept:** comments, layout and blank-node labels of the upload. The diff and the
  stored item say how many triples were stored. Comments meant for readers belong in
  `rdfs:comment`.
- **Rejected** (`rdf_syntax_invalid`, with line and column): Turtle that does not parse,
  relative IRIs (there is no base), RDF 1.2 triple terms and directional language
  strings. An empty graph is allowed.
- Parsing and RDFC-1.0 go through the `RdfSyntax` port (pyoxigraph); components, labels,
  N-Triples text, the Turtle writer and the diff are DMW code over its own term types, so
  the library can be replaced (NFR-12). RDFC-1.0 is exponential only on
  graphs with many indistinguishable blank nodes; item size and triple limits bound it.

### D-10 · Competency questions

Competency questions live in DMW (Q-23). File `dmw-competency-question/1`, canonical JSON
(D-4):

```json
{
  "example_answer": "Gerold Erdacht lived in the fictional abbey of Sonstwo.",
  "expected_result": {"kind": "at_least_one_solution"},
  "format": "dmw-competency-question/1",
  "inference": "owl_2_rl",
  "item_id": "0192f0c1-…",
  "question": "Which monks lived in which monastery?",
  "sparql": "PREFIX ex: <http://example.invalid/fictional#> SELECT ?monk ?monastery WHERE { ?monk a ex:Monk ; ex:livesIn ?monastery }",
  "tags": ["people", "places"]
}
```

- `question` is required. `sparql`, `example_answer` and `expected_result` are optional;
  an expected result needs a query. `example_answer` is text for people, as in the CQ
  Manager, and is never compared.
- `expected_result` makes the check pass or fail: `{"kind": "boolean", "value": true}`
  for `ASK`; `{"kind": "at_least_one_solution"}`; or `{"kind": "solutions",
  "variables": [...], "rows": [[...]]}`, the exact multiset of solutions, terms in
  N-Triples syntax and `null` for unbound. **As built (H-01, 28 Oct):** without one, or
  without a query, the question is `not_checked`: it runs if it has a query and reports
  its count, but never passes. Every question of a version is a check, with a query or not.
- `test_data` (optional, left out of the file when unset; X-05): the item ID of a few-shot
  example with `expected_violations`, the test data the question is asked over alone with
  the model, so its expected answer rests on fixed data. A few-shot example's
  `expected_violations` (optional, likewise) makes it test data: `[]` means it must conform;
  each `{"focus": "<iri>", "rule": "sh:…ConstraintComponent"}` is a violation it must
  trip. Test data is checked alone (checks.md), and test data that must fail never counts
  as an example a step learns from (`ExampleEligibility`).
- Tags are sorted, unique and trimmed. The query is not parsed on save: the check engine
  decides what SPARQL it accepts, and an invalid query is reported by the check.
- **As built, edited by hand** (23 Dec, PRV-187): Edit on its page opens "Edit an item" with a form
  for its words, example answer, tags, query, reasoning, test example and expected answer. An exact
  result is edited row by row, each cell as the term is stored, with its reading beneath; the check,
  not the save, says of a cell that it is no term. What it asks, its origin
  and its folded questions are saved as stored.
- Importing the CQ Manager's export once (Q-23) produces these items through a curator-reviewed change set.

#### As built: CQ Manager import (FR-MODEL-3, C-7; 2026-10-20)

The implementation brief authorizes a one-time import through the existing review
machinery. `POST /api/projects/{project_id}/content/competency-question-imports`
accepts the frontend CSV download and an explicit `export_date`. It requires
`propose_change`, validates the entire export, then proposes ordinary project item
creates. It never merges or writes the imported questions to main.

The CSV must include question text and original ID. Optional example answer, tags
and SPARQL map to the existing item fields. The frontend download currently omits
SPARQL; an optional `SPARQL` column supports a separately prepared snapshot.
`provenance` is optional on existing questions and versioned with imported ones:
source system (`CQ Manager`), export date, original ID, and other exported columns.
Source authors, ratings and status text do not become DMW review decisions.

Original IDs already in main or open/sent-back proposals are skipped. A repeated
export returns null and opens no proposal. Existing IDs are never overwritten by
later exports. A scrapped proposal can be imported again. The server handles batch
identity checks because the current tool sandbox proposal contract targets one item.
See [the source pins, format and client](../../tools/cq-manager/README.md).
Tests cover native CSV mapping, optional SPARQL, provenance round trips, malformed
input, authorization, no direct main write, curator merge and repeated imports
before and after merge. Only invented data is used.

#### As built: folding questions in a review (D6 fold; 2026-11-03)

Johannes, 2026-11-03: "Consolidate in DMWs review for now, we can still attach the CQ
manager later with daniels help". Built provisionally, awaiting acceptance: folded
questions are remembered on the question kept, so a CQ Manager re-import doesn't bring
them back.

- `POST /api/content/change-sets/{change_set_id}/folds` takes `reviewed_head`, `keep`,
  `fold` (item IDs), optional new `question` words, an optional `comment` and a
  `client_key`. It answers with the change set's ID and its new `head`; the review reads
  the change set again. It is a Thread route: it acts only through module C's step.
- It acts through the Thread step that decides the change set (ADR-0026-D6). Module C
  refuses it with `illegal_state_transition` unless that `review_change_set` step waits
  (reason `step_not_answerable` where a step decides the change set, as for every decision by
  the review routes: one answer, whatever its Run's state),
  and with `permission_denied` unless the caller curates every question kept or folded.
  The step keeps waiting and takes answers on the new head. The Run gets no entry: B's
  commit records the fold, with its author and a message naming the questions.
- Any question at the head may be kept or folded: those the change set adds, and those
  on its base. A fold is one commit (G-C1's `commit_item_edits`), and the checks run
  again. The kept question takes the new words, if any. Each folded question is removed,
  so a draft leaves the diff and a base question shows as removed.
- The kept question's optional `folded` list records each folded question's item ID,
  words and `provenance`. A folded question's own `folded` entries move along. The list
  is written only when it is not empty, so every stored question keeps its bytes. It is
  history: a later edit of the question keeps every entry, even one that never read it.
  The same holds for a question's `provenance`: an edit without one keeps the stored one.
- The import counts the original IDs in `folded` as present.
- `invalid_value` names the field: `fold` when nothing else is folded, the kept question
  is folded too, or an ID repeats; `keep` or `fold` for an ID the head doesn't hold, or
  an item that is no competency question; `question` for blank words.
  `content_version_conflict` means the head moved.

### D-11 · One combined version

A commit of the project content repository is **one data model version**: every ontology
module, shapes graph and competency question at that commit, named by one
`CollectionVersionRef`. A change set that edits a module, its shapes and a question is
reviewed, checked and merged as one (FR-VERSION-4). Checks always run on the whole data model
at a head, never on one item alone, because a change to one module can break a shape or
question elsewhere.

A proposal may carry a `client_key` (1 to 200 characters), also accepted by
`POST /projects/{project_id}/content/change-sets` and the MCP `propose_change_set` tool.
The key is unique within the project and caller. Persist it before the first attempt and
retry with the same payload and actor. The installation's `process_checks` alone may differ: a
version that was the last in one release is an earlier one in the next (ADR-0037, amendment 4),
and a head that holds its check run and its conflict check keeps both, a run without the process
checks included. Omitting it keeps the existing new-proposal behavior.
Keys remain reserved after merge or scrap; a completed retry returns the current view of
the original change set, without adding edits or rerunning checks; its `written_head` is
null, as the repeat wrote nothing (D-17).

The change set keeps its last keyed write as `last_keyed_commit`: the key, the head the
write left and its author. A key is anyone's to give, so a caller resuming its own writes
takes that write as its own only if it is the author; records kept before 8 Dec have no
author and are taken as no one's (Johannes, 8 Dec 17:24).

A unique Mongo index reserves the change-set ID and base before its Git branch is made.
Recovery uses that reservation to finish a missing branch, initial commit or check run; the
check run only while the change set is open.
Git compare-and-swap admits one initial commit even for concurrent retries. Empty initial
proposals are marked complete too. A transient Git lock conflict may be retried with the
same key. Permission checks still run at each HTTP or MCP call. This uses the creation
path itself; an origin lookup would leave a race between lookup and creation.

A change set whose keyed proposal is not ready takes no commit but the proposal's own
first write; another writer's commit on it gets `content_version_conflict` with
`proposal_ready: false`. An edit that would change nothing adds no commit and never
reaches this rule. A retry admits the proposal's first write only while the change set,
read again, is open for commits, and never makes its branch again once scrap or merge
closed it. The process ontology move leaves such a change set to its proposal's retry.

### D-12 · Triple-level diff

The diff of a change set compares the merge base of `main` and the change-set head with
that head, item by item (`ItemChange`, as in M1), and adds a content diff per item kind
(the `ItemContentDiff` seam):

- **RDF items:** both versions are parsed and canonicalised (D-9). Because a blank-node
  component's labels depend on its content only, equal components give equal triples,
  so the diff is a plain set difference: `added_triples` and `removed_triples`. A changed
  restriction shows as its old component removed and its new one added: one axiom out,
  one in. Reformatting or relabelling shows nothing.
- **Touched terms:** every IRI in an added or removed triple, except the W3C vocabularies
  RDF, RDFS, OWL, XSD and SHACL, and the shared annotation vocabulary SKOS: a new
  `skos:definition` changes the annotated term, not `skos:definition`. This is the input of
  M5's conflict check (§6.10).
- **Competency questions:** the names of the fields that changed.
- **Process definitions:** the names of the fields that changed. The review shows the text
  fields of prompts, skills and artifacts as a line diff of the two versions, computed in
  the web app from both item versions.
- Triples are listed in N-Triples syntax, at most `content.maximum_listed_diff_triples`
  per item and side; the counts are always complete.
- A blob the store wrote itself parses back to the same graph, so a diff never fails on
  stored content; if it does, that is `stored_content_invalid`.

### D-13 · Checks on change sets

- B builds one check request from the change-set head: every ontology module as data model,
  one shapes check per shapes item, one query check per competency question with a query,
  and the consistency checks. Check IDs are the items' `VersionRef`s, so a result names
  exactly what it checked. Every few-shot example's output graph is data (M5); extracted
  data joins in M6.
- B calls D's `CheckEngine` (the contract in [checks.md](checks.md), in the kernel so B
  never imports D) and stores the report as a **check run**: change set, commit, time,
  report. Runs are kept, newest first; the change set shows the run for its current head.
  A check run and a conflict check are stored only while their change set is open (#329):
  one that ends after a merge or scrap stores nothing, a request for it is refused, and a
  write it followed still stands. The record is read right before each store, so a close
  inside that one read still lets it through; a closed change set's other findings stay as
  they closed.
- Checks run when a change set is opened with changes, after every commit that changes
  something, on resubmit, and on request. A proposal's edits are validated before the
  change set opens, so an invalid proposal leaves nothing behind. If the server stops between a commit and its run, the head
  has no run; the change set shows "not checked" and the run can be requested. A stop
  between the check run and the conflict check leaves the head half checked; a keyed
  proposal's resume, B's own or a tool turn's, checks it in full while the change set is open.
- Which process checks a proposal's own run holds is `ProcessChecks`: as the change touches them
  (the default), left out and said so, or always. Only the installation's load of its library
  may choose (`installation.loads_own_library`); commits, a resubmit and a request take the
  default.
- A head checked again is checked no less, in every project: where its latest run has a process
  report, the default reads the process graph again, whatever the change touches.
- A logically inconsistent data model blocks a merge: a failing consistency check at the head
  refuses it with `merge_blocked_by_inconsistency`, and no acknowledgement overrides it. So
  does a shapes violation the change set brings that its base did not have
  (`merge_blocked_by_shape_violations`, Q-40 revised 29 Oct); one the base already has does
  not. A head no check ran on blocks too (`merge_blocked_unchecked`) until it is checked;
  a merge asked on it starts its checks ([reviews.md](reviews.md)). Other failing or not-runnable checks do not block; the merging curator
  acknowledges them, and the acknowledgement is recorded with the merge
  ([reviews.md R-3](reviews.md#r-3--inconsistency-and-new-shapes-violations-block-a-merge-other-open-findings-need-an-acknowledgement-q-40), Q-40).
- The conflict check runs on the same head right after every check run
  ([reviews.md R-5](reviews.md#r-5--the-conflict-check-fr-version-5-requirements-610)).
- **Readiness of a merged version** ([ADR-0045](../adr/0045-data-model-ready-by-example.md),
  I-216). `GET /projects/{id}/content/ontology/checks` returns it as `readiness`, computed
  from the version's check report the same call holds; nothing is stored
  (`data_model_readiness.py`, its rules in `readiness_cases.py`). Its cases are the version's own isolated examples and the
  questions asked over them:
  - a positive example (`expected_violations: []`) must pass its test data check and be
    admitted as instance data is (terms gate, reasoning, shapes on the closure);
  - its evidence is rehearsed: its input text, as the quote, must be found in the passage
    its `source` names (a `SegmentRef` in a corpus of the version's own project), by
    module C's anchoring, the one a submission's evidence goes through
    (`span_anchoring.py`, injected as `QuoteAnchoring`); and each question asked over the
    example is asked again over its admitted output, in the admission's own run with the
    version's context graphs (`InstanceDataService.check`, `questions`). A misquote or a
    question failing there fails. A source outside the project's corpora reads alike
    whether the document is another project's or does not exist: not anchored,
    `not_checked`. A source version not found, or a store that cannot be read, is
    `cannot_run`. An example naming no passage, or a composition without module C, is
    `not_checked`. A `not_checked` case that people can resolve says how (P-B): name the
    passage as the example's source in a new version, or import the source's document;
  - a negative example must report exactly its violations;
  - a question must give its expected answer; one naming an example the version lacks
    cannot run; a zero-answer question passes as a negative test. A witness question
    expects exact rows, every value bound, that the same question over the data model
    without the example's triples does not give (`answers_without_data`); else the case
    says the data model alone already answers it;
  - each own shapes item must name only classes and properties the terms gate admits
    (`shape_term_references.py`).

  The verdict is `fail` if a case fails, else `cannot_run`, else `not_checked` (not
  exercised) while a case is not checked or there is no positive example, no question
  recovering its declared rows over one, or no rehearsal; else `pass`, ready for these cases
  only. It blocks no merge. A version's verdict is kept in memory once computed (it reads only
  exact inputs); one with a case that could not run, or a source outside the project's
  corpora, is computed again.

### D-14 · Process definitions (M3)

The four kinds of [workflows.md](workflows.md) W-1, in `dmw.content.process`:

- **Content models:** `PromptContent`, `LabelListContent`, `WorkflowContent`, and
  `StepContent`, which wraps the step's `definition` (agent or human): the definition's own
  `kind` field is `agent` or `human`, so the item kind `step` sits one level up. Files hold
  the definition's fields (W-3), not the wrapper.
- **Files:** canonical JSON (D-4) for label lists, steps and Workflows; the prompt format of
  W-2 for prompts. Reading tells the kind from the file (`item_files.py`), as for RDF items.
- **Prompt placeholders:** `{name}` is a placeholder; `{{name}}` is the text `{name}`; any
  other `{{` is a literal `{` (W-2).
- **Checks at every commit** (W-12, `definition_rules.py`): within one definition by the
  Pydantic models (placeholder sources, outputs, capabilities, Workflow keys and back-references);
  across items after planning a commit, so a step may pin a prompt the same commit writes.
  All problems are listed together in `definition_invalid` with their `edits.<n>.content…`
  paths.
- **Step catalogue port** (`StepCatalogue`): tool names and what they submit, selector
  versions, compaction methods and their parameter checks. Injected at composition; until
  module C's preparation and the MCP endpoint declare them, `dmw.threads.M3StepCatalogue`
  lists the M3 set.
- `label_list` selectors take `include_guidelines` as a boolean and `include_examples` as
  `all`, `matching_subject` or `none`, as in W-8's example.

### D-15 · Ontology reads (M3)

`ontology.search_terms`, `ontology.terms` and `ontology.slice` read every ontology module of
one data model version (optionally only some modules) as one graph. A term is an IRI typed as a
class, property or individual in any module; its card gathers labels (`rdfs:label`,
`skos:prefLabel`), a definition (`skos:definition`, IAO's definition, `rdfs:comment`),
parents, domains and ranges from all modules. Search matches labels and IRIs, ignoring
case, exact labels first. A slice holds the terms' triples with the blank-node structures
they reach (whole axioms), widened by depth through parents, children and domain or range
properties (mcp-endpoint.md, Tools). The parsed modules of the four most recent versions
stay in memory; versions never change.

*Amended 2026-10-27 (ontology slice package).* Every walk goes through one **schema graph**
per data model version (`content/ontology/schema_graph.py`), built once and cached with the parsed
modules: typed, directed edges for `subclass_of`, `subproperty_of`, `domain`, `range`,
`restricts` and `restricts_to` (an `owl:Restriction` under `rdfs:subClassOf` or
`owl:equivalentClass`), `instance_of`, `inverse_of` and `equivalent_to`, with `owl:unionOf`
and `owl:intersectionOf` read to their named members and `owl:Thing` never an end. A slice
may name the **relations and direction** to widen by instead of the default (parents and
children, and properties by domain or range), and may **connect** the requested terms: the
shortest path of at most four edges between each pair, through narrow terms first (each step
into a term costs more the more edges it has). The result lists the schema edges among its
terms and the connecting paths. This is the modelling agent's neighbourhood read; there is no
second one.

### D-16 · Corpus search (M3)

Amended 2026-10-27 by [ADR-0034](../adr/0034-one-search-mongodb-search-by-default.md) (Proposed).
`corpus_search.search(corpus versions, query, segment type, limit)` is DMW's one search: every
caller, over one corpus version, a selection or all of a project's corpora (F20, F31). The
query is Simeon's v1 syntax, parsed by his parser, carried over into v2 as it is
(`content/search/query_language/`, CO-12), and read once into a typed query
(`content/search/query.py`): words are all required and a bare word matches the words it
starts, `"…"` is a phrase of whole words, `OR` separates alternatives (`AND` binds tighter), and `word~1` or `word~2` is fuzzy. **A document
matches when an alternative's every term occurs in it, in any segments; a phrase stays within
one segment** (as v1; this replaces the earlier rule of every word in one segment). With a
segment type, only segments of that type count. A hit is a document, with the segment where it
matches most and a snippet with its matches as character spans, found the same way for every
engine. With a hit unit (#218, built provisionally: documents stay the default), a hit is one
segment of a kind that repeats, with the segment that leads it as context, and the words must
hold in that pair (the guide's SG-9). A hit's unit is what it opens and what a Run started from
it works on: the unit searched for, or the part a citation names (`citation_forms`). A hit is
its corpus version, its document and its unit, so a cited unit the words match too is listed
once, as the citation's.
How it is built, ranked, run and measured: [the search guide](content-search.md).

The engine sits behind the `CorpusSearch` port and is an installation setting,
`content.search_engine`:

- **`mongodb_search`, the default:** MongoDB Search (`$search`), served by `mongot` beside
  `mongod`, Simeon's mapping from his package (`text` on word starts, phrase and `text` with
  `fuzzy.maxEdits` on whole words, `compound.must` and `compound.should`). One projection collection holds a record per corpus and document blob
  (its segments' own texts, by type too, and the versions holding it); one index ranks every
  corpus together.
- **`sqlite_fts5`, light mode:** one SQLite FTS5 file per corpus under
  `content.search_index_directory`, a row per document (and per segment type), without fuzzy
  words: the API refuses them with `invalid_value`, naming the feature. Several corpora are
  merged by reciprocal rank (k = 60).

The start commands' `--light` option sets `sqlite_fts5`; nothing else chooses. A version is
prepared ahead of its searches, in the background: at the server's start, when it becomes
current, or when a search first meets it, which then answers at once that the index is being
prepared ([the search guide, SG-8](content-search.md#sg-8--nobody-waits-for-an-index)). A
document blob indexed for one version is reused by every other.
Each segment's own text (what no child covers) is indexed once. User input never reaches an
engine as its own syntax. The indexes hold nothing that is not in the repositories. Entry
keys and titles (`CorpusEntryIndex`, for pickers) stay in the SQLite file in both modes.

**Memory: Johannes's override.** The default runs `mongot`, a Java process. The bench saw about
0.9 GiB without a limit; Java sizes its heap from the container's limit, and every DMW stack
sets 1 GiB, under which it measured 212 to 452 MiB (README, requirements). Plan 1 GiB.
That goes against NFR-10 and `rule:native-low-memory`; Johannes chose it for this one
component: "we use simeons version as default with options to add to the command to get the
light version instead" ([F31](../decisions-frontend.md#f31--starting-work-opens-the-thread-view-not-a-modal-form),
[his words](../sources/johannes-intent-2026-10-27-frontend.md#simeons-search-as-the-default-sqlite-as-the-light-mode-f31)).
Light mode keeps the native path.

#### As built: one search (P6, 2026-10-27)

- `GET /projects/{project}/search?query=&corpus=&version=&segment_type=&limit=` searches the
  project's corpora (all, the `corpus` IDs at their latest versions, or exact `version`s) and
  returns the engine with its features; `GET /content/search-engine` names them ahead. The
  per-corpus `GET /corpora/{corpus}/search` is gone. The agents' `search_corpus` tool reads the
  Thread's corpus version through the same operation.
- The library search (F38), `GET /projects/{project}/content/library/search?query=&kinds=&schemas=`,
  matches process items in the same syntax, in memory with the hit locator (fuzzy words in
  both modes): artifacts by name, description and content, filtered by content type. A blank
  query lists the items of the kinds and types named, by name (each with its type). The
  similarity ranking `process_discovery.find`, for reuse and duplicates, is unchanged.
- Light mode's common-term fix: the rank is taken in the FTS5 table before any join (no
  `USE TEMP B-TREE FOR ORDER BY`), the version is checked by primary key for the page only,
  and connections stay open per worker thread (closing the last WAL connection cost more than a
  search). On the RG bench's 19 common probes, p95 fell from 883 ms to under 100 ms
  (`.local/p6-search-bench/`).
- **Later engine changes are Simeon's.** Johannes: "We can later switch the search out but i
  want to let simeon handle it he is the expert"
  ([his words](../sources/johannes-intent-2026-10-27-frontend.md#simeons-search-as-the-default-sqlite-as-the-light-mode-f31)).
  The engines carry the decision and no more; tuning, prefix syntax, highlighting by the engine
  and vector search wait for him.

### D-17 · Edits based on a version, and triple patches (M3)

`ReplaceItem` and `RemoveItem` take an optional `based_on` blob, and the new
`PatchRdfItem(kind, item ID, based_on, add_turtle, remove_turtle)` a required one. If the
item has another version in the tree the edits apply to, the commit fails with
`content_version_conflict` naming the `current_version`, and nothing is written. A patch's
Turtle may use the item's prefixes; both sides are canonicalised like a stored item, so a
removed blank-node structure given whole matches the stored one. Removing a triple the item
does not hold fails with `invalid_value`. The result is stored like any upload (D-9).

**As built, the forms** (26 Dec): a form's save names the version the change set or `main`
holds only if that form wrote exactly that version; else it names the version it was opened on,
and the server refuses. Which head a save left, the answer to a commit or a proposal says as
`written_head`; its `head` is read after the checks and may be a later commit's. Of an item the
form made itself, a copy too, it names the version it wrote last; `derive` takes a `based_on`
for its copy like the other edits, and refuses also where the copy is gone, or where one saved
as `new` is held already. With no version to name, as after a lost answer, the form refuses
(PRV-189). Where a change set holds another version, the form says so and opens that version,
its save going into the same change set. After a failed save the form shows the change set the
save went to: where a save of several commits opened one and a later commit failed, the next
save goes on there unless the person chooses another.

`CreateItem` may carry an `item_id` the caller generated (UUIDv7, not yet in the tree), and
`process_items.reference_for` gives the version a content will have as that item, so one
commit can create a prompt and a step pinning it (used by save as Workflow,
[reviews.md R-8](reviews.md#r-8--save-as-workflow-fr-wf-3-workflows-w-12)). Neither is
exposed over HTTP.

### D-18 · One way in for documents, the workspace with the project, files per run (F4)

Decided by Johannes on 26 Oct 2026 ([F4](../decisions-frontend.md#f4--the-setup-card-on-quellen-import-local-or-cloud-workspace-elsewhere),
[his words](../sources/johannes-intent-2026-10-26-frontend.md#answers-on-names-researchspace-the-workspace-write-back-permissions-and-the-backup-f1-to-f10):
"Now let's do it right!"). The hosted parts rest on
[ADR-0022](../adr/0022-hosted-workspaces-and-a-source-control-port.md); who may connect a
source and who hosts its update Threads stay built provisionally, awaiting acceptance
(Q-124 (a)).

- **The workspace comes with the project (SC-2).** Creating a project creates its one
  workspace in the same request. Module B owns it (`GitRepositoryHost.ensure_workspace`,
  idempotent); the composition root calls it after module A has created the project. A
  project made earlier, or one whose workspace could not be created then, gets it when the
  connector of a person who may read it connects (`list_readable`; the DMW core waits for an
  administrator's, ADR-0037 D5). No person creates or sees a workspace in the web app, and
  the route that created one on first use (`PUT /api/projects/{id}/workspace`) is gone;
  `GET` describes it.
- **Tools get their files per run, pinned and recorded** (ADR-0022, "Project workspace and
  selective transfer"). A tool that needs a source's files has a `source_version` input
  ([processes.md](processes.md#as-built-source_version-inputs-m3-1-2026-10-21)): the
  Thread binds one commit of a hosted source, the frozen input names its tree, the
  selected paths, their count and bytes and the listing's digest, the connector fetches
  and checks the files into the run folder before the tool starts, and the tool turn
  records `versions_used.source_version`. Nothing is mounted for a run. "Ingest text
  documents" reads its files this way now (the whole bound commit); its human step
  "Choose the documents" is gone, because the upload is the choice. Workspace mounts
  (M3-11) are no longer offered in the web app.
- **Cloud: one operation, all or none.** `POST /api/projects/{id}/source-imports` takes the
  public `https://` URL, the corpus, the policy (`automatic`, `on_demand`) and, optionally,
  the branch (`main`), the fetch interval (none: fetched when asked) and the update
  Workflow. It creates the hosted source (named after the URL's last segment), its mirror
  and the connection. The repository and its state files (mirror, connections) are written
  first, the record last: the record is the commit point. A failure before it removes the
  repository, so nothing is left; a crash leaves only an unused directory, as for any
  repository (D-1). The web app then asks for the first fetch; a failed fetch leaves the
  source connected and visible in the list. It needs `manage_curators`, as the three
  separate calls did; the caller hosts the update Threads. Discovery of connections counts a
  repository only once its record exists.
- **"Jetzt aktualisieren"** (`POST /api/sources/{id}/connections/{id}/update`) on a source
  that follows an upstream queues the source's fetch job and answers at once (state
  `fetching`); once the fetch has published, the job asks for the import of the branch's
  head itself. Without an upstream it asks for that import at once. Nothing is asked for a
  head that is already imported. While no update is pending or runs, the connection's state
  is the fetch's: `fetching`, or `fetch_failed` with `fetch_failure` (`deadline`, `stalled`,
  `unreachable`, `not_found`, `access_withdrawn`, `not_configured`, `history_rewritten`,
  `storage_low`, `other`). Built provisionally: whoever may propose changes may make DMW fetch a public
  upstream.
- **Local: a JSON Lines file of document records** (D-7) goes up as any upload does, below,
  and the library's "Update the corpus from document records" (purpose
  `import_document_records`) imports it in a Run: its built-in step
  `builtin:import_document_records@1` reads the file of the bound source version through this
  module, checks it with the parser every import passes and hands it on as the step's corpus
  import, which the step proposes as an `upsert` for the corpus's curators. A new segmentation
  for the corpus (D-6) goes up beside it as `dmw-segmentation.json` and comes with the import.
  The web app no longer calls the direct import routes; they stay for the seeding commands, a
  project tool's upload and administration (built provisionally, the orchestrator, 3 Dec;
  M2, imports-as-runs).
- **One import Workflow per corpus, one kind of file.** A corpus's uploads all run the
  Workflow its first upload chose, and that Workflow takes either documents or one document
  records file (with at most its segmentation file). An upload of the other kind is refused
  before anything is written with `import_kind_mismatch`, whose typed details name both kinds
  (`upload_kind`, `workflow_kind`; `git_host/import_kinds.py`). No field is stored for it: the
  Workflow's purpose says which kind it takes (the orchestrator, 3 Dec, D1 (a)).
  The import reads a records file whole, so a records upload larger than one corpus import
  (`content.maximum_import_bytes`, 64 MiB by default) is refused at upload as
  `content_limit_exceeded`, naming the setting and its limit; documents keep the upload's own
  bound. A body the web proxy refuses before the server sees it (HTTP 413 without problem
  details) reads in the web app as "larger than the server takes" (`requestTooLarge`).
- **Connections on earlier import versions move.** The first version of "Update the corpus
  from document records" states no purpose, so it takes documents, and the old upload form
  offered it for records. Both DMW-library import Workflows also ended at a proposal a curator
  merged elsewhere; their versions in this release merge in the Run. At every start, after
  the DMW library's pin in each project, a connection pinned to an earlier version of a
  DMW-library import Workflow moves to the version its project offers if that version takes
  the kind of file its source holds, or it holds nothing yet; one holding the other kind
  stays, and so does one on a project's own import Workflow. Only the pin changes: a started
  Run keeps its version, which stays runnable (PG-6), and a second start moves nothing.
  Counts only are logged ("Import connections: …"; `import_connections_repin.py`,
  temporary). The orchestrator asked Johannes on 14 Dec "Imports: yes to moving the old
  collections by a proven migration?"; his answer, 13:09: "Yes get it all done pls and ship
  today if possible so maybe even felix can test it right awa".
- **Local: documents** (one file or a folder of TXT, Markdown, HTML, DOCX or PDF files):
  `POST /api/corpora/{id}/source-imports` with an uncompressed POSIX tar of the files
  (`application/x-tar`, streamed to disk up to `content.hosting.maximum_upload_bytes`, 1 GiB
  by default; links, devices, sparse files, duplicate paths and file/folder collisions are
  refused). The server is shared, so the other `content.hosting.*upload*` settings bound it
  before anything is written: how many uploads and bytes are received at once, how long one
  body may take, the folders and path components of one archive, and the free space
  (`minimum_free_disk_bytes`, 2 GiB) the installation's data volume keeps (`DataVolume`, the
  one reading of free space; accounts.md SU-1), checked before staging and again before the
  repository is written, each time counting what other uploads have yet to write; below it
  the refusal is `storage_low` (507), as for Cloud imports, Git pushes and people's corpus
  imports. Bodies are staged on that disk, in the repositories' `upload-staging` folder, whose
  leftovers each start removes. The corpus's **upload source** is the hosted source without
  a mirror that is connected to this corpus; the first upload creates it with its
  connection (`automatic`), all or none as above, with `propose_change` when it runs an
  import Workflow of the DMW library the server installs, named in the project's bindings or
  not. Any other Workflow (a custom import) a curator of the corpus binds, or anyone the
  corpus row of the merge rules lets change it alone, as for merging their own import: by
  default every member with `propose_change` (rule.dmw-product-defaults); later uploads need
  `propose_change`. Two first uploads at once create one source (module B
  holds the corpus's lock while it finds or creates it). Each upload is one commit on `main` whose tree is exactly
  the uploaded files, moved with origin `api`; its `ref_updated` event starts the update
  Thread like any other movement, and the upload makes it before it answers, through module
  C's own start under the same creation key (`SourceUpdates.start_now`), so the answer names
  the Run (`thread_id`) and the web app turns into it without reading the connection list.
  The answer does not wait for the import: the server's next round attaches and advances the
  Run. A Run that cannot start now is `null` there: `run_failure` says why it never can, and
  without one the server's next round starts it, the Run of `import_commit`, the commit the
  upload asked for, which the web app follows (M2-2). An upload equal to the current tree makes no commit; it
  asks for the import of that tree as "Update now" does, so an import that failed or never
  ran is asked for again, and the answer's `import_state` (the connection's state) says
  `up_to_date` only once the corpus holds the import (issue #224).
  Paths follow the source-path rule (`/`-separated, no `.` or `..`, no `\`, `:` or control
  characters), so names with spaces or umlauts are kept as they are. Nothing lies in Git's own
  folder (`.git`, in any form libgit2 refuses in a tree under its NTFS and HFS+ rules, as a
  native macOS install applies them): a folder copied from a Git checkout holds
  one, so the web app leaves it out and says how many files that were, and the server refuses
  it (rule `git_folder`) before anything is written (live, 30 Nov). Both read the names in
  `schema/git-folder-names/golden.json` alike.
- **Which Workflow updates.** The Workflow listing says whether a Workflow reads the bound
  source version (`reads_source_version`, sub-workflows included). Cloud takes the first one
  unless the person chooses another under "Erweitert"; a local upload source is created with
  the first one and keeps it. A project without one imports JSON Lines files only, and the
  form says so.
- **Later, not now** (F8): writing corrections back.
- **Private repositories** (built provisionally, awaiting ADR-0035, 2026-10-27): the Cloud
  form checks the address with module A first. A private GitHub repository is imported
  through the person's own GitHub connection (`external_connection_id`), with their
  explicit consent to copying it for the project's members. The mirror keeps only A's
  opaque binding ID (`credential_binding` in `dmw-host.json`); each fetch takes a lease
  from A through the `UpstreamCredentials` port, and the remote never holds a credential.
  The lease reaches the `git` child only through two variables of its environment, read by
  a credential helper scoped to that remote after the helper list is cleared
  (`upstream_git.py`); it is in no argument, log line, error or file.
  The operation's shape is unchanged: all or none.

### D-19 · The ontology slice for an entry (ontology slice package, 2026-10-27)

*Built provisionally, awaiting acceptance.* Johannes asked for haiu's ontology compaction as
a DMW tool, in DMW, with attribution to haiu and its author Martin Kuric
([his words](../sources/johannes-intent-2026-10-26.md#the-ontology-slice-answers-and-the-modelling-step-27-oct-evening)).
The method is adapted from haiu (HisQu AI Utilities, MIT licence), which entered through
carry-over row [CO-13](../carry-over/carry-over-matrix.md); no haiu code and no LightRAG
enter v2.

`ontology.select_slice(model version, request, trigger properties)` returns the small part of
the data model one entry needs, as `EntrySlice`: the version and modules read, the slice, and its
prompt text. Pure over the schema graph (D-15) and a **surface index** built once per version
and trigger properties, both cached with the parsed modules (`content/ontology/slice/`).

- **Surfaces.** Labels (`rdfs:label`, `skos:prefLabel`, `skos:altLabel`) and the values of
  the project's trigger properties (its `term_properties` role `trigger`; for the RG main
  ontology `stringInRG` and `stringInRGX`), each matched in the original text and in its
  expanded reading. Matching is exact after NFKC, case
  folding and whitespace collapse, longest form first, never inside a word; a form of one or two
  letters or digits (a register siglum) matches only with its case. Spans stay in the unit's
  own code points.
- **Anchors**, each with its reasons: a reviewed annotation's label term (label lists, L-1);
  a term the annotation's quote names inside that label's subtree; an exact form in the text
  that at most two terms share; a term at least half of the similar accepted examples use; a
  caller's hint. A form more terms share, and a term fewer similar examples use, is a
  *candidate*: listed, not included.
- **Boundary.** Every named parent of every anchor up to `owl:Thing`, and the classes of its
  individuals with their parents (*structure*); every property whose domain or range is one of
  those classes, and the ends of every property anchor (*relations*); a property's end outside
  the slice by label only (*stub*). No cap, no ranking, no budget: the measured slice is small
  enough (the evaluation below), and the step's prompt budget stays with `fit_to_budget`.
- **Text.** Cards grouped by tier, each with why it is there, IRIs as prefixed names,
  definitions cut at 240 characters (`read_term_cards` gives them whole), candidates and
  uncovered annotations listed; the heading states the size in estimated tokens.
- **Examples.** The slice takes the similar accepted examples it is given and records each one
  it used, with the data model version it was accepted at. Which examples are eligible (and the
  cut-off for old ones) is decided by their owner, not here.

**In the library** (2026-10-27): the built-in tool `builtin:select_ontology_slice@1` (module
C runs it, `threads/services/tool_turns/ontology_slice_tool.py`) takes the subject's text
units, the expanded reading, the reviewed annotation set (each label's `ontology_terms`, from
its label list) and the similar examples (the terms their output uses,
`ontology.terms_in`), and gives `slice`. The DMW library's step *Select the ontology slice*
declares that output as `dmwp:OntologySlice` (a base data type of its own under `dmwp:Data`,
held as text; ADR-0032 D1 and its revision of 28 Oct). *Modelling mode: annotate and model* runs it after the similar examples and
binds it to *Plan the model change* and *Propose the model change*, whose prompts show it
**beside** the term candidates (Q-OS-3; built provisionally, awaiting acceptance); both steps
may call `select_ontology_slice` and request the skill *ontology-slice*, which says when to
use it.

**Evaluated** (`tools/ontology-slice-eval/`, haiu's 10-entry RG gold set, the RG main
ontology): text only 68/110 classes and 49/97 properties at about 3,000 card tokens; with
three similar examples 96/110 and 95/97 at about 8,100 card tokens (30,000 Turtle tokens).
haiu's default hybrid recorded 96/110 and 82/98 at about 69,000 Turtle tokens. Signals and
rules the evaluation did not support were dropped: Latin stems, PageRank spreading, a ranked
budget fill, connecting paths inside the slice, a whole-pool example profile, and a separate
"expanded trigger" kind. Agents call it as `select_ontology_slice` and widen it with
`read_ontology_slice` (mcp-endpoint.md, Tools).

## Provided interface

Exported from `dmw.content` and its public sub-modules only (Q-132): the root builds the
module, and `dmw.content.public.services`, `.process`, `.corpus`, `.project`, `.reviews`,
`.versioning` and `.git_host` export the rest (contract `content-internals-private`).
Threads' batch area follows the same pattern, as `dmw.threads.public.batches` (contract
`threads-public-only-outside`).
Build with
`build_content_module(settings, connection, check_engine)`. Calls are async; Git work
runs in a worker thread. "Not found" is always `resource_not_found` with
`details.resource_kind` (`corpus`, `collection`, `project_content`, `collection_version`,
`item_version`, `item`, `segment`, `change_set`), the shared code of module A's records.

| Service · operation | Input | Output | Errors | Idempotent |
|---|---|---|---|---|
| `corpora.create_corpus` | project, name, segmentation, actor | `CorpusOverview` (record, first version) | `segmentation_configuration_invalid`, `invalid_value` | no |
| `corpora.list_corpora` · `corpus` · `corpus_overview` · `latest_version` | project or corpus | records; `CorpusOverview` (record, latest `CollectionVersionRef`, its segmentation) | not found | yes |
| `corpora.import_documents` | corpus, `CorpusImportRequest` (records, mode, optional segmentation), optional expected version, actor | `CorpusImportResult`: version, created or not, added/modified/removed/unchanged item IDs | not found, `corpus_import_invalid`, `content_limit_exceeded`, `content_version_conflict` | yes for equal input |
| `corpora.parse_json_lines_import` | bytes | records | `corpus_import_invalid`, `content_limit_exceeded` | yes |
| `corpora.list_documents` | `CollectionVersionRef`, offset, limit | `DocumentListing` (key, `VersionRef`), creation order | not found, `invalid_value` | yes |
| `corpora.open_document` · `open_document_in_version` · `open_segment` · `corpus_of_item` | reference, or version and item | `DocumentVersion`, `SegmentVersion`, corpus record | not found | yes |
| `corpora.latest_document_version` | item ID | `LatestDocumentVersion` (`VersionRef` at the corpus's `main`, that `CollectionVersionRef`) | not found (`item_version`), also when `main` no longer holds it | yes |
| `collection_versions.list_versions` · `resolve_version` · `diff_versions` | collection, limit or commits | `CollectionVersion`s, newest first; `ItemChange`s | not found | yes |
| `change_sets.*` (M1) | change set; expected or reviewed head where it writes; actor, reason | `ChangeSetRecord` | not found, `illegal_state_transition`, `content_version_conflict`, `change_set_merge_conflict` | merge, scrap, reopen: a repeat completes a half-recorded one |
| `document_annotations.documents_of_set` | an annotation set's `VersionRef` | the `DocumentVersion`s it names, in its order; each is one of the project that holds the set, whichever project reads it | not found (`item_version`): one answer for a document of another project, of another kind, or that nothing has, before any is opened | yes |
| `project_content.find_project_content` · `project_content` · `latest_version` · `list_items` · `open_item` · `collection_of_item` | project, version, reference or item | record, `CollectionVersionRef`, `ProjectItemListing`, `ProjectItemVersion` | not found | yes |
| `project_change_sets.propose_change_set` · `propose` | project, title, `ItemEdit`s, actor, `client_key?`; `propose` also `process_checks?` | `ChangeSetView` (record, head, diff, check run, `written_head`) | `rdf_syntax_invalid`, `invalid_value`, `content_limit_exceeded`, not found | with `client_key` |
| `project_change_sets.commit_item_edits` | change set, expected head, `ItemEdit`s, actor, `asked_for?` (the project whose change set it must be, refused as `reads_for` refuses) | `ChangeSetView`, with the `written_head` this commit left | as above, `content_version_conflict` | yes for equal edits (no new commit) |
| `project_change_sets.change_set_view` · `list_change_sets` · `touched_items` · `resubmit_change_set` | change set or project, optional state | `ChangeSetView`, records newest first, `(kind, item id)`s | not found | yes |
| `project_change_sets.run_checks` | change set, start (`CheckStart`), `process_checks?` | `CheckRun` for its current head; none for a write's or a resume's check of a closed change set, or a resumed head checked in full | not found; `content_version_conflict` for a request on a closed change set | no (a new run; the review page's start takes the head's stored run) |
| `reads_for(project)`: `content_version` · `item` · `item_or_document` · `picked_items` · `change_set` · `touched_items` · `run_checks` · `changes_between` · `corpus_change_set` · `change_set_head` | a reference that arrives from outside module B: a value a person gives, an answer in a Run's log | a version of the project's own content; an item version the project holds (`require_in_project`), or a document of its corpora where a value may name either, and for picks each one's `item` value, read once, where the Run's content version has the item; for change sets, as the operations above and `corpus_change_sets.view`; the branch's head, none once merged or scrapped | not found, one answer for a reference of another project, of another kind, or that nothing has | as the operation it calls |
| `process_items.open_prompt` · `open_label_list` · `open_step` · `open_workflow` | `VersionRef` | typed content | not found (also for another kind) | yes |
| `process_items.resolve_item` | `CollectionVersionRef`, `ItemSelector`, kind | `VersionRef` | not found | yes |
| `process_items.list_workflows` | data model version, optional text filter | `WorkflowListing` | not found | yes |
| `ontology.search_terms` · `terms` · `slice` | data model version, query or IRIs and depth, optional modules | `TermSearchResult`, `OntologyTermListing`, `OntologySlice` (each names the version and modules read) | not found, `invalid_value` | yes |
| `corpus_search.search` · `engine` | corpus versions, query, optional segment type, limit | `CorpusSearchResult` (the versions; hits with corpus version, document, segment, key, snippet, score) · the engine and its features | not found, `invalid_value`, `dependency_unavailable` (`mongot`) | yes |
| `project_change_sets.run_conflict_check` · `displayed_head` | change set | `ConflictCheckRun` for its head; the head it shows | not found | no (a new run) · yes |
| `process_items.reference_for` | project, item ID, process content | the `VersionRef` it will have | as saving it | yes |
| `reviews.*`, `discussions.*` | see [reviews.md](reviews.md#provided-interface) | | | |

`ContentModule.reads_for` binds these reads to the project they are for. The caller names the
project, a Run's for a step; module B never infers it. The project is asked in the call that
opens the reference, so nothing of it is read, compared or checked first, except that module B
reads a pinned library's item to learn its kind; nothing of one it refuses leaves the module. A
pinned library's content version is not the project's own, so `content_version` refuses it.

`ItemEdit` is one of `CreateItem(content)`, `ReplaceItem(item id, content, based_on)`,
`PatchRdfItem(kind, item id, based_on, add_turtle, remove_turtle)`, `RemoveItem(kind, item
id, based_on)` (D-17). Content names its kind: `OntologyModuleContent(name, turtle)`,
`ShapesContent(name, turtle, inference)`, `CompetencyQuestionContent(question, sparql,
example answer, expected result, inference, tags)`, or one of the definitions of D-14. An
edit that leaves an item's bytes unchanged changes nothing; a commit of no changes is not
made. Commits writing definitions also fail with `definition_invalid`.

HTTP (`dmw.api.routes.content`), all behind module A's session.

| Route | Needs |
|---|---|
| corpora and document routes (M1); the corpus body includes its latest version's `segmentation` | `propose_change` to create and import, `read_project` to read |
| `GET /content/documents/{document id}/latest` (reference and corpus version) | `read_project` in the document's project |
| `GET /projects/{project}/content` · `…/content/versions` · `…/content/items?version=…` · `GET /content/items/{version ref}` | `read_project` |
| `POST /projects/{project}/content` (open it: the first, empty data model version if there is none yet) | `propose_change` |
| `POST /projects/{project}/content/change-sets` (open with edits = propose) · `GET …/change-sets?state=…` | `propose_change`, and for `process_checks` other than the default the installation's own load · `read_project` |
| `GET /content/change-sets/{id}` (record, head, diff, latest check run for the head) | `read_project` |
| `POST /content/change-sets/{id}/commits` · `/resubmit` · `/reopen` · `/checks` | `propose_change` |
| review, decisions (approve, request changes, scrap), merge, conflict checks, comments and issues | see [reviews.md](reviews.md#provided-interface); deciding needs `review_change` on a touched item, and a merge needs every touched item's curator (R-2) |
| `GET /projects/{project}/search?query=&corpus=&version=&segment_type=&limit=` (D-16) · `GET /content/search-engine` | `read_project` · a session |
| `GET /projects/{project}/content/workflows?version=&query=` (the library) | `read_project` |
| `GET /projects/{project}/content/ontology/terms?version=&module=` (every term card and the modules read) · `…/ontology/search?query=&version=` · `…/ontology/term?iri=&version=` (one term: labels and definitions as stored with their modules, children, restrictions, its Turtle, and the items that use it, read as the conflict check reads connected items) | `read_project` |

Change-set edits take the operations `create`, `replace` (optional `based_on`),
`patch_rdf` and `remove` (optional `based_on`); `GET /content/items/{version ref}` returns
definitions in its `definition` field.

A change set that touches no item has nothing to review: it cannot be merged
(`invalid_value`), and contributors may scrap it. Q-41 decides automatic merging for
disjoint changed terms and per-term resolution otherwise; remaining implementation is
tracked separately (at the conflict branch of `item_merge.py`).

## Required interfaces (ports)

| Port | Provider | Smallest interface |
|---|---|---|
| `VersionStore` | pygit2 adapter (here) | write blobs, trees and commits; read a file or blob; list files and references; diff two commits by file; merge base; first-parent log; atomic multi-ref compare-and-swap. |
| `RepositoryHost` | `GitRepositoryHost` (here, M3-10) | create, archive and list repositories of kind `source` and `workspace`; apply the push policy and publish refs; pull mirrors; replayable `ref_updated` events. |
| `CollectionRecords`, `ItemLocations`, `ChangeSetRecords`, `CheckRunRecords` | MongoDB adapters (here, collections `content_collections`, `content_item_locations`, `content_change_sets`, `content_check_runs`) over the kernel's `DocumentCollection` port | insert, find, list, conditional replace on a revision number; indexes created once by `ensure_ready`. |
| `RdfSyntax` | pyoxigraph adapter (here) | parse Turtle into DMW's term types with its prefixes; canonicalise one blank-node component (RDFC-1.0); write triples as JSON-LD or RDF/XML in the order given. |
| `CheckEngine` | module D, through the kernel's check contract, injected at composition | run one `CheckRequest`, return one `CheckReport`. |
| `StepCatalogue` | module C, injected at composition (D-14) | a tool by name and what it submits; selector versions; compaction parameter problems. |
| `CorpusSearch` | MongoDB Search (default) or SQLite FTS5 (light) adapter (here, D-16) | search corpus versions with the typed query, indexing each on first use. |
| `CorpusEntryIndex` | SQLite adapter (here, D-16) | entry keys and titles of a version, for pickers. |
| Identity and permission | module A, through the API | B receives the acting `UserId`; it never checks permissions itself. |

## Invariants

1. A merged commit, and every blob it reaches, never changes or disappears.
2. Identical document content gives identical bytes and blob ID; identical RDF graphs
   give identical bytes and blob ID, however they were written.
3. Re-importing changes the blobs of changed documents only, plus `corpus.json` if the
   segmentation changed.
4. Following a `VersionRef` or `SegmentRef` gives byte-identical content forever, after
   any later change.
5. A merge applies all items of a change set or none; `main` only ever moves forward.
6. Of concurrent writers expecting the same ref value, exactly one succeeds; the others
   get `content_version_conflict` and leave nothing behind.
7. Every child segment's span lies inside its parent's; siblings do not overlap.
8. Writing a stored RDF item again gives the same bytes (the canonical form is a fixed
   point), so the diff of an unchanged item is empty.
9. A check run names the exact commit it checked; a run never moves to another head.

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

A person's commit to a sent-back change set is the revision its review asked for: the same
write records `resubmit` (reason "Revised after it was sent back."), so nobody hands it in
again. A resubmit of a change set that is open already changes nothing. A commit the server
makes itself (a rebuilt part) resubmits nothing.

- Commits are allowed in `open` and `sent_back`. `merged` is final.
- Record (MongoDB, `content_change_sets`): ID, collection, title, target branch, base
  commit, state, revision, merged head and merge commit, a history of
  `{event, actor, at, reason}`, and an optional origin (the Thread entries it was saved
  from, [reviews.md R-8](reviews.md#r-8--save-as-workflow-fr-wf-3-workflows-w-12)). Review
  decisions are records of their own; the transitions they make are these history entries.
- Writes go Git first, then the record, conditional on its revision. Git decides who
  won. If the server stops between the two, the record lags; the next `merge` or `scrap`
  call sees the archive ref and completes the record, so nothing is left half done.
- The head a change set shows is its branch head while open or sent back, its
  `scrapped` archive ref when scrapped, and its `merged` archive ref when merged. Its
  diff base is the merge base of that head with `main` (with the merge commit's first
  parent once merged).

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
| `maximum_item_bytes` | 16777216 (16 MiB) | ≥ 1; one ontology module, shapes graph or question |
| `maximum_item_triples` | 200000 | ≥ 1; triples of one RDF item |
| `maximum_edits_per_commit` | 200 | ≥ 1 |
| `maximum_listed_diff_triples` | 1000 | ≥ 1; per item and side |
| `maximum_prompt_characters` · `maximum_labels_per_list` · `maximum_workflow_steps` | 200000 · 2000 · 100 | ≥ 1 (workflows.md) |
| `search_engine` | `mongodb_search` | `mongodb_search` or `sqlite_fts5` (light mode; `--light`) (D-16) |
| `search_index_directory` | `data/search-indexes` | a writable directory (D-16) |
| `search_ready_timeout_seconds` | 900 | ≥ 1; longest a background preparation waits for `mongot` (index or version); no search waits |
| `maximum_search_query_characters` | 500 | ≥ 1 |

Review, discussion and conflict check settings: [reviews.md](reviews.md#configuration).
Check limits are module D's (`[data.checks]`, [checks.md](checks.md)).

## Quality

- **NFR-2, 4, 16:** see D-2 to D-5 and D-9. Commit authors are user IDs, never names or
  e-mail addresses, so a mirrored repository holds no personal data.
- **NFR-10:** an import is bounded by its byte, document and size limits; an RDF item by
  its bytes and triples, before canonicalisation. Re-import reads every document of the
  current version once to match keys; at RG's size (tens of thousands of small files)
  that is seconds. A key index can be added later without changing the format. Checks
  are bounded by D's limits.
- **Failure behaviour:** unknown libgit2 errors become `content_store_failed` with the
  cause logged; a stored file that does not parse is `stored_content_invalid`. A ref
  listing is complete or fails. libgit2 stops listing loose refs at one it cannot read (on
  Windows, a path past MAX_PATH) without an error, so the store reads each loose ref by
  name and raises `UnreadableReferencesError` for any it cannot read; no caller takes a
  short listing for deleted refs. The host's event feed then serves recorded events without
  reconciling. Nothing is retried silently. Writes order Git before records: a crash leaves at most an unused
  repository or branch, or a head without a check run, never a record that points at
  nothing.
- **Security:** boundary patterns run on RE2 in linear time (D-6); pattern length and
  document size are limited. RDF uploads are size-limited before parsing, and SPARQL from
  competency questions runs only inside the check engine, read-only, on an in-memory
  copy.

## Testing

Offline (temporary directories): deterministic serialisation; re-import keeps unchanged
blob IDs; historic references stay exact; all-or-nothing merge and item-level conflicts;
concurrent ref updates and merges from several threads (exactly one wins); RG-like and
flat segmentation (fictional text); RE2 patterns, including one that is catastrophic in
Python's `re`; merged versions immutable; reference parsing. Canonical RDF: reformatting
and blank-node relabelling give the same blob and no diff; real changes are reported
precisely. M3: the W-8 definitions round-trip and resend without a commit; wrong-kind
pins, placeholder mismatches, unknown selector versions and mistyped bindings are refused
together; stale `based_on` is a conflict; a patch changes exactly its triples; term search
and slices; the one search syntax with Simeon's parser cases, and corpus search on both engines (document-level AND, phrases in one segment, versions, several corpora, fuzzy only on MongoDB Search; the MongoDB Search cases need `mongot` beside the test MongoDB). With MongoDB
(`DMW_TEST_MONGO_URL`, databases `test_content_*`, `test_m2_*`, `test_m3a_*` and
`test_m5_*`): records, the change-set and review routes' state transitions and permission
denials, search permissions. M5's tests: [reviews.md](reviews.md#testing).

## Open points

In [open-questions.md](../open-questions.md): Q-30 (corpus re-imports through review),
Q-31 (pre-split input), Q-33 (segment count rules), Q-34 (IRI form of references, P-5),
Q-39 (checks in a bounded worker process), Q-40 (merging with failing checks), Q-41
(triple-level merge), Q-67 to Q-70 ([reviews.md](reviews.md#open-points)). Q-32 is
decided (D-6).

## Carry-over

None. v1 is cited as evidence only; no carry-over row is needed.

## As built: corpus change sets (Q-30)

Q-30 is decided: re-imports go through review, or only a curator imports directly. As built
for imports a Workflow proposes (processes.md P-7), the web app's file imports included
(D-18). The direct import routes (`/corpora/{id}/imports`, `/imports/json-lines`), which the
seeding commands and project tools call, take a corpus's first import with `propose_change`;
once the corpus holds documents, they need a curator of the corpus (security review M-4), and
everyone else proposes a corpus change set. Both DMW-library import Workflows end with
"Merge the import" (`builtin:merge_corpus_import@1`): the findings step's answer "Merge into
the corpus" merges the import in the Run, as the person who answered, when they may merge it
alone (`merges_corpus_change`): they curate the corpus, or they opened the change set and
module A's rule for an author's own work counts it. By default it does (Johannes, 14 Dec 13:18,
"Frictionless by default": "the people in the project are trusted ... curation is a necessary
exactra setting for projects that don#T trust their memebers"); a stricter project's rule,
such as one where a corpus with another curator is that curator's to merge, keeps the merge
with the curator. Otherwise the step says the import waits for a curator, who merges it
on the Reviews page, which asks the same question; the Run's goal (`change_set_merged`)
reads that merge when it comes. The import and the rules it merges are change sets of the
Run's project.

- A **corpus change set** is a change set (D-5) on the corpus's repository. The import is
  planned on `main` (D-7, pre-cut segments included), committed on the change-set branch,
  and merged by a curator of the corpus (a curator assignment of kind `corpus`, for every
  corpus of the project or for one: `CORPUS_CURATION_KIND`) or by its author alone, as
  above. The merge is the new corpus
  version; nothing is imported before.
- It merges only onto the version it was planned on (`content_version_conflict`
  otherwise): documents match by key, so an import planned on an older version could add a
  key a newer version already has. Proposing again is simpler and safer than re-planning
  at merge time.
- **Provenance.** The record keeps `corpus_import`: the source files the tool read (input,
  workspace path, SHA-256, size; the files stay on the host's PC), the tool's `VersionRef`,
  the runtime and its environment digest, the uploaded file's digest and the mode. The
  import commit's message carries the same lines; the origin is the Thread entry of the
  run (R-8); the merge entry names who approved it.
- Routes: `GET /projects/{p}/corpus-change-sets`, `GET /content/corpus-change-sets/{id}`
  (documents added, changed or removed with their characters, segments and metadata;
  provenance; `corpus_moved`; `may_review`), `POST …/merge {reviewed_head, reason}` and
  `POST …/scrap {reason}` (curators of the corpus). The web app shows them on
  `/import-proposals/<id>` and lists them under Reviews.
- Code: `content/services/corpus_change_sets.py`, `content/domain/corpus_imports.py`,
  `api/routes/content/change_sets/corpus_change_sets.py`.

### As built: segment changes and bounded review (M3-2, 2026-10-20)

Acceptance source: the M3-2 implementation brief authorizes the build-plan row without
another design sign-off. The review now pages documents, their segment comparisons and
text diffs. It introduces no source-connection or anchor-transfer policy (M3-1/M3-3).

Caller shape: `view(change_set, offset, limit, reviewed_head?)` returns the record,
displayed head, complete document `ChangeCounts(added, modified, removed, unchanged)` and
one document page. `document_segments(change_set, item, reviewed_head, offset, limit)`
returns the complete counts for that document and one segment page.
`segment_diff(change_set, item, reviewed_head, path?, offset, limit)` returns an exact
text replacement with one page of each side. The corresponding GET routes are the
existing change-set route and `…/documents/{item}/segments` and
`…/documents/{item}/text-diff`. Every read requires `read_project`. Subsequent pages and
details name the review head; a different displayed head gives
`content_version_conflict` (409), including after a concurrent commit.

- **Evidence and identity.** Document rows name both old and new `VersionRef`s when
  present. `SegmentTextChange(path, change, old, new)` matches exact paths, not inferred
  identity. A `TextSnapshot` holds its pinned reference, document-relative code-point
  `[start, end)` span and `sha256:` digest of the exact UTF-8 text. No whitespace,
  newline or Unicode normalization. Equal text is `unchanged` even if its offsets move.
  Missing old/new paths are added/removed. Metadata-only changes leave segment text
  unchanged. Descendants at every depth are counted; parent and child spans overlap.
- **Document root.** A root has no `SegmentPath`, so `document_text` is a separate
  comparison using `VersionRef`s. The diff route's empty path selects it. This also
  handles a flat document with no descendants. Segment change counts exclude the root;
  the existing document summary's `segments` count still includes it.
- **Bounds and counts.** Every page is capped by `content.maximum_listed_items` (500
  by default); negative offsets fail. Responses carry `offset`, `limit`, `next_offset`
  and complete counts independent of the page. Document counts cover the whole import;
  segment counts cover the selected document, not a corpus-wide segment scan. Documents
  are ordered by item ID; segments by new text order, then removed paths in old text
  order. Only page documents' blobs are parsed. Git tree/change metadata still scales
  with corpus size under the existing `VersionStore` list ports. Segment comparison
  reads the selected document pair completely, bounded by the import's document limits.
- **Pure computation.** `content/corpus/segment_changes.py` owns
  `compare_document_segments(old?, new?)` and `text_replacement(old, new)`;
  neither performs I/O. The service owns paging, repository reads and membership checks.
  A text diff keeps the common prefix and suffix and replaces the middle. Its full
  removed/inserted character counts are fixed; each returned side has at most `limit`
  code points. All replacement text remains accessible by paging. This is an exact,
  linear-time single-splice diff, not a minimal multi-hunk edit script: separate edits
  can share one replacement region. It avoids quadratic matching on repetitive text.
- **Sketch synthesis.** Two architect candidates compared stateless page reads with an
  immutable comparison index/cache. Stateless reads are the base: no second stored truth,
  cache lifecycle or invalidation. The other candidate's separate root evidence and
  explicit old/new spans were retained. Repeated tree enumeration is the trade-off.
- **Review UI.** `/import-proposals/{id}` shows complete document counts and a bounded
  document page. Inspecting a document loads its segment counts and page; expanding a
  changed segment shows pinned evidence and paged before/after replacement text. English
  additions are also German placeholders, left flagged by `npm run i18n:stale`.

Verification: the fictional regest fixture reports one changed segment with its exact
replacement and the other regest unchanged despite shifted offsets. A 10,000-sibling
fixture checks complete comparison counts. The public RG size run rebuilt a disposable
Git corpus from cached conversions: 72,070 old documents, 72,696 new; 626 added,
57,326 modified, zero removed and 14,744 unchanged. It traversed all 57,952 changed
rows exactly once in 116 document pages, at most 500 rows per page. Six sampled segment
pages were capped at two rows and retained complete counts. The final comparison code
also computed 64 changed-segment diffs from a 50-document RG page, each capped at 500
characters per side. Baseline import, proposal
and page traversal together took 1,098.32 seconds; no real database was accessed.

M3-3 can consume the paired references, paths, digests and spans, then resolve the exact
old/new text through the existing corpus reads. It still needs each owning module's
anchor inventory, a pure quote classifier (including unique relocation), and Johannes's
Q-115 decisions and acknowledgement policy. An equal digest here is text evidence, not
permission to carry an anchor forward.

## As built: any folder of text documents (FR-CORPUS-1, 2026-10-20)

Johannes, 2026-10-20: DMW must work for any corpus of text documents, the annual reports
being one example. As built, without a server change:

- **`tools/text-corpus`** (package `dmw_text_corpus`) turns a folder of TXT, Markdown,
  HTML, DOCX and PDF files into the import of D-7, with each document's own segment tree
  for a corpus whose segmentation says `"source": "input"` (Q-31). Keys are file paths;
  metadata holds the file, format, title, the file's and the text's SHA-256, and for PDFs
  the page map the web app reads (`pages`).
- **Segmentation rules as data:** `dmw-text-segmentation/1`, a JSON artifact with a JSON
  Schema, splits files into documents (per file, heading, page or pattern) and documents
  into up to six levels (headings, pages, paragraphs, patterns). It goes beyond D-6's
  rules, which allow one RE2 pattern and two child types per parent; the server checks
  the resulting trees as for any input-segmented corpus.
- **Third-party libraries (NFR-12):** markdownify and Beautiful Soup (HTML), mammoth
  (DOCX), pdfminer.six (PDF), charset-normalizer (plain text), all MIT, BSD or Apache.
  Microsoft markitdown was evaluated and not used: it requires magika with onnxruntime
  (168 MB installed against 23 MB) and joins PDF pages. No row in the carry-over matrix,
  which records v1 sources only.
- **As a process:** the DMW library has the Workflow "Ingest text documents" (moved from
  the seed `server/seed/text-corpus` on 27 Oct, F16, so every new project has it; a
  reviewed tool converts the files of the bound source version, staged for
  the run (D-18; until 26 Oct it read a folder of the host's workspace); a participant
  checks the findings; a curator merges). The seed keeps a generic "Annotate a document"
  and pins the library. Walkthrough: [docs/demo/mvp2/own-corpus.md](../demo/mvp2/own-corpus.md).

## As built: segment subjects and annotation offsets (2026-10-20)

A Workflow Thread can bind `<item>@<blob>#path`. The blob pins the document text and
segment tree together: replacing or resegmenting the corpus does not change an existing
subject. The binding is checked against its exact corpus version, and a missing path
is rejected before a Thread starts. No corpus-specific segment types are assumed.

`subject_text` and `text_units` read only the selected subtree. Paths remain relative to
the original document root. Quote occurrences count within the named segment; anchoring
adds that segment's document start to the quote's local code-point offset. Annotation
records, review artifacts and exports retain document-relative `[start, end)` spans and
the exact `SegmentRef`, with no second translation during export. A turn bound to one
segment cannot submit annotations outside that subtree.
Annotation artifacts also name the subject segment in `derived_from`, alongside the
document and label-list versions.

## As built: DMW's Git host (M3-10, 2026-10-21)

Rests on [ADR-0022](../adr/0022-hosted-workspaces-and-a-source-control-port.md), accepted by Johannes on 2026-10-21. The push rules below stay built
provisionally, awaiting acceptance. Code: `server/src/dmw/content/git_host/`, routes in
`api/routes/git/` and `api/routes/content/git_host/hosting.py`, permissions in `accounts/domain`.

- **Kinds.** `CollectionKind` gains `source` and `workspace` (same D-1 layout, same bare
  repository per collection). A project has at most one workspace (unique index). A
  collection record can be archived (`archived_at`): old reads work, writes are refused.
- **Port.** `RepositoryHost` (`hosting/ports.py`) sits beside `VersionStore`: create,
  describe, list, archive, `accept_push` (policy plus publication), `references`, mirror
  configuration and fetch, `events_after`. `GitRepositoryHost` implements it. The shared
  conformance checks are `server/tests/source_control/contract.py`; a second adapter runs
  them with its own `HostHarness`.
- **Smart HTTP** at `/git/<collection id>.git` (outside `/api`), run by Git's own
  `git http-backend` (`hosting/cgi_backend.py`). HTTP Basic: any user, a Git token as
  password. A wrong token is `401` with no bytes; a token for another project sees no such
  repository; module A decides `read_repository` and `push_repository`. Internal refs are
  hidden from fetch; partial-clone filters are allowed.
- **B stays the only ref writer.** A push is read first (`pkt_line.py`): the push policy
  (`push_policy.py`) decides each ref before Git receives a byte, the version store must be
  able to hold it, and a refused push gets Git's own `ng` report with the reason.
  Otherwise Git receives the pack into the namespace `refs/namespaces/q/` and
  `GitRepositoryHost.accept_push` moves the pushed refs Git applied there with the same
  compare-and-swap merges use; a ref missing from the namespace is never read as a
  deletion. A ref the host then refuses is reported `ng` instead of Git's `ok`. One push
  per repository at a time. **Departure from the plan row:** the quarantine is a Git namespace in the same
  repository, not a second intake repository; objects of a refused or lost push stay
  unreferenced until Git collects them.
- **Push policy.** Project content and corpora: `main` refused, other
  branches become proposals at `refs/heads/proposals/<user id>/<branch>`. Source: the
  maintainers push `main`, fast-forward only: project administrators and curators, and every
  member with `propose_change` whom the corpus row of the merge rules lets change each corpus
  the source feeds alone, by default all of them (`ReviewAuthority.maintains_source`), and
  other branches as pushed; others get proposals. Workspace: members push only
  `users/<own id>/...`; the shared state is merged by the server. `change-sets/` and
  `proposals/` are reserved. Only a member's own workspace branches can be deleted.
  A proposal is the protected ref plus its `ref_updated` event; linking it to a change set
  record in the Reviews inbox is not built yet.
- **Events (SC-28, SC-29).** `ref_updated` envelope in `hosting/model.py`, one JSON line
  per movement in `<repository>/dmw-ref-events.jsonl`, written right after the refs move
  (every `update_references`, through a `ReferenceObserver` of the store). Delivery is
  at least once, ordered per ref with a per-ref sequence, replayable by cursor
  (`GET /api/repositories/{id}/ref-events?after=`). If the server stops between a ref
  moving and its line, `events_after` records the missing movement from the refs
  (`origin: reconcile`).
- **Pull mirror.** `PUT /api/sources/{id}/mirror` (remote, branches, interval), `POST
  /api/sources/{id}/mirror/fetch` (the webhook path: it queues the fetch and answers at
  once; the source listing's `fetch` says how it stands), and the mirror loop. Each source
  has at most one queued and one running **fetch job** (`mirror_jobs.py`); the loop runs
  the queued ones at once and, every `mirror_check_interval_seconds`, those whose interval
  has passed. Jobs and the last failure are kept in memory until it is decided whether they
  are stored. `git fetch`, a child process, fetches into a quarantine beside the source,
  outside the source's write lock; it stops at `mirror_fetch_deadline_seconds` (its process
  group is killed) or when the upstream sends nothing for `mirror_fetch_stall_seconds`
  (git's `http.lowSpeedTime`). Only then, holding the lock, the host admits the quarantine
  (libgit2) into `refs/dmw/mirror/<branch>` and moves `refs/heads/<branch>` fast-forward
  only, as the service, one event with origin `mirror` per branch that moved, against the
  settings as they are then: if remote, branches or binding changed meanwhile, nothing is
  published and the asks wait for the next job. An upstream that rewrote history is refused
  and nothing moves. Public `https://` only; local paths only with `allow_local_mirrors`
  (tests). Private repositories: see D-18 and ADR-0035. A fetch follows the upstream's
  redirects, as git does by default (the orchestrator's decision, provisional, 19 Nov): a
  redirect within the same host keeps a lease with the provider that minted it, scoped to one
  repository, and refusing redirects would break mirrors of renamed repositories; a redirect to
  another host is offered nothing.
  A fetch keeps the data volume's floor (`DataVolume`; accounts.md SU-1, PRV-186). It does
  not begin without room. While it runs, the free space is read each second, and at the
  floor its deadline comes at once; when `git` is done, the space is read once more, since a
  short fetch ends between two readings. Before it is admitted, the bytes the source will copy
  are promised. In each case nothing is kept and the failure is `storage_low`, which does
  not count as the upstream failing. The job remembers the room the fetch lacked: twice
  what it had brought (the quarantine and the source), and at least 1 MiB more than its end
  leaves free. It fetches nothing until that is free, "Update now" included. Each pass of the loop first
  deletes what a killed fetch left in a source. A read of one upstream commit (an import
  Run's step, its preview, the hourly check of followed modules) keeps the floor in the same
  way and is refused with `storage_low`; the hourly check logs that once a round. There is no
  other cap on a fetch's size.
- **Configuration** `[content.hosting]`: `git_executable`, `maximum_push_bytes` (100 MiB),
  `maximum_command_bytes`, `request_timeout_seconds`, `allow_local_mirrors`,
  `mirror_check_interval_seconds`, `mirror_fetch_deadline_seconds` (3600),
  `mirror_fetch_stall_seconds` (120), `token_lifetime_hours` (168).
- **Not built here.** Private areas (owner-only storage; shared-repo branches are not
  ACLs), the GitHub backup mirror (configured off, no repository created), HTTP rate
  limits on failed authentication, forged-author tests (SC-27: the pusher is the token's
  user, never commit text), operational checkpoints (SC-24).

## As built: the project checkpoint download (F6, 2026-11-02)

Rests on [ADR-0042](../adr/0042-project-checkpoint-is-one-git-bundle.md), built
provisionally, awaiting acceptance; Johannes chose "Download only" on 2 Nov (requirements §11).

- **What it is.** The project's own Git as one repository, `dmw-checkpoint/1`: every
  repository of the project, archived ones included, its branches at
  `refs/heads/<kind>/<collection id>/<branch>`, its other refs as tags at
  `refs/tags/<kind>/<collection id>/<ref without refs/>`, pull-mirror tracking refs and the
  push intake left out, and `checkpoint.json` on `refs/heads/dmw-checkpoint`, which HEAD names
  (`git_host/checkpoints/layout.py`, pure).
- **How it is written** (`git_host/checkpoints/staging.py`, `service.py`). A staging repository
  under `<repositories root>/.checkpoints/` borrows the project's objects (alternates,
  `git_host/scratch_repositories.py`, shared with the mirror quarantine), gets the manifest
  commit, then `git update-ref --stdin` and `git bundle create --all`, both with long paths
  allowed and under `[content.hosting] request_timeout_seconds`. One checkpoint at a time; the
  folder goes on failure, after sending, or with the next checkpoint once a day old.
- **Route.** `GET /api/projects/{id}/checkpoint` (`read_repository`), streamed as
  `<project>-checkpoint-<date>.bundle`. Web: Settings › General › Export, "The whole project",
  "Git bundle". The web container gives it a location of its own, with buffering off and 300 s
  timeouts as on `/git/` (`frontend/nginx.conf`), because the first byte waits for the whole
  bundle. Measured on 2 Nov as fleet jobs: 72,700 fictional documents in three versions plus a
  source of as many records (94 MB bundle) took 2.3 s to the first byte on 16 cores and 3.0 s
  on 2 (`dmw-measure-checkpoint-fb04ab13-5680`, `…-2cores-fb04ab13-bdbb`); git peaked at 408 MB.
- **Not built:** the push-only copy to the owner's account (after the MVP), a size cap beyond
  the deadline.

## As built: hosted workspaces (M3-11, 2026-10-21)

Rests on [ADR-0022](../adr/0022-hosted-workspaces-and-a-source-control-port.md), accepted by Johannes on 2026-10-21. Who may change a workspace's mounts
(contributors, as for project content) stays built provisionally, awaiting acceptance.

- **One workspace per project** (kind `workspace`, SC-2): it comes with the project (D-18);
  `GET /api/projects/{id}/workspace` describes it for the caller. Shared state lives in `main`, which only the
  server merges. Each member saves to their own branch `users/<user id>/work`; a PC that
  diverged saves to `users/<user id>/dev/<first 12 hex of the connector ID>` (Windows paths
  are short). The intake namespace is `refs/namespaces/q/`.
- **Mounts** (`hosting/workspaces.py`, state file `dmw-workspace.json` beside the repository,
  revision on every change): `POST /api/workspaces/{id}/mounts` mounts a source of the
  project at its current `main` with a policy (`automatic`, `on_demand`) and a path
  selection; `PATCH` changes policy or selection; `POST .../move` answers "update
  available"; `DELETE` unmounts. A mount holds a commit and paths, never source bodies. A
  background sweep (every five seconds) moves `automatic` pins to the source's new `main`
  and announces `on_demand` news once per commit.
- **Protocol** (feature `workspaces/1`, [connector-protocol.md](connector-protocol.md)):
  `workspace.changed` (with a Git token issued for that connector and project, replacing its
  earlier one) after every connect and change, and `workspace.source_moved`.
  `ConnectorHub.on_connected` lets the composition root (`api/workspace_notifier.py`) send
  the first one.
- **Connector** (`connector/src/workspaces/hosted/`, the user's own Git behind `GitCli`):
  `work/` is a clone on the user's branch; autosave commits and fast-forward pushes (when a
  quiet tick finds no running turn, every minute); a rejected push goes to the device branch
  and `reconcile()` merges the user's branch back, leaving a real conflict to the user. Mounts
  with a selection are fetched as one commit without trees or blobs
  (`--depth=1 --filter=tree:0`) and checked out sparsely; a mount with no selection holds
  nothing. Nothing moves while a turn runs; a change that arrives then waits for the next
  quiet tick. Secrets and caches (`.env*`, `*.pem`, `.venv/`, `node_modules/`, ...) are
  excluded from saves; the token is kept in memory, never in the state file; the user's Git
  hooks and `autocrlf` do not apply to DMW's saves.
- **Transfer budgets** (SC-7, SC-8; `tests/source_control/test_transfer_budgets.py`, a source
  of 3,000 entries of about 1 KiB; application bytes of every Git request, counted by the
  server): cold open of a fresh PC 1,242 bytes (ceiling 512 KiB) with 0 source bytes; warm
  reopen 800 bytes (ceiling 256 KiB); first materialisation of one selected 939-byte entry
  77,430 bytes (ceiling selected + 2 MiB); an update of one selected entry 77,658 bytes
  (ceiling changed + 512 KiB). This is a scaled fixture, not the proposed 1 GiB fixture F;
  the opening costs do not depend on the source's size, which stays on the server. These
  figures are the Git bytes the server sees, from a test that runs its own Git; what the
  connector itself holds through `HostedWorkspace.open` and `materialiseMounts` is measured by
  `connector/test/workspaces/hostedWorkspace.test.ts` (T3-03): 75,776 bytes after one selected
  entry of 3,000, and 2,581,504 without the partial clone, which fails the test.
- **Not built here:** the connector's report of what it holds back to the server, the turn
  record naming the source commits its workspace held, the guided setup that lists hosted
  workspaces and writes `[workspaces]` entries, a `workspaces` command and any web page for
  mounts, private areas.

## As built: source connections and the impact report (M3-1 and M3-3, 2026-10-21)

Rests on [ADR-0022](../adr/0022-hosted-workspaces-and-a-source-control-port.md), accepted by Johannes on 2026-10-21.
Only module B's part is built; the Workflow, the converter and the review steps belong to other
lanes and are listed under "Left".

**Source connections** (`git_host/source_connections.py`, `api/routes/content/git_host/connections.py`). A
connection says: this corpus follows this branch of this hosted source with this converter,
`automatic` (default) or `on_demand`. State is `dmw-connections.json` beside the source
repository (departure from the plan: not a project artifact `dmw-source-connection/1`), with
the event cursor. It, `dmw-host.json` and `dmw-workspace.json` are written by one writer
(`git_host/sidecars.py`): a temporary file beside it, renamed over it, so a reader sees the
old file or the new one and a crash leaves no half-written file.

- `process_events` reads the source's `ref_updated` events once and keeps one **update
  request** per connection and new commit (key: the commit), so repeated events and restarts
  create nothing twice. `automatic` creates the request; `on_demand` only notes the news
  until `POST .../connections/{id}/update` asks. Connecting asks for the branch's current
  head by policy. Reconcile events change nothing.
- A request's old commit is the last merged import's commit (`imported(...)`), else the
  event's old head: server facts, not a tool's claim. Progress (`pending`, `started`,
  `proposed`, `failed`) only moves forward; module C reports it with `mark(...)`. A `failed`
  request keeps its reason (`UpdateFailure`) in `detail`; "update now" asks it again: pending,
  with the Thread it had. `withdraw(...)` removes a request whose Run module C found removed,
  and keeps its commit in `available` for "update now" (built provisionally, awaiting
  acceptance, 16 Nov). The transitions live in `connection_records.py`.
- `GET /api/sources/{id}/connections` gives "upstream at B, imported A", the commit waiting
  for "update now" (`available`), each request's `failure`, and the state (`up_to_date`,
  `update_available`, `update_pending`, `update_running`, `update_failed`).
- The background sweep (`WorkspaceNotifier.sweep_once`, every five seconds) calls
  `process_all` before it moves mounts.

**Impact report** (`kernel/anchor_impact.py`, `services/impact.py`,
`GET /api/content/corpus-change-sets/{id}/impact`). The pure rule classifies an anchor (old
segment text and quote against the new segment or document) as `unchanged`, `moved` (quote
found exactly once), `changed` or `removed`. `ImpactReportService` takes every document a
corpus change set modifies or removes, asks each `DependentSource` for the anchors on the old
versions, and classifies them against the proposed head. Module B's source is few-shot
examples whose `source` names a segment or document (the example's input text is the quote).

**Completed later the same day.** A connection now names the Workflow version each update
runs (`workflow`) and its host (`host`, the person who connected it; the old `converter_tool`
is gone: the Workflow pins the converter). Module C starts the Workflow for each pending
request ([threads.md](threads.md#as-built-source-updates-m3-1-2026-10-21)). The tool reads the
commit as a `source_version` input ([processes.md](processes.md#as-built-source_version-inputs-m3-1-2026-10-21));
B serves it through `SourceVersionReads` (`hosting/source_versions.py`) over two new
`VersionStore` reads (`iter_tree_entries` with modes and sizes, `commit_object`). A corpus
import's provenance has `source_version` (source, old, new), written into the commit message
too, and its merge marks the commit imported (`imported_into`). The RG converter is a
reviewed tool entrypoint, `tools/rg/reviewed-tool.py`; its library items wait for the
library's writer. The connection records moved to `hosting/connection_records.py`.

**Left (owner, proposal).**

- The library items "Update the source", its step and the converter tool (the library's
  writer, lane X).
- C and D add their `DependentSource`s (Thread subjects, results), and D builds
  `carried_forward` revisions and Q-78's `withdrawn` (knowledge-data owner).
- The Sources page ("upstream at B, imported A", "update available") and the Reviews page's
  impact section (web).

## As built: impact acknowledgement and decisions (M3-3, module B, 2026-10-21)

Built provisionally, awaiting acceptance: curators decide, and the acknowledgement rule below
decides when a merge may go ahead.

- **Acknowledgement at merge** (R-3 for impact). Merging a corpus change set whose impact
  report, at exactly the reviewed head, has `changed` or `removed` findings needs
  `impact_acknowledgement: {note}` in the merge body; without it the merge is refused with
  `review_acknowledgement_required` and the counts. The acknowledgement is recorded with the
  head, the curator, the time and the counts it covered.
- **Decisions** (Q-115 (b)), only after the merge, one per dependent and never replaced:
  `carry_forward` (only for `unchanged` and `moved`, with the anchor at the new document
  version and the new span), `re_review`, `re_run`, `withdraw`, `keep_historical`.
  `POST …/impact/carry-forward` is the **one bulk decision** for every undecided unchanged and
  moved finding; `POST …/impact/decisions` records the others. `GET …/impact` shows each
  finding's decision and how many changed or removed ones are still undecided. Records:
  MongoDB `content_impact_decisions` (`records/impact_decisions_mongo.py`).
- **Applying decisions** is each module's job through `DependentSource.apply`. Module B's
  few-shot examples: one proposed project change set moves every carried-forward example's
  `source` to its new anchor. Module D's results (`carried_forward` revisions with their IRIs,
  Q-78's `withdrawn`) and C's Thread subjects are not wired yet; their owners implement the
  same port.

## As built: a new project's first Thread (2026-10-26, app audit)

In a project with no change set yet, **New Thread** showed only "Not found". The dialog
lists the data model versions first, and `GET …/content/versions` answered 404 because the
project had no content record. A Thread binds a data model version (threads.md T-3), so even a
free Thread could not start.

- `GET …/content/versions` lists none (`[]`) before the content exists: a list with no
  entries, not a missing resource.
- `POST /projects/{project}/content` opens the content: it creates the repository with its
  first, empty commit if there is none, and returns the content with `latest_version`. It
  repeats safely and needs `propose_change`, as starting a Thread does.
- The **Start a Thread** dialog in such a project offers the free conversation only. It
  says plainly how to get Workflows: save a working Thread with **Save as Workflow**,
  propose one in the Workflow library (linked), or have an administrator load the DMW
  example library and pin it in the project's bindings. Only **Start** opens the content;
  opening the dialog changes nothing.

## As built: the DMW library every project pins (ADR-0037, 2026-10-27)

- **Required libraries.** `build_content_module(required_libraries=…)` takes a port
  (`RequiredLibraries`) through which module A names the libraries every project keeps
  pinned: the DMW project's, once the installation has one. Edit planning
  (`plan_project_edits`), the path every writer takes, refuses an edit that drops one from a
  project's bindings, including removing the bindings artifact (`definition_invalid`, rule
  `required_library`). Without module A the port names none.
- **Project starts** (`services/process/project_starts.py`): `start` writes a new project's
  first content, its bindings pinning the library at its latest version with a copy of each
  starter, and leaves a project with items alone; `pin_edit` is the one edit that pins a
  library at its latest version, keeping the rest of the stored bindings as written. A
  project with items is offered it as a change set keyed by version, for the first pin and
  every newer version alike (ADR-0037 D2, D3; Johannes, 2026-10-27). The API composes them with module A
  (`api/dmw_library.py`); process-governance.md, "As built: the DMW library is part of DMW".
- **Finding a seed's project.** `find_project_of_item` names the project whose content an
  item was committed to (D-3), by which the installation finds the library a person loaded
  before ADR-0037.

## As built: a proposal that changes nothing opens no change set (batch 15, 2026-10-28)

Built as an owner-approved exception during the batch-15 integration (the orchestrator, 28 Oct):
module B owns the canonical form, so it decides what an edit changes.

- `ProjectChangeSetService.propose` plans every edit's stored result first. An edit whose
  result is the stored blob is no change (it already was, in `item_edits._write`). If none
  remains, no change set opens and the answer is `NothingToChange`, naming the version the
  edits were planned on. If `main` moved after the change set opened and the plan on its new
  base changes nothing, it is scrapped ("Nothing to change."), so none stays open empty.
- `propose_change_set` stays for callers whose edits always change something, such as a
  created item, and refuses `INVALID_VALUE` otherwise.
- `POST /projects/{p}/content/change-sets` answers 201 with the change set, or 200 with
  `{"outcome": "nothing_to_change", "version": ...}`.
- Callers: the seeding loader's layers (`propose_unless_unchanged`: an RDF item is compared
  as written but stored canonically, so a reload of the shipped library over its own state
  proposes nothing); the MCP tool `propose_change_set` (`outcome`); the web app's "Add to
  change set" and term proposals (a notice); the library-update offer (no offer); the
  ontology upgrade's system change (logged, nothing to merge). Tool-run proposals rely on it
  instead of their own unchanged check, which went.
- Not covered: an empty change set an earlier start already left open is still retried by
  the loader and stays refused; a curator scraps it once in Reviews. The companion app's
  model proposals refuse "nothing to change", because their admission states require a
  change set.

