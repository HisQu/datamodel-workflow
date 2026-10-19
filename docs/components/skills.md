# C-B4a · Skills: scopes, cookbooks, omission, reflection and evaluation

Status: proposed, 2026-10-19; built after MVP 2 · Owners: module B (skill and cookbook
items, resolution, export manifest), module C (turn records, evaluation index), the
connector (delivery), the MCP endpoint (agent access) · Extends
[processes.md P-8 to P-10](processes.md#p-8--skills-are-versioned-items-in-the-agent-skills-format)
and [ADR-0016](../adr/0016-skills-as-versioned-agent-skills.md); changes to them are only
proposed, in [Proposed changes to other specs](#proposed-changes-to-other-specs)

Johannes's direction ([distillation][J-dist], [skills][J-skills], [modularity][J-mod]):
follow what industry leaders do; skills are shareable and personal; the cookbook is a
versioned item; agents handle export; reflection runs only on request and follows an
intent an agent enacts; crafting a skill is easy, and so is switching one off; skills may
be model-specific, because "they can fix model behavior ticks more than anything else and
might be trained out with the next gen anyways"; and the design scales for at least five
years by being modular and replaceable.

Evidence: the checked synthesis [skills-and-process-learning][syn] and its implications
[IMP-173 to IMP-182][imp]. Only claims its audits verified are used. LIT IDs below refer to the
synthesis's sources. Where the synthesis says a question is contested or unknown, this
document says so too.

## Responsibility

Let people keep skills in personal, project, team and public scopes; group them in
versioned cookbooks that Threads and Workflows pin; switch skills off and scope them to
models; improve them on request through an agent and a review; evaluate them at the
effort the claim needs; move them in and out of DMW; and record what each agent was
offered and read.

## Satisfies

FR-WF-1, FR-WF-2, FR-WF-4 (no corset: every skill can be switched off), FR-THREAD-9,
FR-CONN-6, FR-VERSION-1, 3, 4, FR-DATA-3; NFR-4, NFR-7, NFR-13 (nothing about models or
harnesses in code), NFR-16. ADR-0017 (capability facts), ADR-0020 (model calls through
GTA, so evaluation turns are ordinary turns).

## Concepts

| Term | Meaning |
|---|---|
| **Skill** | A `skill` item (`dmw-skill/1`, P-8). Unchanged in kind; gains optional header lines (SK-3, SK-7). |
| **Scope** | Which collection holds a skill: a personal project, a project, a library project, or outside DMW. Derived from the collection, never a field that grants anything (SK-1). |
| **Personal project** | An ordinary project whose only member is its owner. Holds that user's skills and personal cookbook (SK-1). |
| **Library project** | An ordinary project whose content other projects copy from: the team scope (SK-1). |
| **Cookbook** | A `cookbook` item: a versioned list of skill versions with their state and default use (SK-2). |
| **Effective skill set** | The skills one turn may use, after collisions, model fit and switches. One pure function computes it (SK-5). |
| **Omission** | A recorded switch that removes a skill from turns, per user, Thread or step (SK-4). |
| **Reflection** | A requested Workflow in which an agent turns an intent and chosen evidence into a proposed change set (SK-6). |
| **Skill evaluation** | A recorded comparison of a skill version against a baseline on stated cases and models, tier `lightweight` or `research` (SK-7). |

```mermaid
flowchart LR
  subgraph P[Personal project]
    PS[skills] --> PC[personal cookbook<br/>with omissions]
  end
  subgraph J[Project content]
    S[skills] --> C[cookbook]
    C --> WF[Workflow]
    ST[step] -->|pins skills| S
    WF --> ST
  end
  subgraph L[Library project: team]
    LS[skills] --> LC[cookbook]
  end
  EXT[(Public: SKILL.md folders,<br/>plugin repositories)]
  P -- copy via change set --> J
  L -- copy via change set --> J
  J -- copy via change set --> L
  J -- agent-assisted export --> EXT
  EXT -- agent-assisted import, change set --> J
  TH[Thread] -->|pins| C
  TH -->|pins| WF
```

## Decisions

### SK-1 · Four scopes, held by ordinary collections; moving is a copy through a change set

Industry practice shares the scope names but not their semantics. Scope is expressed by
where something is installed or published, not by a portable access list, and moving a
skill between scopes is a new publication (IMP-173; LIT-652, LIT-653, LIT-658, LIT-667).
Cursor's personal sync, for example, does not publish a team skill. DMW maps the four
scopes onto collections it already has:

| Scope | Where the skill item lives | Who changes it | Which turns it reaches |
|---|---|---|---|
| personal | the owner's personal project | the owner; self-merge | turns the owner hosts, when the Thread allows it (SK-4, J-2) |
| project | project content | contributors propose, skill curators merge (R-1, R-2) | Threads of the project |
| team | a library project; its members are the team | the library's curators | none directly; projects copy from it |
| public | outside DMW: exported folders, Git repositories, plugin marketplaces | whoever publishes there | any harness |

- **No new access model.** Who may read or change a skill is module A's project role and
  curation scope, as for every item. The scope label is shown, never checked. A native
  skill folder (`~/.claude/skills`, `.agents/skills`) is not a scope either: the connector
  syncs a session's effective set into the configured folder (P-10) whatever its origin.
- **Promotion and sharing are one operation: copy into the target through a change set.**
  The copy gets a new item ID (the item location index maps each ID to one collection,
  D-3) and the header line `derived_from: <VersionRef>` naming the source version. Its
  bundled tools are copied too and must be reviewed in the target before they run (P-5).
  A cross-collection pin would instead cross a permission boundary and tie one project's
  runs to another's history. Copies keep each project self-contained and its Git clone
  complete (FR-VERSION-2), as plugin installs pin a source ref (LIT-641).
- **Forks across projects are the same copy**, free to diverge. "Update available" is
  computed on view (the source is newer than `derived_from`); taking it is a proposed
  change set, which an agent may prepare. Nothing updates itself.

### SK-2 · The cookbook is a versioned item that pins skill versions

Plugin manifests, package versions and hosted bundle versions all name an exact set of
parts (IMP-174; LIT-665, LIT-648). A repository version is not a session snapshot,
though: what an agent actually had is a separate record (LIT-641, LIT-647, LIT-061), which
SK-8 keeps.

```
cookbooks/<shard>/<item id>.json      dmw-cookbook/1
```

```json
{"format": "dmw-cookbook/1", "item_id": "0192f0f3-…", "name": "Ontology work",
 "description": "Skills for modelling historical texts.", "derived_from": null,
 "includes": ["0192f0f4-…@9c1e…"], "omit": [],
 "entries": [
   {"skill": "0192f0e1-…@3b7a…", "state": "active", "use": "offered", "applies_to": null},
   {"skill": "0192f0e5-…@71d2…", "state": "retired", "reason": "Model fix no longer needed.",
    "evidence": ["<thread id>#88"]}]}
```

- **Pins:** each entry names one skill version. Bundled tools are pinned by the skill
  (P-8), so a cookbook version fixes every definition it reaches. Bundled artifacts stay
  data, resolved against the Thread's bindings and recorded (W-5). The full dependency
  list is derived on view, never stored (R-4).
- **Includes:** a cookbook may include other cookbook versions, flattened like Workflows
  (P-13). Cycles are invalid. The including cookbook's own entry for a skill name
  replaces an included one and is shown as an override; `omit` removes included skills by
  item ID. Two included skills with the same `name` and different versions are invalid
  (`skill_name_collision`), because one agent folder holds one `<name>/` (P-8).
- **Who pins it:** a Workflow version may pin one cookbook (`dmw-workflow/3`). A Thread's
  settings name one cookbook for reply turns; a Thread that runs a Workflow defaults to
  the Workflow's. A change is a `settings_changed` entry, as for every setting (T-3). The
  next turn then starts a fresh session, because a session's skill set is fixed (P-10).
  DMW does not rely on a harness reloading skills mid-session; hosts differ there
  (LIT-061, LIT-063, LIT-647).
- **Steps keep their own pins.** P-9's step `skills` stay explicit. A step adds
  `cookbook: include` (default) or `exclude`. A step skill and a cookbook skill with the
  same name and different versions are invalid at validation (W-12).
- **Comparison:** `cookbook_diff(a, b)` is pure: added, removed and changed skills (with
  the skill diffs), states, uses and `applies_to`. The review and settings views use it.
- **Rollback:** a change set writing an earlier version's content as a new commit; history
  is never rewritten (D-5). A running Thread pins the earlier cookbook version.

### SK-3 · Model-specific skills: `applies_to`, evidence, revalidation, reversible retirement

The Agent Skills format has no target-model or expiry field (LIT-060). Claude Code's
`model` field chooses the turn's model; it does not prove the skill works with it
(LIT-061). The evidence on model change is contested: prompt transfer is model-sensitive
(LIT-680) and some prompting gains shrink on newer models (LIT-702), but other results
port well or even improve (LIT-684, LIT-694). No measured skill half-life exists
(LIT-650). So DMW records fit and evidence, rechecks on change, and never expires a skill
by age or by a newer model alone (IMP-175).

- **`applies_to`** is an optional header line of the skill and an optional field of a
  cookbook entry. It is a list; the skill applies if any element matches:
  - `{route_kind, model_match}`: globs over route kind and model ID, CAP-4's shape. A
    model family is a glob such as `claude-opus-*`. DMW ships no family table.
  - `{capability, equals}` or `{capability, at_least}`: CAP-5's shape over resolved
    capability facts (ADR-0017).
  - The cookbook's list narrows the skill's own (both must match). Absent means all
    models. Unknown counts as no match, as in CAP-3; the host may assert a match for the
    Thread, recorded like `capability_assertions`.
- **Not applicable:** an offered skill that does not apply is omitted with reason
  `not_applicable`. A requested one stops the turn with a `problem`
  (`skill_not_applicable`), and the step stays due, as with `capability_mismatch` (T-4).
- **Last-tested evidence** is not part of the skill's bytes, so testing never creates a
  new skill version. It is the latest `skill_evaluation` (SK-7) for that skill version and
  model, found by query over the logs.
- **Revalidation:** when a turn's model has no evaluation for a skill version in its set,
  the skill shows "not tested with <model>" in the route picker, the Thread and the skill
  page. One click runs the skill's evaluation set on that model. It never runs by itself:
  evaluations cost money, and Johannes asked for on-request processes.
- **Retirement** is reversible, through a cookbook change set:

```mermaid
stateDiagram-v2
  [*] --> active: added to cookbook
  active --> retired: retire (reason, evidence)
  retired --> active: reinstate (reason)
  active --> [*]: removed from cookbook
  retired --> [*]: removed from cookbook
```

  Narrowing `applies_to` in a new skill version is the other route: the skill stays for
  the models it still helps. Neither deletes anything; old Threads keep their versions.

### SK-4 · Switching skills off, and crafting one, take one action each

Hosts offer activation modes that include manual and off (LIT-651, LIT-672), and consent
is a separate control from selection (LIT-667). Johannes asked that omitting a skill be as
easy as crafting one.

| Level | Where the switch lives | Recorded as |
|---|---|---|
| per user | `omit` in the user's personal cookbook (one commit, self-merged) | the personal cookbook `VersionRef` in each turn the user hosts |
| per Thread | Thread settings `skill_omissions.thread` | `settings_changed` entry |
| per step | Thread settings `skill_omissions.steps.<step key>` | `settings_changed` entry |
| in a definition | not listing it, or `cookbook: exclude` on the step | the step version |

- A switch names a skill item ID, so it holds for every version.
- A per-user switch applies to turns that user hosts: the agent is theirs. Another
  participant's switch is shown to them in the Thread, not applied.
- Omitting a `requested` skill is allowed (FR-WF-4) and marked on the step's output as
  `omitted_requested_skills`, so the review sees the run deviated.
- **Strict per step:** native delivery puts the session's union in the folder (P-10). A
  per-step omission removes the skill from that turn's list and refuses it over MCP. If
  the host needs the folder itself without it, the step's session mode is `isolated`, an
  existing setting.

**Crafting a skill in the web app, minimal steps:**

1. In a Thread, select entries and choose "Make a skill", or choose "New skill" on the
   skills page. Write a one-line intent.
2. DMW starts the reflection Workflow (SK-6) with the selection as evidence, or opens the
   skill editor with live `validate_definition`. Name, description and body are the only
   required fields.
3. "Try it": DMW forks the Thread bound to the change-set head with the skill in the
   fork's cookbook (T-10). Unmerged skills may run; unmerged tools may not (P-5).
4. Save. Personal: one click, commit and self-merge. Project: propose; curators review.

Switching off is one toggle on a skill chip (Thread header, step panel, skills page),
writing exactly one record above.

### SK-5 · One pure function decides the effective skill set

`effective_skill_set(step or reply, cookbooks, personal cookbook, settings, resolved
capabilities) → {available, offered, requested, omitted}` in module B, called by T-4's
preparation and by the web app's previews, so they cannot disagree (as CAP-3 does for
capabilities).

1. Take the step's pinned skills and, unless excluded, the Workflow's or Thread's
   cookbook, flattened. For a reply turn, the Thread's cookbook.
2. Add the host's personal cookbook skills if the Thread allows them (J-2).
3. Two skills with one `name` and different versions: no turn; a `problem`
   (`skill_name_collision`) names both. No precedence rule is guessed: hosts differ
   (LIT-651, LIT-061), so the host omits one.
4. Remove skills that do not apply to the model (SK-3).
5. Remove switched-off skills (SK-4), keeping each reason and its source.

`available` is what the session's folder holds (the union for its turns); `offered` is
what this turn lists. The difference is recorded, not hidden (SK-8).

### SK-6 · Reflection is a requested Workflow: intent, authorised evidence, a diff, a review

The vendors start skill authoring by capturing intent, then draft, test and revise
(LIT-642, LIT-063). Copilot Chronicle proposes changes and asks which to apply; Gemini's
experimental memory extractor queues reviewable patches (LIT-662, LIT-670). The pstack
README describes `/reflect`, `/automate-me` and `/correct` as agents enacting a requested
learning intent, with `/correct` preferring enforceable fixes (LIT-675). None of this
shows that reflection improves results. Benchmarks report gains and losses: in SkillsBench
v1, self-generated skills average −1.3 points while curated ones gain 16.2 with 16 of 84
tasks worse; SkillEvolBench often finds raw trajectories beating distilled skills
(LIT-698, LIT-700). So DMW drafts and records, and decides by review and evaluation, never
by the draft (IMP-176).

Seed Workflow "Improve a skill from experience", all ordinary steps (P-12):

```mermaid
sequenceDiagram
  actor U as Requester
  participant H as Human step
  participant A as Agent step
  participant M as MCP
  participant R as Review
  U->>H: intent, target skill or new, scope, evidence picks
  H->>A: frozen intent and evidence list
  A->>M: read evidence (only the listed entries), the skill, process items
  A->>M: validate_definition
  A->>M: propose_change_set (skill diff, or a check or tool for an enforceable rule)
  M-->>U: change set with origin, evidence and rationale
  U->>A: optional: evaluate on the change-set head (SK-7)
  U->>R: curators decide
```

- **Only on request.** No schedule, no background mining, no automatic merge.
- **Intent first.** The human step records what should be learned and for which scope.
  The agent may suggest more evidence; the requester confirms it.
- **Routing lessons:** an enforceable rule becomes a check, shape or tool proposal; a
  procedure becomes a skill diff; a model tic becomes a skill with `applies_to`. This
  follows the pstack pattern; it is practice, not a measured result. pstack's several
  reviewer lenses may be added as steps: perspectives, not independent measurements.
- **Evidence is DMW data only:** Thread entries and items. Agent-local histories on the
  PC are never read (AGENTS.md privacy rules).
- **Reflection permission is not reuse authority (IMP-181).** Proposing needs
  `propose_change` in the target. Reading evidence needs `read_project` in each source,
  and the turn's allowance lists the confirmed entries: other Thread reads are refused
  (`evidence_not_allowed`). A candidate whose target scope is wider than an evidence
  project's (order: personal, project, library, public) needs an approval from a project
  administrator of that evidence project, shown on the review. Read access is not
  permission to distribute. Evaluation fixtures are fictional or sanitised.

**Provenance (IMP-180).** Each link is a recorded fact; module D builds PROV-O from them
(ADR-0013, T-14), never from model text. The change set's origin is the proposing turn
(as R-8); the step output names the evidence refs; an evaluation names the exact head it
ran on, and a later commit outdates it, as with approvals (R-1).

```mermaid
flowchart LR
  E[evidence entries] -->|used| RUN[reflection turn]
  I[intent: human_input] -->|used| RUN
  RUN -->|generated| CS[change set head:<br/>candidate skill version]
  CS -->|evaluated by| EV[skill_evaluation]
  CS -->|decided by| D[review decisions, merge]
  D -->|adopted into| CB[cookbook version]
  CB -->|retired or reinstated| CB
```

### SK-7 · Evaluation has two tiers, recorded apart from the candidate

Trigger evaluation and task evaluation answer different questions. skill-creator uses
positive and near-miss trigger cases and compares with and without the skill, or old and
new; OpenAI's eval guidance separates trigger misses, overtriggering, deterministic checks
and rubric judgments (LIT-642, LIT-649). These are recipes, not proof of benefit.
skill-creator's description optimiser selects on its test split, which makes that split a
validation set ([research note](../research/workflows-skills-mcp.md)). LLM judges agree
with people in studied settings yet show position, verbosity and self-preference biases
(LIT-704, LIT-705, LIT-706). Effort follows the claim (IMP-177, IMP-182).

- **Evaluation sets** are artifacts with `schema: dmw-skill-eval-set/1` (P-7): cases with
  a request, kind (`should_trigger`, `near_miss`, `task`), fictional fixture refs, and
  expectations as assertions or a scorer tool. A skill may name its set in a header line
  `evaluation: artifact <ItemSelector>`.
- **Results** are a value kind `skill_evaluation` in a `step_output`: candidate and
  baseline versions, model and route, set version, tier, per case whether the skill was
  read (from SK-8's records) and the outcome with trace refs, plus usage (T-12). Proposing
  one as an artifact is optional, for sharing.
- **Not a merge gate.** Reviewers see evaluations at the current head and decide. The
  checked vendor recipes are iteration aids, not gates, and no universal sample-size gate
  is established (IMP-177); Johannes found fixed pass criteria "overly specific" ([J-dist]).

| | Lightweight (default) | Research-grade (only for scientific claims) |
|---|---|---|
| Purpose | local iteration: does it trigger, does it help here | a publishable claim about a skill or a reflection method |
| Cases | a few intended and near-miss requests, a few tasks | acquisition, selection and untouched test splits; test cases not readable in reflection turns (enforced by the turn allowance, not by the schema) |
| Comparison | with/without, or old/new | frozen candidate against no-skill, prior or human-authored, and raw-experience baselines |
| Repetition | none required | solver runs repeated; whole reflection runs repeated when learning variance is part of the claim; each uncertainty labelled by its source |
| Scoring | assertions, traces, side-by-side human look | deterministic tool scorers or people first; LLM judges order-randomised, from another model, and not called independent |
| Report | the `skill_evaluation` value | a report artifact: artifact and model versions, splits, budget, effect with uncertainty, per-case losses, failed and negative results (LIT-707) |

Both tiers are Workflows (seed items), so the methods are versioned data and can change
without code. Which reflection representation beats raw experience for DMW's tasks is
unknown; research-grade runs are how DMW would find out.

### SK-8 · Delivery stays P-10's; DMW records available, offered, requested and read

P-10 keeps both routes: the harness's native folder, configured per agent, and DMW's MCP
on every route. Discovery, reading and execution are distinct in the MCP Skills extension
(LIT-645), Codex reads `AGENTS.md` once per run but change-detects skills (LIT-647,
LIT-063), and Claude Code budgets retained skill content after compaction (LIT-061). So
discovery is not use, and an instruction is not a tool grant (IMP-179).

`turn_requested.skills` records, per skill version and rendered digest:

| Field | Meaning | Source |
|---|---|---|
| `available` | in the session's folder or MCP allowance | SK-5 |
| `offered` | listed to this turn, by which route | SK-5, P-10 |
| `requested` | named in the turn note | the step's `use` |
| `omitted` | with reason (`user`, `thread`, `step`, `not_applicable`) and source | SK-3, SK-4 |

`read` is recorded after the fact: `read_skill` and `read_skill_file` calls are
`tool_call` entries; native reads come from the agent's reported tool events in
`turn_finished` where the agent reports them, otherwise `read: unknown`. Whether an agent
reports native reads is a capability fact (`native_skill_reads_reported`, observed).

The MCP Skills extension (static resources bound by URI, size and digest, LIT-645) maps
onto rendered digests. DMW adds it as a third route once a host's conformance is
observed, behind a capability fact; it adds no state.

### SK-9 · Export and import are agent-assisted, reversible and reviewed

Native discovery paths differ and move between versions, plugin transports differ, and a
digest proves content identity, not publisher or safety (LIT-063, LIT-653, LIT-665,
LIT-645). Skill-Inject and SkillJect show that skill text and helper scripts can carry
attacks in tested settings (LIT-677, LIT-787). Johannes: "can't we let the agents handle
this too?" ([J-dist]). DMW therefore produces exact, open packages and leaves placement to
the user's own agent, which reads the current harness documentation (IMP-178).

**Export.** MCP `read_skill_export {cookbook or skills}` returns a manifest
(`dmw-skill-export/1`); the agent fetches each folder with `read_skill` and
`read_skill_file` and writes it where its harness expects.

- Folders are `skill_rendering` output: valid `SKILL.md` folders (P-8).
- The manifest lists, per skill: name, item ID, `VersionRef`, rendered digest,
  `derived_from`, `applies_to`, bundled tool refs, source project and cookbook version,
  and what is lost outside DMW: pinning, per-turn allowance, recording, and bundled tools,
  which need DMW's MCP (`run_tool`).
- **Collision check before writing:** an existing folder of the same name whose
  `SKILL.md` lacks the matching `metadata.dmw-skill` is someone else's. The agent reports
  it and never overwrites it.
- **Reversible:** the agent keeps the manifest beside the folders. Removing an export
  removes exactly the folders the manifest lists and whose digests still match.

**Import.** A `SKILL.md` folder (a repository, a marketplace, a colleague) becomes a
proposed change set, prepared by an agent with `validate_definition`.

- Frontmatter `name` and `description` become header lines; the body is kept byte for
  byte; unknown frontmatter is kept in a `metadata:` header line, so a round trip loses
  nothing. `imported_from` records the source URL and commit or digest.
- Scripts never run as they come. Each becomes a proposed `tool` item with a declared
  interface, reviewed under P-5, or stays an inert reference file.
- Name collisions with the target cookbook are reported before proposing.
- Undo before merge is scrapping the change set; after merge, retiring or removing the
  cookbook entry. The review shows the full text, because instructions are not a security
  boundary (LIT-651).

### SK-10 · Five-year fit: a stable core, replaceable edges

Johannes: modular parts are easier to replace than "hardstuck stuff in the main code
base" ([J-mod]); the architecture must keep up with LLM progress for at least five years
([J-dist]).

| Stays stable | Expected to change | How DMW absorbs the change |
|---|---|---|
| skill and cookbook items, `VersionRef` pins | the Agent Skills format and its fields | `skill_rendering@n` is a versioned pure method; old turns keep their recorded version |
| change sets, reviews, curators | harness folders and reload behaviour | folder per agent is configuration (P-10); new skill sets start new sessions (SK-2) |
| Thread log entries and provenance facts | delivery routes (MCP extensions, plugins) | routes are chosen from capability facts; a new route is one adapter, no new state |
| omission and retirement records | models and their tics | `applies_to` over globs and capability facts; evaluations, not dates |
| the effective-set function's contract | evaluation and reflection methods | they are Workflows, versioned data |
| | export and import targets | agents place packages; DMW only renders and lists them |

**The component boundary.** The decisions above are pure functions in one package,
`dmw.content.process.skills` (formats, `flatten_cookbook`, `cookbook_diff`,
`effective_skill_set`, `export_manifest`). Module C only records, the connector only
delivers rendered folders, the MCP endpoint only exposes reads, and none interprets a
model or harness name. Replacing the component replaces that package and its renderer
version; items, logs and reviews stay.

## Invariants

1. A turn's skill set is a pure function of recorded versions and settings.
2. No skill reaches a turn by a local name; scope never grants access.
3. Every omission, retirement and adoption names its actor, reason and source; nothing
   expires without such a record.
4. Reflection and evaluation run only on request; a reflection turn reads only the
   evidence its requester confirmed.
5. An evaluation names the exact candidate head and baseline; a later commit outdates it.

## Testing

Crucial parts only: `effective_skill_set` (collisions, includes and overrides,
`applies_to` with unknown facts, every omission level, requested-but-omitted);
`flatten_cookbook` cycles; `cookbook_diff`; the import and export round trip byte for
byte against the Agent Skills reference validator; refusal of evidence outside the
allowance; the read record from MCP calls and from reported native reads.

## Proposed changes to other specs

For their owners to accept or reject; this document edits none of them.

- **processes.md P-8:** add the optional header lines `applies_to`, `derived_from`,
  `imported_from`, `evaluation` and `metadata` (SK-1, SK-3, SK-7, SK-9), and render
  `applies_to`, `derived_from` and `imported_from` into `metadata` as
  `skill_rendering@2`. `@1` stays for recorded turns.
- **processes.md P-9:** step field `cookbook: include | exclude`. Replace the Thread
  setting `reply_skills` by the Thread's `cookbook`; a `/<name>` mention may request any
  offered skill. Name collisions between step skills and the cookbook fail validation.
- **processes.md P-10:** the delivered set is SK-5's `available`; record SK-8's fields;
  strict per-step omission uses `isolated` sessions.
- **processes.md, Concepts and item kinds; content.md D-8:** add `cookbook`
  (`cookbooks/<shard>/<id>.json`). Artifacts gain the two evaluation schemas.
- **workflows.md / processes.md:** `dmw-workflow/3` with optional `cookbook: VersionRef`;
  `/2` reads as no cookbook.
- **threads.md T-3, T-4, T-14:** settings `cookbook`, `allow_personal_skills`,
  `skill_omissions`; `turn_requested.skills` as SK-8; value kind `skill_evaluation` and
  the query `skill_evaluations(skill version, model)`; provenance folds in the skill
  records and evaluation links.
- **reviews.md:** show evaluations at the current head and the evidence-scope approvals
  of SK-6 on the review page. Merge rules (R-2, R-3) unchanged.
- **accounts.md:** permissions `create_projects` (members, by default, unlimited; built,
  see J-1) and `use_personal_skills_in_shared_threads` (by default; defined when SK-4 is
  built) (J-1, J-2).
- **capabilities.md CAP-5:** vocabulary keys `native_skill_reads_reported` and
  `mcp_skills_extension`.
- **mcp-endpoint.md:** `read_skill_export`; `list_skills` lists `offered` only;
  `read_skill` refuses omitted skills. New errors: `skill_name_collision`,
  `skill_not_applicable`, `skill_omitted`, `evidence_not_allowed`, `cookbook_cycle`.
- **ADR-0016:** a follow-up ADR for cookbooks and scopes, since pins in Workflows and
  Threads are hard to reverse.

## Decided by Johannes (2026-10-20)

Both DMW-specific choices are decided
([verbatim](../sources/johannes-intent-2026-10-20.md#on-personal-projects-and-personal-skills-same-day-verbatim)).
Both are permissions in the permission system, configurable per installation or
project, not hardcoded rules.

- **J-1 · Members create projects.** A permission `create_projects`, granted to members
  by default, with no limit on the number of projects. A personal project is an ordinary
  project its owner creates; personal skills live there and reuse collections, change
  sets and reviews, so they need no new storage. **Built** (2026-10-20):
  `[accounts.member_permissions] create_projects` and `project_limit`
  ([accounts.md, As built](accounts.md#as-built-members-create-projects-j-1)).
- **J-2 · Personal skills in shared Threads.** A permission
  `use_personal_skills_in_shared_threads`, granted by default. The host also turns on
  `allow_personal_skills` per Thread; the web app then warns that the used skills' text
  becomes readable by the Thread's readers, because provenance must be readable where
  the output is. Not built yet: defined when SK-4 is built.

## Build order (after MVP 2)

1. **S-1 · Cookbook and records:** the `cookbook` kind, `flatten_cookbook`,
   `cookbook_diff`, `effective_skill_set`, Workflow and Thread pins, SK-8's records.
2. **S-2 · Switches:** Thread and step omissions and the web toggles.
3. **S-3 · Model fit:** `applies_to`, `not_applicable`, `skill_evaluation`, the
   lightweight evaluation Workflow, the "not tested with" badge, retirement.
4. **S-4 · Scopes:** personal projects (after J-1), copy-with-`derived_from`, update
   available; per-user omissions in the personal cookbook.
5. **S-5 · Reflection:** the seed Workflow, the evidence allowance, scope approvals.
6. **S-6 · Export and import:** `read_skill_export`, the manifest, collision checks, the
   import path.
7. **S-7 · Research-grade evaluation:** split handling, baselines, the report artifact.
8. **Later:** the MCP Skills extension route, once a host's conformance is observed.

[syn]: ../research/literature/skills-and-process-learning-synthesis.md
[imp]: ../research/implications-for-dmw.md#r1r2-skills-and-process-learning
[J-dist]: ../sources/johannes-intent-2026-10-20.md#on-skill-distillation-questions-same-day-verbatim
[J-skills]: ../sources/johannes-intent-2026-10-20.md#on-search-the-v1-branch-check-and-skills-same-day-verbatim
[J-mod]: ../sources/johannes-intent-2026-10-20.md#on-accepting-adr-0020-and-modularity-same-day-verbatim
