# C-B4c · Core skills: the skills DMW ships in its library

Status: proposed, 2026-10-21; CSK-1 to CSK-5 built provisionally, awaiting acceptance
([As built](#as-built-2026-10-21)) · Owner: the DMW library (module B items; curators of
the library project) · Extends [skills.md](skills.md) and
[processes.md P-8 to P-12](processes.md#p-8--skills-are-versioned-items-in-the-agent-skills-format);
changes to them are only proposed, in [Proposed changes to other specs](#proposed-changes-to-other-specs)

Johannes ([2026-10-21](../sources/johannes-intent-2026-10-21.md#verbatim), "On skills"):
"I would like some core DMW Skills to be shipped with the app that go beyond inspect
model, list skills, read skill or dmw authoring, Anythign thats 100% necessary for the app
to actually work effectively and be scaleable should be included right from the start …
a skill make skill and such and a verification creator skill are probably something
basically anyone would need right? Or something to propose vocabulary changes for the DMW
to build on your own DMW-Project internal vocab for you own workflows etc?"

The same day he named context management "a priority for the DMW; its kidna one of the
main selling points of it", and said "the DMW has its own extendable vocab that can be
extended by projects in their own namespaces for their own workflows"
([On tools and the sandbox; On the RG extension](../sources/johannes-intent-2026-10-21.md#verbatim)).

## Responsibility

Name the skills every DMW installation needs from its first start, so that agents extend
DMW through reviewed change sets the same way in every project: make skills, make checks,
extend the vocabulary, derive Workflows, keep their context small, and review. Say what
each one relies on, and what is still missing for it.

## Satisfies

FR-WF-1, FR-WF-2, FR-WF-4 (every core skill is an item a step offers and a user can switch
off), FR-VERSION-1; NFR-13 (no LLM or harness names in code: the skills are data). It
builds on ADR-0016 (skills as versioned Agent Skills) and ADR-0021 (the governed library).

## Evidence and what is reused

| Source | What it shows | Used in |
|---|---|---|
| Anthropic `skill-creator` (official skill; industry-practice S3) | capture intent, draft, write test prompts, compare with and without the skill (or old and new), iterate; the description decides triggering | CSK-1 steps 1, 4, 6 and "Testing it" |
| OpenAI skill guidance (industry-practice S13, skills.md LIT-649) | separate trigger misses, overtriggering, deterministic checks and rubric judgments; ask "instruction only or script-backed?" | CSK-1 cases; the fix ladder |
| pstack `skills/correct/SKILL.md` | fix a repeated mistake at the highest level that works: structure, then types or lint, then a test, docs last; prove each check fails on a real past mistake | CSK-1 step 2; CSK-2 |
| pstack `skills/create-verification-skill/SKILL.md`, `maintain-verification-skill` | a generated check that never ran is a draft; never weaken the case to make it pass; outcomes clean, changed or blocked | CSK-2 steps 5 to 7 |
| pstack `skills/poteto-mode/playbooks/authoring-a-skill.md` | keep only prose that changes a decision; validate frontmatter and references; test structural skills | CSK-1 step 5 |
| pstack `skills/principle-guard-the-context-window/SKILL.md` | cap scope and turns per phase; keep summaries, not raw payloads | CSK-5 |
| RG campaign, `01a15a54…` ([campaign.md](../demo/rg/campaign.md)) | AL-1 to AL-5 authored test-first: a fixture commit with exactly one finding per rule, a cleanup commit; sent back for minting shapes in DMW's `dmwt:` namespace and for an invented item ID (RGC-34) | CSK-2, CSK-3 |
| SkillsBench, SkillEvolBench (skills.md SK-6, LIT-698, LIT-700) | self-generated skills average a small loss; curated ones gain | review and evaluation decide, never the draft |

pstack is MIT-licensed (Copyright 2026 Lauren Tan), read at commit `e44668c2` under
`.local/h7b/pstack/`. Its ideas are restated in DMW's own words and cited above; no text is
copied. Both vendor and pstack recipes are practice, not measured proof of benefit
(industry-practice §"Evaluation und Retirement").

## The set

```mermaid
flowchart LR
  subgraph shipped[In the library]
    DA[dmw-authoring]
    OL[ontology-lookup]
  end
  subgraph now[CSK-1 to CSK-5: built provisionally]
    SC[skill-creator]
    VC[verification-creator]
    VE[vocabulary-extension]
    WA[workflow-authoring]
    CM[context-management]
  end
  subgraph later[CSK-6 to CSK-9: blocked on tools]
    RV[change-set-review]
    UP[change-set-update]
    EV[skill-evaluation]
    IX[skill-import-export]
  end
  SC -->|an enforceable rule| VC
  VE -->|terms the Workflow uses| WA
  CM -.->|ontology reads| OL
  SC & WA -.->|general mechanics| DA
```

| ID | Skill | Purpose | State |
|---|---|---|---|
| — | `dmw-authoring` | change any process item through one reviewed change set, reuse first | shipped (P-12) |
| — | `ontology-lookup` | find ontology terms step by step | shipped (P-11) |
| CSK-1 | `skill-creator` | author, test and revise a skill item | built provisionally |
| CSK-2 | `verification-creator` | turn an intended behaviour into a shape or question, proven by a failing case | built provisionally |
| CSK-3 | `vocabulary-extension` | propose terms in the project's own namespace, extending `dmwp:` and `dmwt:` | built provisionally, with named limits |
| CSK-4 | `workflow-authoring` | create or derive a Workflow, sharing parts through sub-Workflows | built provisionally, with named limits |
| CSK-5 | `context-management` | search and read small parts of Threads, sources and items within a budget | built provisionally |
| CSK-6 | `change-set-review` | review a change set: diff, checks, usages, duplicates | blocked: `read_change_set` |
| CSK-7 | `change-set-update` | bring a change set up to date with `main` (D-4) | blocked: `read_change_set`, resubmit |
| CSK-8 | `skill-evaluation` | run a skill's cases with and without it on an LLM (SK-7) | blocked: SK-7 |
| CSK-9 | `skill-import-export` | move skills in and out of DMW (SK-9) | blocked: SK-9 |

## Decisions

### CSK-0 · What makes a skill core

A skill is core when every project needs it to extend DMW itself, it works with any
project's bindings, and without it agents repeat a mistake DMW has already seen. Each core
skill:

- is a generic library item (`dmw-skill/1`), with no project, corpus or data model words;
- names only MCP tools that exist, by their exact names;
- specialises one kind of change. The general mechanics (reuse first, `item_usages`, one
  change set, validation) stay in `dmw-authoring`; a core skill restates only the step it
  needs when it may be offered without `dmw-authoring`;
- bundles the library's existing references by pinned version (the formats and the
  conventions artifacts) or by role (`ontology_conventions`), so nothing is copied; in a
  project that binds nothing to that role, an offered skill renders with a one-line note in
  that file's place, and a requested one is refused as `role_unbound` before any turn;
- prefers an enforceable fix to an instruction (pstack `correct`): a check before a skill,
  a skill before a longer prompt;
- puts its rationale (intent, cases, step map, check runs) in the agent's answer, which is
  the change set's origin turn. `propose_change_set` takes a `description` but does not
  store it yet (RGC-18); once it does, the skills get new versions that use it.

### CSK-1 · `skill-creator`: author, test and revise a skill

- **Purpose:** make or change a skill item, or decide that a skill is the wrong fix.
- **When an agent uses it:** "make this a skill", "the agent keeps doing X", "change the
  lookup skill"; and in SK-6's "Improve a skill from experience" once that Workflow exists.
- **MCP tools:** `list_skills`, `read_skill`, `find_process_items`, `read_process_item`,
  `item_usages`, `search_threads`, `read_thread_entries`, `validate_definition`,
  `propose_change_set` (and its follow-up commits to the same change set).
- **Why core:** skills are how DMW's processes change without code (SK-10), and the
  benchmarks say unreviewed self-written skills tend to hurt. A shared procedure makes each
  draft name its intent, its fix level, its cases and what was not tested, so review can
  decide.
- **Procedure:** intent in three parts (what, which tasks, which scope); the fix ladder
  (check, tool, step or binding, skill, prompt); search; cases before writing (should use,
  near miss, task); write; walk the cases through the draft; validate; propose with the
  pins of the steps that should offer it; revise as commits to the same change set.
- **Missing:** SK-7's evaluation sets and Workflow (real with/without runs); SK-4's "Try
  it" fork bound to the change-set head; `read_change_set` to read review comments
  (RGC-5); `applies_to` for LLM-specific skills (SK-3). Until then the skill records its
  cases in the change-set description and says "untested".

### CSK-2 · `verification-creator`: a check, proven by a failing case

- **Purpose:** turn a rule someone states into a check that runs on every change set: a
  SHACL shape (data model or process graph) or a competency question with an expected result.
- **When an agent uses it:** "every X must have Y", "warn when a step does Z", "can the
  model answer …?"; in "Draft shapes" and "Draft competency questions"; when CSK-1's fix
  ladder picks a check.
- **MCP tools:** `find_process_items`, `read_competency_questions`,
  `search_ontology_terms`, `read_term_cards`, `find_term_usage`, `read_process_graph`,
  `propose_change_set`, `run_checks`.
- **Why core:** checks are DMW's semantic gate (SHACL, questions, process shapes), and a
  check that never failed proves nothing. The campaign's test-first procedure (fixture
  commit, exactly one finding per rule, cleanup commit) worked; this skill makes it the
  default, and puts shapes in the project's namespace, not DMW's.
- **Missing:** a fixture that stays as a regression case (today the failing case is
  removed and only the check run record remains); checks over run outputs rather than
  items. The step must allow the kinds of check and fixture (`shapes`,
  `competency_question`, `few_shot_example` or `ontology_module`); the skill stops and
  says so otherwise.

### CSK-3 · `vocabulary-extension`: terms in the project's own namespace

- **Purpose:** add the terms a project needs for its own Workflows and data, in its own
  namespace, as subclasses or subproperties of DMW's `dmwp:` and `dmwt:` terms or of its
  ontology; and write a proposal, not a term, when DMW's own vocabulary should change.
- **When an agent uses it:** "we need a kind of Workflow for …", "add a review property",
  a gap in DMW's vocabulary found while modelling a process; in steps that may propose
  `ontology_module`.
- **MCP tools:** `read_process_graph`, `search_ontology_terms`, `read_term_cards`,
  `read_ontology_slice`, `find_term_usage`, `propose_change_set`, `run_checks`,
  `propose_term_candidates`.
- **Why core:** only DMW's repository mints under `https://w3id.org/hisqu/dmw/`
  ([identifiers.md ID-1](identifiers.md#id-1--one-root-sub-namespaces-with-one-owner-each)),
  and the campaign already had shapes sent back for minting in `dmwt:`. Projects extend in
  their own namespace, search first, give every term a parent and pass the alignment rules
  (AL-1 to AL-5) like any other term. Changes to DMW's own vocabulary go to its owners
  (Q-111).
- **Missing:** (1) DMW's vocabularies are not searchable over MCP: `dmw-process.ttl` and
  `dmw-terms.ttl` are code files, so an agent sees only the `dmwp:` terms the process graph
  uses (Q-111 (a) would make them a project; a read tool would do meanwhile). (2) A process
  item cannot name a type in the project's vocabulary, and the process graph does not read
  the project's ontology modules, so a project's process terms do not reach process checks
  yet. (3) A reference-vocabulary search tool (CSK-5). Shipped now because the namespace
  and search-first rules prevent a mistake already made; the skill states (1) and (2).

### CSK-4 · `workflow-authoring`: create or derive a Workflow

- **Purpose:** a new Workflow, or a variant that shares what is the same with the Workflow
  it varies (Johannes's modelling and strict extraction Workflows, "partly the same").
- **When an agent uses it:** "make a Workflow that …", "the same as X but without new
  terms", "split this into reusable parts".
- **MCP tools:** `find_process_items`, `read_process_item`, `read_process_graph`,
  `item_usages`, `validate_definition`, `propose_change_set`.
- **Why core:** derived Workflows multiply. Without one way to derive them, each variant
  copies steps and drifts. The skill picks the cheapest variation (binding, parameter, one
  step, a shared sub-Workflow), keeps shared pins exact, and writes a step map (same,
  changed, dropped, added) into the change set, so the link and the difference are
  reviewable.
- **Missing:** a Workflow's `derived_from` holds only a Thread entry (R-8), so the link to
  the Workflow it varies is the step map and the description; a Workflow cannot be typed
  with a project term (CSK-3 (2)), so Johannes's "find them linked with the internal
  vocabulary" waits for that field. Non-sequence structures are out of scope (W-7).

### CSK-5 · `context-management`: search, read small, stop

- **Purpose:** gather what a task needs from Threads, sources, process items and questions
  by searching and reading small parts within a budget.
- **When an agent uses it:** at the start of any task that needs more than the request:
  earlier decisions, a source passage, a process item.
- **MCP tools:** `search_threads`, `read_thread_entries`, `search_corpus`,
  `read_source_text`, `find_process_items`, `read_process_item`, `read_process_graph`,
  `read_competency_questions`. Ontology reads follow `ontology-lookup`.
- **Why core:** Johannes calls context management a main selling point. Every read is a
  recorded tool call, so small reads are also small provenance. Reading "to be safe" costs
  tokens and dilutes the answer (pstack `guard-the-context-window`).
- **Missing:** a reference-vocabulary search tool (`reference_vocabularies` are bound
  artifacts read only by the "Find term candidates" tool step today); the memory
  catalogue Johannes asked for (Q-20 revision, 2026-10-21). When either exists, the skill
  gets a new version naming it.

### CSK-6 to CSK-9 · Designed, blocked on tools

| ID | Skill | What it would do | Needs |
|---|---|---|---|
| CSK-6 | `change-set-review` | read the head's items, decisions and comments; compare each changed item with its base; run checks; follow `item_usages`; answer "possible duplicate" findings; report findings per item for the curator | MCP `read_change_set` (RGC-5) with the diff; recording review comments from an agent turn is a separate decision (reviews.md R-7) |
| CSK-7 | `change-set-update` | rebase a stale change set onto `main`, re-run checks, resubmit (D-4, RGC-19) | `read_change_set`, a resubmit tool, the "Update change set" Workflow |
| CSK-8 | `skill-evaluation` | run a skill's evaluation set with and without the skill, or old against new, on one LLM; record a `skill_evaluation` | SK-7 (`dmw-skill-eval-set/1`, value kind, Workflow) |
| CSK-9 | `skill-import-export` | place a cookbook's skills in a harness folder, and import a `SKILL.md` folder as a change set | SK-9 (`read_skill_export`, manifest, collision check) |

### CSK-10 · How a core skill reaches a turn

A skill reaches an agent only when a step pins it (P-9); cookbooks come later (SK-2). The
library's steps pin only `dmw-authoring` and `ontology-lookup` today. Proposed pins, one
library change set by the steps' curators, all `offered`:

| Step | Add skills | Add tools |
|---|---|---|
| Talk to the process assistant | `skill-creator`, `workflow-authoring`, `context-management` | `read_process_graph`, `run_checks` |
| Draft shapes; Draft competency questions | `verification-creator` | `find_process_items`, `read_process_graph` |
| Propose the model change | `vocabulary-extension` | `read_process_graph` |

`verification-creator` and `vocabulary-extension` are not offered on the process
assistant, because its output allows no `shapes`, `competency_question` or
`ontology_module` (widening it is a separate decision).

The process checks show the gap: the merge of the five skills reported PS-6 ("no active
Workflow, step, skill or binding reaches this item") on each of them, as a warning.

### CSK-11 · Not core

Considered and left out, so the set stays small: impact analysis (`item_usages` in
`dmw-authoring` covers it); pstack's principle skills (`principle-*`: engineering
judgement for code, not DMW items); multi-model arenas and swarms (no evidence they help
DMW's tasks); a separate reflection skill (SK-6 is a Workflow; CSK-1 is its authoring
step).

## Invariants

1. A core skill names only tools that exist and a step can grant.
2. A core skill never mints IRIs under DMW's namespace and never tells an agent to.
3. Core skills reach turns only through step pins (later cookbooks), never by name.
4. Each core skill is changed only through a library change set; projects copy (SK-1).

## Testing

The library seed tests (`tests/seed`) read the skill files, check they are canonical and
that their pins resolve, and run the process shapes on the library's process graph.
`just seed-repin library --check` confirms every pin. Loading the seed on an empty database rebuilds
every item, the core skills included, from `history/` (done for this build). The
behaviour of a skill is not unit-tested: that is CSK-8's job once SK-7 exists.

## Proposed changes to other specs

For their owners to accept or reject; this document edits none of them.

- **Library steps:** the pins of CSK-10.
- **workflows.md W-12 / processes.md:** a Workflow's derivation link to another Workflow
  version (`derived_from` naming a `VersionRef`, as SK-1 does for skills; today it names
  a Thread entry, R-8), and an optional `types` list of IRIs on process items, rendered as
  `rdf:type` in the process graph, with the project's vocabulary modules read into that
  graph (CSK-3, CSK-4).
- **mcp-endpoint.md:** `read_change_set` (RGC-5), a reference-vocabulary search, a read of
  DMW's own vocabularies until Q-111 is decided, and storing the `description`
  `propose_change_set` already takes (RGC-18).

## Open points

- Whether to pin CSK-1 to CSK-5 on the library steps as CSK-10 proposes.
- Whether the process assistant may propose shapes, questions and ontology modules.
- Q-111: where DMW's own vocabulary is changed, and so where CSK-3 sends its proposals.

## As built (2026-10-21)

Built provisionally, awaiting acceptance. The five skills of CSK-1 to CSK-5 ran through
the library's own process on a disposable stack (MongoDB `dmw-h7b-mongo`, the server from
a snapshot of `HEAD` `924318b3`, the fictional curator `curator@example.org`). The library
was loaded with `dmw-seed-processes`. The skills were proposed as one change set, "Core
skills: skill, verification, vocabulary, Workflow and context (CSK-1 to CSK-5)"
(`01a15d32-8dca…`), all checks passing, with six warnings: PS-6 on each new skill (CSK-10)
and the earlier PS-13 on the import Workflow. The curator merged it, and
`dmw-seed-export --with-history` wrote it to `server/seed/library`: the five files in
`items/skills/`, the history file `history/b53bdf32b4f5.json` (this change set only), and
five new entries in `provenance.json`. The export also rewrote
`items/shapes/dmw-process-shapes.ttl` in canonical form, isomorphic to the seed file; the
seed keeps its own bytes, as in the v1-parity lane. No step pins the skills yet (CSK-10).

| Skill | Version |
|---|---|
| `skill-creator` | `01a15d32-8da8-7573-9e37-cc19761f4d74@2a722e20…` |
| `verification-creator` | `01a15d32-8da9-7427-9015-c3e6025a6631@23cea23b…` |
| `vocabulary-extension` | `01a15d32-8da9-7427-9015-c3e747819458@98243535…` |
| `workflow-authoring` | `01a15d32-8daa-72ad-b0a3-c7717ff9573a@1a040f70…` |
| `context-management` | `01a15d32-8dab-76e8-9d7e-a89f2acbb14e@1928572a…` |
