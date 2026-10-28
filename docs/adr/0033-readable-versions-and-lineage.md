# ADR-0033: Versions people can read: semantic version labels, and update or derive

- Status: Accepted by Johannes, 2026-10-27, morning ("Yes please"); [his words](../sources/johannes-intent-2026-10-26.md#accepting-the-adrs-the-safety-questions-memories-and-libgit2-27-oct-morning).
- Date: 2026-10-27
- Decider: Johannes
- Requirements: FR-VERSION-1, FR-VERSION-3, FR-WF-2, FR-WF-7, FR-THREAD-5, FR-CORPUS-3
  ([requirements](../requirements.md)). Proposes a new row, FR-VERSION-14 (Consequences below).
- Decisions: [F29](../decisions-frontend.md#f29--versions-people-can-read-semantic-versions-aware-of-their-changes),
  [F33](../decisions-frontend.md#f33--the-thread-view-of-a-running-workflow-the-current-step-first)
  (update or derive), F28 and F30 (version lists). P-16 and P-18
  ([processes.md](../components/processes.md#p-16--derived-workflows-share-definitions-and-expose-ancestry)),
  whose `derived_from` field Johannes approved on 21 Oct.
- Works with: [ADR-0028](0028-who-may-merge-their-own-change.md) (D2's `change_class`),
  [ADR-0032](0032-typed-inputs-and-outputs.md) (compatibility of steps and Workflows),
  [ADR-0003](0003-built-in-versioning-and-collaboration.md) and
  [ADR-0018](0018-curated-artifacts-and-local-derived-data.md).

## Context

A version is `<item id>@<blob id>` (W-4, W-5), and the screen shows it that way. The start
dialog lists every merged change set as a "content version". v1 bumped a semantic version
with a changelog on each ontology upload.

Johannes decided F29: "every item, corpus and Workflow gets its own semantic version from
1.0.0; DMW proposes the bump from the kind of change (editorial: patch; adding: minor; removing
or changing meaning: major), and the person merging confirms or changes it". The research
behind it is R-9 (`.local/ux-review/thread-run-view/report.md`). On F33 he chose two named
buttons: "Update ‹Workflow› to 1.3.0" or "Save as a new Workflow derived from ‹Workflow› 1.2.0"
([his words](../sources/johannes-intent-2026-10-27-frontend.md#update-or-derive-as-two-named-buttons-f33)).

The hard part to reverse is where labels are stored. Once a label has been shown and cited, it
must keep meaning the same version.

## Options (where labels live)

1. **A · A `version` field in each item file.** The label is reviewed with the change, but the
   person merging picks the bump at merge time. That means one more commit after the checks ran
   on the exact head (ADR-0026, E-08). Rejected.
2. **B · Trailers in the merge commit, written by module B's merge (recommended).** For example
   `DMW-Version: extract-claims 1.2.0`. The label is immutable like the version it names, and it
   travels with every clone, mirror and backup. It needs no extra head. A derived index answers
   lookups and can be rebuilt from the history (ADR-0018).
3. **C · Git notes on the merge commit.** No head change and correctable, but the notes ref must
   be added to mirrors and backups (FR-VERSION-8, ADR-0027), and correctable is the wrong
   property for a label.
4. **D · Only in the server's database.** Simple, but a Git-only backup loses the labels, and
   ADR-0003 makes Git the truth for versioned content.

## Decision

Option B, and:

- **D1 · What carries a label.** Each item (Workflows and steps included), each corpus, and the
  project's content as a whole. A label maps to exactly one version reference. The hash stays
  the identity and can be copied under Details, but it is never the main text. A "content
  version" is shown by its own label and its change line, and lists name the labels of what it
  changed. (Corrected 27 Oct, night, from his words: "We should assign initial version on first
  project start at 1.0.0 for all things"
  ([his words](../sources/johannes-intent-2026-10-27-frontend.md)). The draft read "every item,
  corpus and Workflow" literally and gave the content as a whole no label.)
- **D2 · Start at 1.0.0.** A new item or corpus starts at 1.0.0 at its first merge. Existing items
  get 1.0.0 at their current version through one labelling commit per repository: an empty
  commit with trailers only. Older versions show their date and change line, without a label.
- **D3 · DMW proposes the bump; the person merging decides.** A pure function in module B,
  `version_bump(kind, base, head)`, gives one of three results:
  - patch, when ADR-0028's `change_class` is `editorial`;
  - minor, when something was only added (new terms, steps, or optional inputs and outputs);
  - major, when something was removed or renamed, a signature changed, an input became
    required, or an input or output changed kind.

  For steps and Workflows, compatibility is judged against ADR-0032's declarations. A prompt
  change is proposed as minor ("the method may change"), with the hint "major if it changes
  what the step does"; the person merging can raise or lower it. (That reading is ours, not his
  words.) The project content as a whole is proposed the largest bump of its items: an added
  item minor, a removed one major. The review shows "Draft based on 1.2.0 · proposes 1.3.0 ·
  why"; the person merging confirms or changes it, with a change line.
- **D4 · Update or derive (F33).** "Update ‹W› to 1.3.0" makes a new version of the same item.
  "Save as a new Workflow derived from ‹W› 1.2.0" makes a new item at 1.0.0, whose P-18
  `derived_from` names the exact source version and whose steps stay shared pins. Update is the
  default when the person curates W and its purpose stays. Derive is the default for a library
  Workflow they don't curate, or when the method changes. Either way the current run continues
  as a branch (T-10).
- **D5 · Lists that know their changes.** A version list for a context (a document, a Workflow)
  shows only versions whose change touched something that context reads: the Workflow's pinned
  closure and the items behind its roles. Entries read "Extract claims 1.2.0 · Better date
  handling".

## Consequences

- No more hashes on screen. Exact references stay copyable, and provenance (T-14) is unchanged.
- Module B gains `version_bump`, the trailer codec, the labelling commit and a derived label
  index. The merge intent takes the confirmed labels. The web app shows labels wherever a
  version is chosen or cited.
- A library's items are labelled in the library's own project. A pinning project shows the
  library's labels.
- Proposed requirement row **FR-VERSION-14**: its text is the proposed row in
  [requirements.md §6.3](../requirements.md#63-versions-and-review-version) (28 Oct, provisional,
  awaiting Johannes's acceptance), widened to D1's corrected scope: every item, every corpus and
  the project's content as a whole.
- **First built provisionally:** D3's function, the label index, D4's two buttons and the
  display. The provisional implementation described here kept labels only in the derived
  index and wrote no trailer or labelling commit, so nothing permanent entered a project's
  history. Johannes accepted this ADR on 27 October.

## As built, provisionally (27 Oct, night, package P5)

- **The index is derived and rebuilt on read** (module B `content/versions/label_history.py`,
  `services/versions/version_labels.py`). It folds each collection's main-branch first-parent
  history, oldest first: the first commit labels everything 1.0.0; each later commit bumps what
  it changed. A merge commit already names its change set (`DMW-Change-Set`); that change set's
  merge decision holds what the person merging confirmed, in the existing `ReleaseNote` (change
  line, the bump of the content as a whole, and now a bump per modified item). Without one,
  DMW's proposal stands. Dropping the index and reading again gives the same labels. The
  accepted target reads confirmations from durable trailers. This implementation record does
  not establish that the trailer migration is complete.
- **From the project's start** (28 Oct, demo-seeds, H-14). Where a project content repository
  records its start (`refs/dmw/start`, content.md), the fold begins there and reads the start
  as a first commit, so a seed's project is at 1.0.0 after its seed, whatever history its
  load replayed; the commits before carry no label. A repository without a start folds from
  its first commit, as before. So D1's "forever" holds from a project's start: labels read
  while a seed still loads its project are provisional and change when it starts (open item
  for Johannes: scope D1 to labels issued from the start).
- **One owner for the reasons.** `change_reasons` reads both versions of an item once;
  ADR-0028-D2's `change_class` (accepted, not built before) and D3's `version_bump` both judge
  those reasons, so the merge rules and the labels cannot disagree. Steps are judged by the
  signature every step kind already exposes (`slots()`, output parts); ADR-0032's declarations
  replace that one function.
- **The merge intent** is `ReviewService.merge(…, release=ReleaseNote)`. It refuses a confirmed
  bump for an item the reviewed head doesn't modify. The v1-style single "version label"
  select of the merge form is superseded by the per-subject confirmation.
- **Before an edit exists, F33's choice proposes minor** (a prompt or method change); with the
  draft change set, its proposal. Derive is the default for a library Workflow, one the person
  doesn't curate, or a proposed major bump; Update is offered only for the project's own
  Workflows (a library's Workflow is updated in the library).
- **D5's list** keeps a content version when its change labelled an item the Workflow reaches
  through its references (the process index), an item behind a role, or the bindings.
