# ADR-0028: Who may merge their own change is a project setting, per kind of change and role

- Status: Accepted, Johannes, 2026-10-26 (D24). The defaults are accepted as defaults. Who may accept which
  kind of change is configurable in the permission system: per person, per group, or by general rules. Groups
  don't exist in module A yet; they are new ([his words](../sources/johannes-intent-2026-10-26.md#answers-to-d23d37-evening)).
- Date: 2026-10-26
- Decider: Johannes
- Requirements: FR-ACCESS-3, FR-VERSION-3, FR-VERSION-4, NFR-13, NFR-16
  ([requirements](../requirements.md)).
- Sources: Johannes, 19 Oct: “With ofc someone to review and approve it ultimately, but the
  permission system needs to be flexible enough that the admins can decide who does that”
  ([Intent19]); D3, 26 Oct: “Ultimately this needs to be a setting for the project, and
  for minor steps yes the creator might take that action, especially if they have the
  curator role. This is a permission system and setting question rather than a specific
  one” ([Intent26]).
- Resolves: the provisional default `creator_curates = true` (audit AUD-49, D-08,
  [process retro PR-11][Retro]). Works with [ADR-0026] (review as a process step).

## Context

Three questions are mixed up today:

1. **Who curates an item.** Module A's curator assignments, additive by kind or item
   (Q-29). `creator_curates` gives a project's creator a kind-wide assignment for every
   curatable kind ([accounts, As built J-1][Accounts]).
2. **Whose approval counts for a merge.** Module B's R-2: every touched item needs an
   approval by one of its curators at the head, and the merger's own coverage counts
   ([reviews R-2][Reviews]). So a creator who curates everything merges their own change
   with no second look. Every MVP walkthrough relies on this.
3. **The one exception:** four eyes on executable items (tools, skills with code). It is an
   installation setting, `[content.reviews] executable_items_require_second_reviewer`
   (`always`, `when_shared`, `never`; default `when_shared`), applied in the pure rule
   `counted_coverage` ([rules]).

Johannes's answer moves question 2 into the permission system, as a project setting. The
app-bugs package already made the merge record honest: each merge decision carries
`merge_approvers`, empty when the merge was the merger's own only approval
([reviews, As built 2026-10-26][MergeRecord], `c30264f0` on `wt/app-bugs`). It left open
whether a typed reason is required again (FR-VERSION-3).

## Options

**Where the setting lives.**

1. **S-a · A module A project setting with history (recommended).** Stored by A, changed
   by project administrators, every change an immutable event in the permission history
   (Q-67). A owns permissions; history already answers “what held at time T”.
2. **S-b · A reviewed project item**, `dmw-review-policy/1`, read at `main` like PG-8's
   proposed curation rules. Governance as data, diffable and exportable. But a policy
   change needs a review under the old policy, bootstrapping a project needs a special
   case, and module B would hold a permission fact A owns.
3. **S-c · Installation configuration only** (today's four-eyes setting). Rejected by D3:
   it must be a project setting.

**How fine the setting is.**

1. **G-a · Per kind of change and project role (recommended).** A small table, readable
   on one screen.
2. **G-b · Per kind of change only.** Simpler, but an administrator cannot let project
   administrators self-merge where contributors may not.
3. **G-c · Per curator assignment** (“may approve own changes” on each assignment), like
   GitHub's bypass list. Most flexible; easy to lose track of. Can be added later on top
   of G-a.

**What “minor” means.**

1. **M-a · Only editorial changes are minor by default (recommended).** Names,
   descriptions, labels and comments; nothing that changes what runs or what data means.
2. **M-b · Editorial and process changes are minor by default.** Prompts, steps and
   Workflows could then be self-merged in teams. Faster; a prompt change can change every
   later result.

## Decision (proposed)

S-a, G-a and M-a.

### ADR-0028-D1 · Self-merge, defined

A merge is a **self-merge for an item** when that item's coverage comes only from an
author of the change: whoever opened the change set or committed to it. For knowledge
data, the author is the person whose working state the result is (K-9a).

Merging still needs curator coverage (R-2, unchanged). This ADR decides only whether an
author's own coverage counts for an item. The four-eyes rule for executable items becomes
one row of the same policy.

### ADR-0028-D2 · Kinds of change, applied by a machine

Module B classifies every touched item with a pure function
`change_class(kind, base, head)`. It owns the items and the diffs (R-5, FR-VERSION-7).
An item's class is the highest that applies; an added or deleted item is never
`editorial`; anything not recognised is classed as `governance`.

| Class | Applies when | Examples |
|---|---|---|
| `editorial` | Only `name` or `description` changed (process items); or, in an ontology module, only annotation triples changed (`rdfs:label`, `rdfs:comment`, SKOS labels and notes, `dcterms:description`), and the conflict check finds no added, removed, renamed or signature-changed term | fix a typo in a step name; add a German label |
| `process` | Any other change to a prompt, step, Workflow, label list without changed term links, artifact, few-shot example, capability override, or Markdown-only skill | reword a prompt; add a step |
| `data_model` | Any other ontology change; any shapes or competency-question change (model or process graph); a label list whose term links change | add a class; tighten a shape |
| `executable` | A tool; a skill with any bundled file other than Markdown (R-2's existing rule) | change a converter |
| `governance` | A bindings item (library pins, role targets); a lifecycle change (deprecate, retire); anything unclassified | a library bump; retire a step |
| `corpus` | A corpus change set (re-import, source update) | new source commit |
| `knowledge_data` | Accepting a proposed result into shared knowledge data (K-9a) | accept one's own extraction |

Line counts play no part: a one-line change can remove a class. The class is computed per
head and shown in the review. Amended 28 Oct (night) for display hints and translation
entries ([below](#amendment-28-oct-night-display-hints-and-translation-entries-are-editorial)).

### ADR-0028-D3 · The project's self-merge policy

A table: kind of change × the author's project role → one value.

| Value | The author's own coverage counts … |
|---|---|
| `allowed` | always |
| `only_without_other_curator` | only while no other project member curates that item |
| `only_when_alone` | only while the author is the project's only member (today's `when_shared`) |
| `never` | never; another curator must approve that item at the head |

**Recommended defaults** for a new project:

| Kind of change | Contributor | Project administrator |
|---|---|---|
| `editorial` | `allowed` | `allowed` |
| `process` | `only_without_other_curator` | `only_without_other_curator` |
| `data_model` | `only_when_alone` | `only_when_alone` |
| `executable` | `only_when_alone` | `only_when_alone` |
| `governance` | `only_when_alone` | `only_when_alone` |
| `corpus` | `allowed` | `allowed` |
| `knowledge_data` | `only_without_other_curator` | `only_without_other_curator` |

Why these: a solo project stays easy (everything merges); a team gets four eyes on the
data model, tools and governance, as Johannes asked on 19 Oct; a curator who is the only
curator of some process items is not blocked by nobody being able to review them;
editorial fixes never wait. `corpus` follows Q-30's decision: a re-import goes through
review, or a curator does it directly. `executable` keeps today's protection (H-1).

Readers cannot author changes, so they need no column. Account administrators are not
implicit curators (Q-29) and follow the row of their project role.

**Installation defaults.** `[accounts.self_merge_defaults]` holds the table a new project
starts with. The existing `[content.reviews] executable_items_require_second_reviewer`
maps onto the `executable` row (`when_shared` → `only_when_alone`, `always` → `never`,
`never` → `allowed`) and is then removed. Existing projects get the installation defaults,
recorded as a `reconstructed` policy event, as Q-67 did for memberships.

### ADR-0028-D4 · Administrators control it per project

- A new project action, `manage_review_policy`, for project administrators and account
  administrators (as `manage_curators`). Project settings show the table with the values
  above, in English and German.
- Each change is an immutable `review_policy_changed` event with actor, time and a
  required reason. `permissions_at(project, T)` also answers the policy at T.
- The policy is read when a decision or merge is recorded, never from the change set's
  head, so a change set cannot change its own rules.
- A loosened rule is visible in every merge that used it (D5). A project administrator
  who loosens a rule and then self-merges leaves that trail in the record.

### ADR-0028-D5 · Evaluation and the merge record

```mermaid
flowchart TD
  T[Touched item at the head] --> C[B: change_class]
  C --> P[A: policy value for class and author's role]
  P --> Q{Author's own coverage counts?}
  Q -->|allowed| Y[counts]
  Q -->|only_without_other_curator| O{Another member curates it?}
  Q -->|only_when_alone| S{Project has one member?}
  Q -->|never| N[does not count]
  O -->|no| Y
  O -->|yes| N
  S -->|yes| Y
  S -->|no| N
  N --> R[Another curator must approve at this head]
```

- The API asks A for the policy, the author's project role, the member count and, per
  touched item, whether another member curates it. It hands B these facts. B never checks
  permissions (architecture §4.3).
- B's pure rule generalises: `counted_coverage` asks `author_coverage_counts(item)`
  instead of `is_executable(item)`. `review_summary` (R-4) lists, per item, why it needs
  another curator: “data model change; project rule `only_when_alone`”.
- [ADR-0026]'s review step shows this and requests the curators who can cover the items.
- **The merge record** keeps `merge_approvers` and adds `self_merged_items`: the items the
  merger's own coverage carried, each with its class, the rule value and the policy event
  that set it. The web app words it: “Merged by Ana without a separate approval: editorial
  change (project rule since 26 Oct, set by Ben)”, or “after approval by Ben and Cleo”.
- The same applies to accepting knowledge data (D's acceptance decision records the same
  fields).

### ADR-0028-D6 · A reason with every outcome (FR-VERSION-3)

FR-VERSION-3 asks for reviewer, time and reason with every outcome.

1. **R-a · A typed reason is always required.** Strict; turns into “ok” for routine merges.
2. **R-b · Required when any item is self-merged; optional otherwise (recommended).** With a
   separate approval, the approvals are the recorded reason, plus optional words. Without
   one, the merger's words are the only review argument, so they are required.
3. **R-c · Optional always** (today on `wt/app-bugs`). The record names the approvals but
   may have no reason at all.

Request changes and scrap keep their required comment (R-1). Rejecting knowledge data
keeps its required reason; a self-accepted result needs one under R-b.

### ADR-0028-D7 · `creator_curates` keeps one meaning

`creator_curates` stays: the creator gets kind-wide curator assignments, so a new project
has a curator for every kind. It no longer implies self-merge; this policy decides that.
Its default `true` is then a convenience, not an authority decision, and its provisional
status ends with this ADR. Whose review a seeded item carries stays Q-138.

## Consequences

- One rule replaces the special case for tools; the four-eyes setting moves from the
  installation to the project.
- Solo work keeps its speed. A team gets four eyes by default where it matters, and the
  administrator can tighten or loosen per project.
- The merge record says why a merge needed no second person.
- New work, part of [ADR-0026] slice 2 (2–3 days): the classifier in B, the policy and its
  events in A, the generalised rule, the setting page, the record fields, specs (accounts,
  reviews, knowledge-data).
- Later, if wanted: per-assignment exceptions (G-c), and PG-8's curation rules as a
  reviewed item, which could also hold this table (S-b).

## Amendment (28 Oct, night): display hints and translation entries are editorial

- Status: Accepted by Johannes, 28 Oct (night): "3. yes thats correct"
  ([his words](../sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening),
  `:1328`). Proposed with PF-8 and PF-12 (`.local/design-proposals/2026-10-28-planned-features.md`).
- D2's `editorial` row gains two cases:
  - **Display hints.** A shapes change whose triple diff touches only display hints:
    `sh:name`, `sh:description`, `sh:order`, `sh:group`, the declaration, labels and comments
    of an `sh:PropertyGroup`, `dash:viewer` and `dash:editor`, besides D2's annotation triples.
    SHACL processors ignore them ([SHACL §2.3.2](https://www.w3.org/TR/shacl/#nonValidation)),
    and DMW runs no SHACL rules, so they never change what is checked.
  - **Translation entries.** A translation catalogue change that only adds or edits entries
    whose source digest matches the current source text (PF-8), as D2's own example "add a
    German label".
- Who may merge an editorial change stays the project's policy (D3).
- Built: display hints in `change_class`
  (`server/src/dmw/content/versions/item_changes.py`, `_is_display_triple`), so such a change
  is also a patch version (ADR-0033 D3). Translation entries are classified when PF-8's
  catalogue exists; no item holds them yet. DMW's own view terms (PF-12) join the list with
  the views-as-data ADR.

## Amendment (1 Nov 2026): groups as permission sets

- Status: Accepted by Johannes, 1 Nov 2026 ("signing off the recommendationd on perm changes",
  [his words](../sources/johannes-intent-2026-10-26.md)), with permissions revision 3
  (accounts.md, "Groups as permission sets").
- **D3:** project roles become starter groups. The table keeps its two columns and its
  stored values: "project administrator" now means the author is in the project's
  Administrators group, "contributor" any other author. Nothing stored changes.
- **D4:** `manage_review_policy` is the permission "Change the project's rules".
- **D5:** the API asks module A for the author's column (whether they are in the project's
  Administrators) instead of their role; the merge record names that column. Who may approve
  stays curation, now the Curate permission of a group or an item curator.
- **D7:** `creator_curates` makes the creator a member of the project's Curators group, which
  curates every kind, instead of giving them one assignment per kind.
- D24's "configurable … either individually, by a group or general rules" is met by item
  curators (individually), groups with Curate (by a group) and this table (general rules).
- Only the enforced row (tools and skills with code) shows on screen until ADR-0026 slice 2
  classifies every change.

## Amendment (25 Nov 2026): members merge their own routine process work

- Status: Johannes's decisions of 25 Nov 15:16, in his words
  ([his answers](../sources/johannes-intent-2026-10-27-frontend.md#his-answers-to-the-waiting-decisions-25-nov-1516)).
  F-A: "Yes ofc that is minimum!" G: "No in this case we do apply those to RG unless someone set
  that manually different!" Context, 24 Nov: "we need to stop being so aggressive on nobody being
  actually able to use our platform". Where his words leave the boundary open, the reading below is
  the orchestrator's, **built provisionally, awaiting acceptance**.
- **D1, own-change coverage.** An author of a change set who may propose changes in the project
  now covers, by merging it, the touched items that are their routine process work, without
  curating them: Workflows, steps and artifacts whose every changed file is an `editorial` or
  `process` change (D2), each side of it of a routine class. A removed item, a file that does not
  parse as the item's definition, every other kind and every other class are never routine, so
  tools, skills, the data model, lifecycle changes and bindings keep their curators. Only a merge
  counts own work; approvals and marks record curation alone. Coverage by curation is unchanged.
- **D3, the `process` row** decides that coverage for every routine item, in the author's column,
  and nothing else changes in what a curator's own coverage counts for. Its default becomes
  `allowed` for both columns.
- **Protected shared items.** An item someone else curates by an item-specific curator assignment
  is kept for that curator, whatever the row says. Kind-wide curation (a group with Curate) does not
  protect an item: in a team project every kind has a curator, so it would keep everything.
- **Narrow alternative, not built:** count only the items the change set adds as the author's own.
  It is the cheapest certain reading of "their own"; DMW records no creator per item, so an existing
  item's author cannot be read from the data.
- **Existing projects (G).** A one-time start-up step moves the `process` row from
  `only_without_other_curator` to `allowed`, column by column, in the installation's defaults for
  new projects and in every project, where every record of that history kept the old value. A value
  any record holds otherwise counts as set by hand and stays. Each move is an ordinary rules record
  by the installation's account with his words as the reason. A first start only marks it.
- The Rules tab shows the `process` row beside the executable one.
- Not yet: the merge record's `self_merged_items` (D5) and a required reason when no one else
  approved (D6, R-b).

## Amendment (14 Dec 2026): members are trusted; review is a stricter setting

- Status: Johannes's decisions of 14 Dec, in his words. 13:18: "Everyone must be able  to
  create their tools and sahre them within a project, the people in the project are trusted and
  maintainaers can share it and people can take tools as wished, curation is a necessary
  exactra setting for projects that don#T trust their memebers, we don't want these
  blockers!" 13:20: "So no we do not want the extra approve step, i think i said that now so
  many times that i am sick and tireed of having to repeat it over and over we want
  frictionless working environments, people can aleady set usage of their PC and select that
  they opt in and out of tools under their preferences i assume". It replaces D3's recommended
  defaults (the table above) and the 25 Nov amendment's "tools, skills, the data model,
  lifecycle changes and bindings keep their curators" for the default.
- **Own work is one rule.** An author of a change set who may propose changes in the project
  covers, by merging it, every touched item as their own work, decided by the row of the item's
  class in their column (D2, D3), the `process` row for a routine class. The list of kinds that
  could be own work (Workflows, steps and artifacts) is gone. An item with a removed file is
  never own work. An item someone else curates by an item-specific assignment stays theirs.
  Only a merge counts own work, and only one of the change set's authors': the author of a
  change an agent proposes in a Run is the Run's host, and a Run's merge step merges as the
  person who answered it.
- **Defaults.** `editorial`, `process`, `data_model`, `executable` and `governance` are
  `allowed` in both columns; `corpus` and `knowledge_data`, which no change yields, keep theirs.
  A project that wants review sets a row to `only_without_other_curator` (another curator of
  the item approves, where there is one), `only_when_alone` (another curator approves once the
  project has more members: the old default) or `never` (another curator always approves). The
  routine rows still never restrict a curator's own coverage.
- **Existing projects.** As in G of 25 Nov: a one-time start-up step
  (`permission_defaults_2026_12_14`) moves `data_model`, `executable` and `governance` from
  `only_when_alone` to `allowed`, column by column, in the installation's defaults for new
  projects and in every project, where every record of that history kept the old value.
- **What stays.** The installation needs no second reviewer only in its own project "DMW"
  (ADR-0037 D1). Whether a tool runs on a person's PC is their own setting for that PC (New
  tool versions, Automatic by default; connector.md TA-3); `executable` keeps no other
  protection (H-1).

## Decisions for Johannes

1. **ADR-0028-Q1 · Where the setting lives.** **Recommend S-a**, a project setting in
   module A with history.
2. **ADR-0028-Q2 · How fine.** **Recommend G-a**, kind of change × project role.
3. **ADR-0028-Q3 · What is minor by default.** **Recommend M-a**, editorial only.
4. **ADR-0028-Q4 · The default table** in D3. **Recommend as shown.**
5. **ADR-0028-Q5 · Reason with a merge.** **Recommend R-b**: required when nobody else
   approved.

[Intent19]: ../sources/johannes-intent-2026-10-19.md
[Intent26]: ../sources/johannes-intent-2026-10-26.md#answers-to-the-decisions-d1d16-docsdecisions-pending-2026-10-26md
[Retro]: ../process-retro-2026-10-20.md
[ADR-0026]: 0026-reviews-and-server-actions-as-process-steps.md
[Accounts]: ../components/accounts.md#as-built-members-create-projects-j-1
[Reviews]: ../components/reviews.md#r-2--merge-needs-every-touched-items-curator
[MergeRecord]: ../components/reviews.md
[rules]: ../../server/src/dmw/content/reviews/rules.py
