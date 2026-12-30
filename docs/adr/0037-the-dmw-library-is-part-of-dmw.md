# ADR-0037: The DMW library is part of DMW: it installs itself, every project pins it, updates are reviewed

- Status: Accepted by Johannes, 2026-10-27, late afternoon (proposal approved). His words:
  "Yes please proposal approved", and for DMW as its own project, "I take the recommendations
  and refer to 1" ([verbatim](../sources/johannes-intent-2026-10-26.md#his-answers-to-the-eight-decisions-27-oct-late-afternoon)).
- Amended by Johannes, 2026-10-27, evening: the core is read-only and ships with each release;
  nothing writes into a project with items without its review. His words: "i would hope that
  there isa release core for the DMW itself which comeswith the software release/rollout, and
  the PRs to that DMW are only project specific, while ofc projects can manually post PRs to
  us, i would leave them to it expandign their own DMW base methodology to their liking"
  ([verbatim](../sources/johannes-intent-2026-10-26.md#the-dmw-core-and-bundled-agents-27-oct-evening)).
  This changes D1's four-eyes exemption, D2's pin into a project with items and D5, and adds
  D7.
- Amendment 3 (2 Nov), **proposed, built provisionally, awaiting acceptance**: the library
  version a release ships applies with it, a first pin included; what a person changes stays
  reviewed. It narrows D2 and D3.
- Amendment 4 (30 Dec), **built provisionally, awaiting acceptance** (PRV-197): of the versions
  its history records, the library's load checks the process graph at the last one only. It
  narrows D1.
- Date: 2026-10-27
- Decider: Johannes
- Requirements: FR-WF-1, FR-WF-2, FR-WF-7, FR-VERSION-1, NFR-4, NFR-16 ([requirements](../requirements.md)).
- Amends: [ADR-0021](0021-the-process-library-is-a-governed-data-model.md) (who loads the library and who
  owns it) and the provisional F16 build ([process-governance.md](../components/process-governance.md),
  "As built: new projects pin libraries"). Works with [ADR-0029](0029-the-process-data-model-is-its-own-project.md)
  (the DMW project is where its process model will live) and [ADR-0031](0031-work-happens-in-threads.md)
  D2 (an edit is a Thread of "Edit an item").

## Context

Until now the DMW library was a project like any other. An administrator loaded it with
`just seed-library <email>`. It belonged to that person's account, and
`--pin-into-new-projects` put it on the installation's list `new_project_libraries`. A new
project pinned what that list named, admitted as the administrator who made the list (JD-2).
An older project without content had an "Add the DMW library" button. A project that pinned no
library with "Edit an item" opened the bare edit form outside a Thread, which bypasses ADR-0031
D2 (E-1).

So a fresh installation ran no Workflow until someone did an admin step. The library depended
on one person's account. Who may add the library to a project was an open question. RG's
converter shipped to every project.

## Decision

### D1 · It installs itself

- **The installation has an identity of its own.** It is an account of kind `installation`,
  named "DMW". It has no password and can't sign in. It doesn't show in user lists or member
  suggestions. Nobody can disable it. It authenticates only in process, with the
  authentication method `installation`.
- **At every server start,** after the modules are open, the server ensures the DMW library.
  It finds the DMW project or makes it, then loads the library seed this release ships
  (`server/seed/library`, setting `server.dmw_library_seed_directory`). The loader is the existing
  seed loader (`dmw.seeding`). It runs inside the server, signed in as the installation, over
  an in-process transport to the server's own API. Its writes therefore pass the same
  checks, change sets and merges as any other client's, but for amendment 4. A run that finds everything in place
  adds nothing. A release with a changed seed merges the difference: that merge publishes the
  new version.
- **Four eyes are for people** (decided by Johannes 2026-10-27). The installation merges
  without a second reviewer only when it installs the shipped core into its own project
  "DMW", because what it ships was reviewed where DMW is built. In every other project it
  is no exception: what it offers there, people review. It counts as no member when the
  executable merge rule asks whether a project has another person to review. Without this,
  an adopted library project, with its person and the installation, could not take a
  release that changes a tool.
- **The composition root runs it.** `dmw.entry_point` hands the job to the application. It is
  the only module besides tests that may import `dmw.seeding` (import contract
  `nothing-imports-seeding`). Seeding stays an API client (`seeding-is-an-api-client`).
- **Removed:** `just seed-library`, `dmw-seed-processes --pin-into-new-projects`, and the seed
  client's `pin_into_new_projects`.

### D2 · Every project always has it

- **At creation,** a new project pins the DMW library at its latest version, with a copy of each
  starter, as before (ADR-0021, F16). The installation admits the pin. Only a version this
  start finished loading is offered: while the load runs, a new project stays empty and
  starts in the reconciliation that follows. A creator may ask for an empty project
  instead (`start_with_dmw_library: false`): a seed does, because its own bindings pin the
  library. Module A keeps the creator's choice with the project, and no start writes into
  a project made empty.
- **At every server start,** each project that doesn't pin the DMW library gets it. An
  empty project whose creator asked for it starts then, on the creator's behalf, also when
  an earlier start ended before its load finished. An empty project is otherwise left as
  its creator made it. A project with items
  is offered the pin as a change set from the installation, the same offer as a newer
  version (D3): nothing writes into a project's namespace without that project's review
  (Johannes, 2026-10-27).
  Until its curators merge it, the project has no "Edit an item", so "Edit" offers only
  the agent.
- **It can't be unpinned.** Module B's edit planning is the one path every writer takes. It
  refuses an edit that drops a required library from a project's bindings, including removing
  the bindings artifact. Module A names the required library through a content port.
- **A project can still replace any single Workflow** with its own. Its bindings' `workflows`
  name what it runs, and its own Workflow can be derived from the library's.
- **Every project may pin it.** Admission (JD-2) lets any project pin the DMW library, whatever
  the caller can read and whatever the DMW project's `pinning_projects` rule says.
- **Removed:** the installation setting `new_project_libraries` and its
  `new_project_libraries_admitted_by`, the route `POST /projects/{id}/content/new-project-libraries`,
  the creation flag `pin_new_project_libraries`, the "Add the DMW library" button, and with them
  the open question of who may add the library.

### D3 · Updates stay reviewed

- **When a server start publishes a newer version,** each project with items that pins an
  older one, or none yet (D2), gets a change set from the installation. The change set
  replaces the bindings' pin with the new version, or adds it. This is the bump flow that
  already exists: a reviewed edit of the bindings (process-governance.md PG-5). The
  project's curators review and merge it as any other.
- **One offer per version.** The offer is keyed by version, so a restart doesn't open a second
  change set for the same version.
- **Every version carries the basics:** "Edit an item", "Keep a memory", "Review memories" and
  "Ingest text documents". A seed test keeps it so.

### D4 · Only the basics

- **Items that serve one domain leave the DMW library.** For RG these are "Update the source",
  with its step and the reviewed tool `convert_rg_source`, and "Render the regests", with its
  step and the tool `render_regests` that runs Daniel's regest viewer.
- **They move to an RG library,** the seed `server/seed/rg-library`. Item IDs are unique on a
  server, so they move as new items there. The DMW library's next version removes the old
  items in one reviewed change set (the seed's `retired` list). Older library versions keep
  them, so history that pinned them still resolves.
- **The RG seed pins both:** the RG library, which it loads, and the installation's DMW
  library, which it doesn't load.

### D5 · The DMW project is the read-only core

- **The installation's library lives as the project "DMW",** owned by the installation. The
  installation account is its project administrator. Module A records which project it is.
- **It is read-only for people** (Johannes, 2026-10-27). Its content changes only through
  software releases, which are reviewed upstream in the DMW repository. People, its
  members and account administrators alike, may read it and clone its repository; they
  may not propose, review, comment, keep project memories, or manage its members, invitations
  or rules there. The installation alone writes it, through D1's load. Open: a memory a
  person kept there before adoption stays theirs to edit; the memories module would need a
  write right to close that.
- **Later, it is where the process vocabulary and the library are managed,** through DMW's own
  Threads, reviews and releases (ADR-0029).
- **Built now:** the project and its ownership.
- **Not built:** moving the vocabulary in. A research-backed rework of the vocabulary comes
  first.

### D6 · No bypass for edits (E-1)

- **"Edit" by hand always opens a Thread of "Edit an item"** (ADR-0031 D2). The transitional
  fallback to the bare form is removed. Every project pins the library that ships "Edit an
  item", so the fallback has no case left.

### D7 · Contributing to the core

- **Projects extend their own methodology.** A project replaces or derives any Workflow in
  its own namespace (D2), through its own reviews.
- **As built: deriving library items (PK-12, 31 Oct; built provisionally, awaiting
  acceptance).** A project changes an item of a library it pins with one `derive` edit: the
  exact version changed (`source`), the changed content, and the Workflow version the request
  is about (`within`). Module B expands it into the ordinary edits of one change set:
  - the changed item under a new ID that records `source` in `derived_from` (Workflows and
    steps; other kinds are copied without ancestry);
  - a copy of each library Workflow on the way to `within`, each recording the exact version
    it copies and pinning its child's new version;
  - the project's own Workflows on the way, replaced in place;
  - the bindings' `workflows` moved from the root to its copy where they named the root.

  Every placement of that version within the root gets the one copy; everything else keeps its
  exact pins; no library is cloned. Proposal, checks, review and all-or-nothing merge apply
  unchanged, and every admission (new pins, required libraries, a Thread turn's item kinds,
  the edits one commit may make) sees the expanded edits. Saved again under the same copy ID,
  a derivation continues. A replace of a library item is never read as a derivation, and there
  is no runtime override map. Readers of what a run executes (the run closure, the
  process-ontology upgrade, conflict propagation) don't follow recorded lineage (FR-WF-7).
- **Contributing to the core is a pull request to the DMW repository** (`server/seed/library`).
  It is reviewed there and reaches every installation with the next release, which offers it
  to each project for review (D3). DMW opens no pull request by itself.

## Amendment 2 (28 Oct): project-specific items, an administrators-only core, and the release executor

- Status: **built provisionally, awaiting acceptance** (the orchestrator, under Johannes's
  overnight delegation of 28 Oct,
  [his words](../sources/johannes-intent-2026-10-26.md#overnight-decisions-and-memories-back-to-their-existing-design-28-oct-night)).
  Records F63, F62 and R1 ([decisions-frontend.md](../decisions-frontend.md)). Nothing of it is
  built yet. The first amendment (27 Oct, evening) is in the status line above.
- **D4, project-specific items live in their project (F63).** Items that serve one domain still
  leave the DMW library. They live in the project that uses them, not in a library of their own:
  RG's "Update the source" (with its step and the tool `convert_rg_source`) and "Render the
  regests" (with its step and the tool `render_regests`) move into the RG project. A library
  project exists only for items several projects share; the DMW core stays a library. Every new
  project pins the DMW basis by default at its first setup, and the projects overview shows which
  basis each project pins. A project moves to a newer basis by a reviewed swap of its pin (D3), or
  adds another basis itself (PG-5's library pins). History stays: the RG library's versions
  remain, and every recorded pin to them resolves. The items move as new items with
  `derived_from` the old ones, as in D4's first move; no historical identity is rewritten. This
  replaces D4's "They move to an RG library" and "The RG seed pins both".
  [His words](../sources/johannes-intent-2026-10-27-frontend.md#names-reasoning-first-memories-the-dmw-basis-chat-with-the-agent-only-v4-to-v8-f63-to-f72)
- **D5, the core is for administrators (F62).** Opening the DMW project itself (its pages,
  history and repository clone) is for account administrators. Other people see it in the
  project list greyed out, marked as protected basis tooling, and can't open it. Its items stay
  readable through every project that pins it (the reference scope of JD-2 and M-3), so no pin,
  run or start changes. This replaces D5's "People, its members and account administrators
  alike, may read it and clone its repository".
  [His words](../sources/johannes-intent-2026-10-27-frontend.md#demo-round-3-continued-28-oct-after-midnight-bfo-the-rg-library-the-top-bar-the-thread-view-f62-onward)
- **D8, releasing the core's ontology (R1, option b).** Johannes alone authorises releases of the
  process ontology. Until the path below is built, the core changes only through software
  releases (D5).
  [His words](../sources/johannes-intent-2026-10-26.md#data-model-page-term-names-r1-m6-4-f83-and-reasonable-28-oct-night)
  - The release is a Workflow of the DMW project (V14): it takes the vocabulary module at a
    version, runs the gate (reasoning, consistency, SHACL, competency questions), generates the
    documentation and publishes the release files. Its run is recorded like every run (V6, V16).
  - The installation executes it. Johannes starts and authorises the run in a designated DMW
    authoring installation. The run records him as the authorising person and the installation
    as the executor. Authorising a release grants no right to propose, review or edit core
    content: the core stays read-only for people.
  - Ordinary installations keep a read-only core and receive releases through software releases
    (D3).
  - A project ontology is released by a person who holds its home project's explicit release
    permission (F17's make-releases permission), through the same kind of Workflow, under the
    existing review rules. Permission to propose edits does not imply it.
- **Open:** the old RG library project is kept, retired, so recorded pins resolve; "admins" are
  account administrators; the authoring installation is named by an installation setting listing
  the accounts that may authorise core releases, empty by default. Publishing through the GitHub
  connection also depends on ADR-0035 (proposed).
- **As built (dmw-project-module, 28 Oct; built provisionally, awaiting acceptance).**
  - D5: module A's `can` (`accounts/domain/permissions.py`) lets account administrators read
    the core and its repository and nobody change it; every other person, whatever role they
    hold there, is refused, on the server, so a direct address fails as the project list
    does (BA11-01). Library items stay readable through a pinning project the person may read
    (`require_readable_item`); the listed core itself names nothing for them (Sol r1).
  - D4's overview: each project in the list carries the DMW basis its pins name
    (`api/dmw_library.py` `project_basis`, from module B's pins): the library version, the
    process ontology release it holds, and the open offer of a newer one. A project that pins
    none shows nothing (BA11-05).
  - F73 and J-15 (a): the DMW library holds the released process ontology as its core module
    (`graph: process`) and the DMW terms beside it, loaded from the files the server ships
    (the kernel's `released-ontologies.toml`, checked by SHA-256 by the one reader every
    reader uses), not copies. The ontologies are developed
    in the project "DMW process ontology" (`server/seed/dmw-process-ontology`), which pins the
    library and holds the same releases as drafts (`graph: model`), with their shapes,
    competency questions and test data.
  - D8, as built (ontology-release, 28 Oct; built provisionally, awaiting acceptance): the
    library Workflow "Release an ontology module" checks the bound model version, renders the
    documentation with pyLODE, has a person who may `make_release` confirm it, and publishes
    ODK's artefacts as a draft pull request through the GitHub App, or in a dry run as its
    output ([ontology-releases.md](../components/ontology-releases.md)). The project "DMW
    process ontology" binds its module and its target (`HisQu/hisqu.github.io`). Not built:
    the authoring installation and its list of authorisers; who may release is the project's
    `make_release`. Shipping a release in the server is still a commit Johannes authorises
    that replaces the shipped file and its digest.

## Amendment 3 (2 Nov): what a release ships applies with it; what a person changes stays reviewed

- Status: **Proposed; built provisionally, awaiting Johannes's acceptance.** Records F142 and
  F144 ([decisions-frontend.md](../decisions-frontend.md)), passed on on 2 Nov at about 10:45
  Berlin on his word "get it doen".
- His words (2 Nov), on why the "Pin the DMW library" offers wait for him: "OK tht should have
  been done with the redeployment automatically". On the note that this changes D3: "updates
  stay review if the human did them in the app man that should be obvious"
  ([verbatim](../sources/johannes-intent-2026-10-27-frontend.md#review-of-eddfbcf34-the-pin-the-dmw-library-runs-and-their-review-page-f142-f143-2-nov)).
- **D3 narrows: "Updates stay reviewed" holds for what a person changes in the app.** The DMW
  library version a release ships is applied with that release's start. In each project with
  items that pins an older version, the installation proposes the new pin as one change set
  and merges it with its standing (`installation_standing`), as it merges the move to the
  process ontology (V21). Nothing waits in anyone's inbox.
- **D2's first pin follows the same rule.** A project with items that pins no DMW library yet
  has its first pin applied the same way: a release made it, not a person (the orchestrator's
  reading of his line, 2 Nov). This replaces D2's "A project with items is offered the pin as
  a change set from the installation" and the Consequences' "Persons review library updates
  per project, the first pin into a project with items too".
- **A project's rules may keep it for its curators.** Where the project's rule
  `installation_merges_system_changes` is off (MA-C1), the update waits for its curators, as
  the project's one offer.
- **At most one offer waits.** D3's "One offer per version" left one offer per release, and
  nothing withdrew the older ones (F142). Now each offer the installation left for another
  version is scrapped through the review's scrap decision, naming the version that replaced
  it. An offer for this version is merged as it is.
- **A person's decision stands.** A change set for this version that a person sent back,
  scrapped or merged stays as they left it; the next release's version comes as a new one. An
  offer a person added edits to waits for its curators: the installation merges only a change
  set it alone wrote.
  Dependabot does the same: a pull request closed for a version is not opened again for it.
- **The project's own items stay its own.** An item the project made from a library item (a
  derivation, D7, or a starter's copy, D2) keeps its content. The update names each one whose
  source the library holds in another version, so its curators can see that their copy and
  the library differ. This follows established practice: WordPress keeps a child theme's
  template copies, and WooCommerce lists the outdated ones; Debian keeps a configuration file
  its administrator changed and installs the package's new one beside it.
- **The record.** The change set is the update's record, with no new stored format. The
  installation opened and merged it at the time its history gives. Its description and merge
  reason name the version pinned before and after (with its label where it has one), and the
  kept items. A superseded offer's scrap names the version that replaced it.
- **The offers already waiting** on a server clear at the first start of the release that
  carries this, through the same path: older ones scrapped, the newest merged, or kept for
  curators where MA-C1 says so. No data migration.
- **As built (library-updates-f142, 2 Nov; built provisionally, awaiting acceptance).** Module
  B's `LibraryUpdates` (`content/services/process/library_updates.py`) keeps a project's pin,
  under the stored key `dmw-library-update:<commit>`. `SystemChanges`
  (`content/services/reviews/system_changes.py`) holds the installation's merge and
  withdrawal for it and for V21. `keep_every_project_pinning` (`api/dmw_library.py`) hands
  each project to it with module A's admission and standing. The offer that waited
  (`_offer_the_latest`) is gone.

## Amendment 4 (30 Dec): what the library's load checks of the versions it replays

- Status: **built provisionally, awaiting Johannes's acceptance** (PRV-197). The direction and
  the terms are two things.
- **Direction, decided by Johannes on 29 Dec:** the load checks the last version, not each one.
- **Terms, narrower than the direction, which he has not yet seen:**
  - A recorded version before the last gets its data model check and its conflict check, and no
    check of its process graph. That check reads the whole graph, which grows with every
    version, and its failures at replayed versions stopped nothing.
  - The last recorded version, by the order of the history files, always gets the check of its
    process graph, whether or not its change touches it. As at every replayed version, a failing
    check is acknowledged with a note, and one that cannot run stops the load, so nothing is
    published. It shows that the graph was read as it then stands, not that it passed.
  - The core, the library's declaration and `items/` are checked as before.
  - A run that left out a check its change asks for says so: its process report holds one
    result, `process:run` of kind `run`, `not_checked`. In a stored check run, `not_checked`
    named questions only until now. A change that touches nothing in the graph has no process
    report, as before. The merge sends
    no acknowledgement for it, since nothing is open. The review page says it beside the
    status, and the API's review list carries it.
  - Only the installation's own session, in its own project, can ask for this
    (`process_checks` on a proposal). Everyone else is refused before anything is written.
  - The rule for merging does not change: every merged version has a check run, and an
    inconsistent data model blocks it. Q-143 is not changed: it still decides what a replay may
    acknowledge.
- **It holds for a proposal the load makes.** Three cases leave a graph unread until `items/`
  touches it or a later last version is written:
  - The last version is not written, because the project holds it already or is past it, while
    earlier ones were. A new history file must therefore sort after every file the release
    before it had; a gate test holds this.
  - An older release is put back after a newer one loaded some of its versions without that
    check ([deploy.md](../deploy.md), "Roll back").
  - The last version's head comes from a later revision of its change set, or its run was
    stored before this amendment.
- **A last process check that cannot run stops the load:** nothing is published and no project is
  moved. Where all that stops the merge is checks the engine stopped (out of time, a failed
  engine), the load first asks for them once more, and again at each start. It stops only where
  they are stopped again or something else stops the merge. A head checked again is checked no
  less than before, so the last version keeps its process check there. That is module B's rule in
  every project ([content.md](../components/content.md), D-13), the one change to its default.
- **The proof of every version is the gate's:** its one install of the shipped library checks
  each recorded version that a load replays, as its change asks (`check_every_version`, which only
  code can give). It leaves out one of the 96, which holds the library's bindings alone: each load
  declares those first, as they are now, and so is past it.
- **Undo:** `only_last_version_checks_process` goes from `ShippedDmwLibrary.load`, and every
  version is checked as its change asks again. Runs stored without the check stay as they are, and
  so does module B's rule on a head checked again, which stands on its own.

## Migration of an existing installation

The demo's prepared data has the library as a project that a person's account loaded and owns.

1. At the first start with this release, the server looks for the project that holds the DMW
   library seed's bindings artifact, by its fixed item ID. Item IDs are unique on a server, so
   this finds the one project the library seed was loaded into, whatever its name or owner.
2. **The installation adopts it.** Module A records it as the DMW project. It adds the
   installation account as a project administrator and renames the project "DMW". The commits,
   change sets and members stay as they are, so no history is rewritten. Earlier pins keep
   naming its versions. From then on its members may only read it (D5).
3. **The loader then publishes this release's version.** Its first run includes the change set
   that retires the RG items.
4. **Projects are then reconciled (D2, D3).** Projects with items are offered the new version
   for review, whether they pin an older one or none. Projects without items get it.
5. **Retired setting data stays readable.** Stored installation-settings records keep their
   retired `new_project_libraries` fields. They are read and ignored, and the setting's name no
   longer appears in a record's `changed` list.

Only when no such project exists does the installation make a new "DMW" project.

## Consequences

- A fresh installation runs "Edit an item", the memory Workflows and "Ingest text documents"
  on its first project without an admin step.
- The first start of a fresh installation takes longer, by one library load. Later starts read
  and compare only. The installer runs in the background, so the server serves requests from
  the start. A project created before the first load finishes gets the library when the load
  finishes.
- Every project's change sets are checked against the DMW library's process shapes from now on;
  the library's own load is amendment 4's.
- Persons review library updates per project, the first pin into a project with items too.
  Nothing writes into a project with items without its review.
- A project with items that has not merged its first pin runs no shipped Workflow yet; "Edit"
  offers only the agent until then.
- The core's own improvements come from upstream pull requests, not from people's change sets
  in the installation.

## Alternatives considered

- **Write the library in process without the seed loader.** This would rebuild the loader and
  lose the library's history, which seeds and saved runs pin. Rejected (reuse-components).
- **Run the loader as a second process against the server's port.** That needs the port, a
  token handed across processes and a process to supervise. Rejected for the in-process
  transport.
- **Keep the admin list `new_project_libraries` for further libraries.** No requirement asks
  for it. It was built only to carry the DMW library (F16). Removed; a later need can bring it
  back.
- **Pin into projects with items by one unreviewed commit.** Built first, so the pin arrived
  without a merge. Replaced on 27 Oct: Johannes wants a project's namespace changed only
  through its own review.
- **Let people change the core in the installation.** Each installation would drift from the
  release, and the next release could not merge cleanly. Rejected for upstream pull requests
  (D7).
