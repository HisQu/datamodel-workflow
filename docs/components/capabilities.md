# C-C2 · LLM capabilities, discovered

Status: proposed, 2026-10-20; built, see [As built](#as-built) · Owners: the connector (discovery), module C (resolution and
matching), module B (overrides as items) · Replaces the static manifest of
[connector.md CN-4](connector.md#cn-4--capability-discovery-and-reporting) and the
`model-capabilities.toml` of [threads.md](threads.md#as-built-in-m3-server)

Johannes (Q-45 superseded, [2026-10-20](../sources/johannes-intent-2026-10-20.md#verbatim)):
"Hardcoding anything on such an app is rediculously stupid when we have such a fast pace of
things at the frontier changing. Our app needs to scale with the providers for the next 5
years". Build on GTA's ideas.

## Responsibility

Know what each route and LLM can do from what providers and agents report, what DMW
observes, and what people assert, with the source of every fact, and match steps against
it in one place.

## Satisfies

FR-CONN-6 (only LLMs with the capabilities a step needs), FR-CONN-1, 2, NFR-13 (no
hardcoded defaults), NFR-14 (one place for provider facts), NFR-12; Q-25, Q-45.

## Evidence

- **GTA** (`legacy/deps/GTA/src/gta/capabilities.py`): every capability record has a
  `source` of `live`, `static` or `unknown`; live availability from `/models`; live limits
  where a provider exposes them (Gemini `models.get`: input and output token limits,
  supported methods); a static table fills gaps; unknown stays `None`, never a guess.
  `legacy/deps/GTA-refactor/src/gta/completion/capabilities.py` separates connection facts
  from LLM facts and says "None means this contract has no evidence".
- **T3 Code** (`pingdotgg/t3code`, `docs/internals/model-manifest.md`, `providers.md`):
  providers that report their LLMs are the source (Codex's `model/list`); a manifest
  only classifies on top; "capabilities must describe what the provider can actually do";
  "cached model lists do not establish current access, and an authoritative empty catalog
  must clear the old list"; health checks never open sessions; behaviour is
  "capability-driven, not provider-name-driven".
- **v1 NER** (`legacy/pipelines/NER/src/ner/scripts/model_capabilities.py`) fell back to
  hardcoded LLM names: the thing to avoid.

## Concepts

| Term | Meaning |
|---|---|
| **Subject** | what a fact is about: a route (`agent` with its name, or `api_key` with its route name and base URL host) and optionally an LLM ID; "the agent's default LLM" is a subject too |
| **Capability key** | an open, namespaced name such as `tools`, `reasoning`, `image_input`, `context_tokens`, `embedding`; the vocabulary is configuration (CAP-5) |
| **Fact** | `{subject, key, value, source, observed_at, evidence}`; `value` is a boolean, an integer or a string |
| **Source** | `override_project`, `override_host`, `reported`, `probed`, `observed`, or nothing (then the capability is `unknown`) |

## Decisions

### CAP-1 · Facts come from five places, each named

| Source | Where it comes from | Examples |
|---|---|---|
| `reported` | ACP `initialize` (agent level); ACP session config options (LLMs; whether a reasoning-effort option exists); the provider's LLM listing; a provider's LLM detail endpoint where it has one | `image_input` from `promptCapabilities.image`; `mcp_http`; `session_load` from `loadSession`; the LLM list; `context_tokens` and `output_tokens` from a detail endpoint; `tools`, `image_input`, `embedding`, `reasoning` where a listing names them |
| `probed` | an explicit test the user starts: one tiny tool-call request, one embedding request | `tools = true`, `embedding = true`, `embedding_dimensions = 768` |
| `observed` | finished turns and runs | a turn with tool calls (`tools = true`); a provider error that rejects tools or images (`false`); usage reported (`usage_reported = true`) |
| `override_host` | `connector.toml`, by the PC owner, for their routes | "my local LLM handles tools" |
| `override_project` | a versioned `capability_overrides` item, reviewed (CAP-4) | "this LLM is not good enough for reasoning steps here" |

Nothing comes from DMW code or a shipped LLM table. The shipped
`model-capabilities.toml` is removed; an installation may still name an operator file of
the same override shape (`[threads] capability_overrides_file`, empty by default).

### CAP-2 · Discovery lives in the connector, by API shape, never by provider name

- **Agents:** at start, `initialize` only (CN-4, unchanged). LLMs from the latest
  session's config options, with `observed_at`. Nothing opens a session for discovery;
  a refresh probe is an explicit user action (T3: health checks never open sessions).
- **API routes:** `GET {base_url}/models` always. Then **discovery adapters**, small
  connector modules each for one response shape: an OpenAI-style listing (IDs only), a
  listing with `context_length` and `supported_parameters` (OpenRouter style), an
  Ollama-style `/api/show` (`capabilities`, context length), a Gemini-style LLM resource
  (`inputTokenLimit`, `outputTokenLimit`, supported actions), an Anthropic-style
  `/v1/models`. A route's `discovery` setting is `auto` (try the shapes whose endpoints
  answer, keep what parses) or an explicit list. Each adapter reads fields that exist and
  leaves the rest unknown. A new provider with a known shape needs only configuration; a
  new shape is one adapter.
- **Freshness:** facts carry `observed_at`; a listing that comes back empty and
  authoritative removes the old LLM list (T3); an LLM missing from a fresh listing is
  `available = false`, its other facts kept for history.
- **Report:** capability report v2 (feature `capability_facts/1`) carries the facts. Keys
  and values only, never keys to providers, never local paths.

### CAP-3 · Resolution and matching happen in one place, on the server

Module C resolves each key for a subject in this order and keeps the source:

1. `override_project`, 2. `override_host`, 3. `reported`, 4. `probed`, 5. `observed`,
6. otherwise `unknown`.

- Overrides come first because they are deliberate, named and recorded; evidence that
  disagrees with an override is shown next to it in the route picker.
- Facts for an LLM ID apply to every route that serves the same LLM ID only if the
  route kind and base URL host match; DMW never assumes two providers serve the same
  LLM the same way.
- An `unknown` capability warns and the turn runs; only a known value that falls short
  blocks ([FR-CONN-6](../requirements.md#66-model-access-and-connector-conn) as amended 29 Oct;
  D17). This is the one statement of the matching rule; the connector and Threads specs link
  here. As built: [context windows and unknown facts](#context-windows-and-unknown-facts-d17-2026-10-26).
  The host can still make a fact known with a host override, recorded in the turn as
  `capability_assertions` (Q-45's option (b), as data rather than a click).
- One function, `route_capabilities(facts, overrides) → resolved`, used by T-4's check and
  the route options of Q-63, so the picker and the runner can never disagree.

### CAP-4 · Overrides are data

`capability_overrides` items (`dmw-capability-overrides/1`, canonical JSON, under
`capability-overrides/<shard>/<item id>.json`) hold entries
`{route_kind, route_match, model_match, key, value, note}` with glob matches. They are
reviewed like any item, so a team's judgement about LLMs is versioned and visible
(FR-VERSION-1), and a Thread records the override version it used. Several items may
exist; a conflict between them is a validation error.

### CAP-5 · What a step requires

- `dmw-step/2` replaces the fixed `required_capabilities` object with `requirements`: a list
  of `{capability, equals}` or `{capability, at_least}`. A `dmw-step/1` object maps to it
  one to one (`text`, `reasoning`, `tools`, `skills`, `image_input` as `equals: true`;
  `minimum_context_tokens` as `context_tokens at_least`).
- **Vocabulary** is configuration: `[capabilities.vocabulary.<key>]` with `type`
  (`boolean`, `integer`, `string`) and a description. The shipped vocabulary has the keys
  above plus `embedding`, `embedding_dimensions`, `output_tokens`, `native_skills`,
  `mcp_http`, `session_load`, `usage_reported`, `available`. A requirement on an unknown
  key fails validation (W-12); a discovered key outside the vocabulary is kept and shown,
  and becomes usable by adding it to the vocabulary, with no code change.
- W-10's consistency rules stay: DMW tools or a structured output need `tools`; skills
  need either `native_skills` or `tools` (MCP delivery, [processes.md P-10](processes.md#p-10--how-skills-reach-the-agent-a-synced-folder-and-dmws-mcp));
  an embedding tool step needs `embedding`.

## Provided interface

- Connector: discovery adapters behind one port (`CapabilityDiscovery`); the explicit
  `capabilities probe <route> [model]` command and the matching web action; facts in the
  report.
- Module C: `threads_capability_facts` (latest facts per connector and subject, and
  observed facts appended by the hub from turn results); `route_capabilities`; the route
  options endpoint (Q-63) returns each capability with its source.
- Module B: the `capability_overrides` kind and its validation.

## Configuration

`[capabilities.vocabulary.*]` (shipped keys above), `[threads] capability_overrides_file`
(none). Connector: `[api_routes.<name>] discovery` (`auto`), `[api_routes.<name>]
capability_overrides`, `[agents.<name>] capability_overrides`.

## Testing

Each discovery adapter against recorded fixture responses (no network); resolution order
and source reporting; an empty authoritative listing clears LLMs; `dmw-step/1`
requirements mapping; an unknown requirement warns and runs, a known shortfall blocks; picker and runner
agree on every fixture.

## Open points

None new. Scores from reviewed outputs (Q-25 option (b)) come after the MVP as facts with a
further source, `measured`.

## Carry-over

None. GTA and T3 Code are evidence for the source ladder and the discovery rules.

## Reuse from GTA (checked 2026-10-20)

> **Superseded by ADR-0020 (2026-10-20):** GTA itself becomes DMW's single LLM-API
> component, pinned and run by the connector as a local sidecar for API-key routes, so its
> capability code is used rather than ported. The TypeScript API clients and the ported
> API discovery were removed; [carry-over CO-2](../carry-over/carry-over-matrix.md) records
> the replacement. The section stays as the record.

Johannes pointed to existing work in GTA
([statement](../sources/johannes-intent-2026-10-20.md#on-gtas-capability-work-same-day-verbatim)).
The branch `refactor/completion-contract` of GTA (commit `c7667e1`, 2026-10-02; the same
code is on `claude/provider-policy` and `claude/shared-limiter`) already has most of the
ideas this spec needs. Evidence, all read-only in `legacy/deps/GTA-refactor`:

| GTA file (on that branch) | What it does | Use in DMW |
|---|---|---|
| `src/gta/capabilities.py` | `ModelCapabilities` with context window, maximum output, tool support and a `source` of `live`, `static` or `unknown`. Live discovery for Gemini (limits from the models API) and KISSKI (LLM IDs from `/models`); OpenAI and KISSKI limits filled from a static table because those APIs don't report them. | Port the shape and the source labels. Keep live-first. Turn the static table into reviewed `capability_overrides` data instead of code. |
| `src/gta/completion/capabilities.py` | `ConnectionCapabilities` per provider and connection mode (API or local CLI): temperature, output cap, retained sessions; `None` means no evidence. | Port as connection facts on the route, with the same "no evidence is unknown" rule. |
| `src/gta/completion/local/probe.py`, `local/codex/probe.py`, `local/gemini/probe.py`, `local/claude.py` | Bounded probes of the Codex, Gemini and Claude Code CLIs: installed, version, signed in or not, subscription or API key, LLM catalogue; no sign-in, no LLM request, output and time limits. | The connector's capability report follows the same rules; Claude Code's probe reports exact LLM IDs and labels without a prompt. |
| `docs/completion.md`; tests `test_capabilities_light.py`, `test_connection_capabilities.py`, `test_dynamic_models.py`, `test_explicit_catalog.py`, `test_text_generation_filter.py`, `test_completion_local_probe.py` | Usage and the rules as tests (a listed LLM doesn't prove tool support; unknown stays `None`; text-generation filtering of LLM lists). | Carry the rules as test cases. |

The code is Python, while discovery in DMW runs in the TypeScript connector (C-3), so it
is ported, not imported. It enters v2 through a carry-over row when the capability work
package is built.

## As built

Built for MVP 2 ("no KISSKI or OpenAI stuff commented out for connection",
[Johannes](../sources/johannes-intent-2026-10-20.md)) with the providers of
[ADR-0019's scope](../adr/0019-agent-runtime-port.md#acceptance-and-provider-scope-2026-10-20).
ADR-0017 is still proposed; this is what the build does, and where it settles or differs
from the decisions above.

**Connector** (`connector/src/capabilities/`):

- **API-key routes: GTA** ([ADR-0020](../adr/0020-llm-api-access-through-gta.md)). The
  connector asks the GTA sidecar's `capabilities.discover` per route and maps GTA's facts
  with GTA's own source (`reported`, `probed`, `observed`; `unknown` is left out):
  `context_window_tokens` → `context_tokens`, `max_output_tokens` → `output_tokens`,
  `native_tool_calls` → `native_tool_calls`, `thinking` → `reasoning`. GTA's listings: OpenAI
  and KISSKI report IDs only, Anthropic and Gemini limits and thinking. Every LLM of an
  API route also gets `tools = true` (`reported`, evidence "gta: tool calls run natively
  where probed, otherwise emulated"), as every ACP agent does: DMW's tools reach the LLM
  natively or through GTA's emulation (Q-96). An empty listing clears the LLMs; a route
  with configured `models` and no readable listing still offers them. GTA keeps its facts
  in its own cache, so a report reads them again without provider requests.
- **Route status** (Q-93): GTA's `routes.status` per route (`ok`, `invalid_key`,
  `insufficient_credits`, `rate_limited`, `unavailable`) is reported as
  `ApiRouteReport.provider_status`; the report is sent again after every API turn that
  changed it.
- **ACP agents**: their own LLM catalogue and finished turns give `context_tokens`
  ([below](#context-windows-and-unknown-facts-d17-2026-10-26)). `initialize` gives `text` and `tools` (every ACP agent takes text prompts
  and stdio MCP servers, which is how DMW's tools reach it), `image_input`, `audio_input`,
  `embedded_context`, `mcp_http` and `session_load`. ACP defines an omitted capability as
  unsupported, so an omitted flag is a reported `false` (LIT-109). A session's
  `thought_level` option gives `reasoning` for the LLM selected then. Facts about the
  whole route have `model_id` `null`.
- **Probed, automatically** (Q-93): before an LLM's first turn with tools the connector
  calls GTA's `capabilities.probe`. GTA sends one request with a dummy tool and caches the
  answer per route, LLM and adapter version; a later turn reads the cache. A native call
  gives `native_tool_calls = true`; the turn then sends tools natively, otherwise emulated.
  `just connector-probe <route> [model]` is the manual refresh (the listing, or a forced
  probe); `probe <agent>` opens one session without a prompt. There is no probe button.
- An agent's probed facts persist in `capability-facts.json` in the connector's data
  folder; the running connector notices another process's probe within two seconds and
  sends `capabilities.changed`. Host overrides are `capability_overrides` lists under
  `[agents.*]` and `[api_routes.*]` in `connector.toml` (source `override_host`).
- **Report**: `CapabilityReport.facts` (`{subject {route_kind, route_id, model_id}, key,
  value, source, observed_at, evidence}`), `CapabilityReport.gta` (version, commit,
  contract, environment digest), `AgentReport.runtime` (`acp`), `ApiRouteReport.api` (the
  API kind) and `ApiRouteReport.provider_status`. They are optional fields, as ADR-0011
  adds fields, so no feature is negotiated.

**Server** (`server/src/dmw/threads/capabilities/`, module B for the vocabulary and items):

- **Vocabulary** in `[content.capability_vocabulary.<key>]` (`type`, `description`,
  `met_by_any`), not `[capabilities.vocabulary.*]`: module B checks step requirements and
  override items against it and module C resolves with it, so it is content configuration
  read by both. `skills` has `met_by_any = ["native_skills", "tools"]` (W-10). A
  requirement or override on a key outside it, or with a value of another type, is a
  definition problem (W-12); a reported key outside it is shown and cannot be required.
  `available` is not a key: an LLM's presence in the report's LLM list says it.
- **Scope** (research IMP-002): a fact applies only to the route of the connector that
  reported it, never to another route serving the same LLM ID, even on the same host.
  This is narrower than CAP-3's "same route kind and host".
- **Resolution order**: `override_project`, `override_installation` (the operator's
  `[threads] capability_overrides_file`, `[[overrides]]` in the items' entry shape),
  `override_host`, `reported`, `probed`, `observed`; within one source an LLM's fact comes
  before the route's. The most specific matching override decides (literal characters in
  `route_match` and `model_match`); overrides that are equally specific and disagree leave
  the key unknown, shown as a conflict. Within one item a second value for the same claim
  is a validation error; across items it is caught here, not at review.
- **Overrides** match agents by their own name from `initialize` and APIs by their base URL
  host, so a project's assertion holds on every host's PC; `model_match = "*"` also
  matches an agent's default LLM.
- `route_capabilities` and `evaluate_requirements`, through one `CapabilityChecker`, serve
  the runner (T-4) and the route options (Q-63). Only a requirement known to fall short
  blocks; an unknown one warns (D17, below).
- **Per turn**: `turn_requested.capabilities` (`TurnCapabilityBasis`) records the report's
  time, the override item versions of the bound content, whether the installation file was
  consulted, and per requirement the value, source, evidence, override and outcome
  (IMP-008). There is no `threads_capability_facts` collection: the connector keeps its
  probed and observed facts and reports them, the server stores the latest report, and each
  turn keeps what it used.
- Removed: `kernel/model-capabilities.toml` and `threads.model_capability_manifest_file`.

**API and web app**: `GET /threads/{t}/route-options` returns `{report_received_at,
overrides_used, options}`; each option lists every resolved capability with its deciding
claim and the claims that disagree, and per turn every requirement with its outcome.
`GET /projects/{p}/content/capability-vocabulary` lists the vocabulary. **Go live…** shows
the chosen LLM's facts with their sources ("What DMW knows about this LLM") and, for
each unknown requirement, a warning, a link to the capability overrides form with that
entry filled in, and the probe command for API routes. **Put live** stays enabled for
unknown requirements. The form saves a `capability_overrides` item into a change set; the library has a
**Capabilities** tab for them.

**Route status and fallback** (Q-93): a Thread's settings have `fallback_routes`, in
order, after its own route (empty by default). Turn preparation takes the first of them
whose `provider_status` is not `invalid_key` or `insufficient_credits`
(`threads/capabilities/route_status.py`), and records the one after it as the turn's
`next_route`. A turn that fails with `provider_insufficient_credits` names that route in
its problem. When every allowed route is blocked, the turn is not prepared
(`capability_mismatch`, `blocked` lists them). **Profile → Connectors** shows each agent
and API route with its status, provider status, LLMs and how many facts came from each
source, and the GTA version, as T3 Code lists its providers. Choosing fallback routes in
**Go live…** is not built yet (Q-96).

**Turns on API routes** go through GTA ([connector.md, As built](connector.md#as-built-providers-and-capability-facts)).

### Context windows and unknown facts (D17, 2026-10-26)

Johannes, [D17](../sources/johannes-intent-2026-10-26.md): "We already had a branch for
getting llm information in the old GTA i thought we reused that? [...] So get that going!"
The Opus app audit found **Put live** disabled in every fresh project: no source stated the
agents' `context_tokens`, and only a reviewed override plus a new Thread got past it.

**What GTA has, and why it did not fill the gap.** GTA's LLM-information work is on its
`dev` branch, which DMW pins (`8844849`): #24 `DynamicModelSelection` was merged and partly
ported, and #28 `feat/capability-discovery` adds `capabilities.discover` with a persistent
cache, the tool-use probe and route status (GTA `docs/dev-branch.md`). DMW uses all of it
for API-key routes (above). Anthropic's and Gemini's listings state input and output
limits; OpenAI's and KISSKI's state IDs only, so GTA leaves their windows unknown until a
context-overflow error states one (`observed`). Claude Code and Codex run over ACP in the
connector, not through GTA, and ACP's `initialize` and session options name no window.
GTA's own local Codex probe reads the app server's `model/list`, which has no window
either (`gta/completion/local/codex/probe.py`).

**Where the window comes from now.** Each fact names its source; nothing is a constant.

| Source | Route | Evidence | When |
|---|---|---|---|
| `reported` | ACP agents with an LLM catalogue | the agent's own installed catalogue: Codex's `codex debug models`, field `context_window` per `slug` | at connector start, on **Look again on this PC** in **Go live…** (`capabilities.refresh`), when a turn shows a new agent version, and with `capabilities probe <agent>` |
| `observed`, provenance `estimate` | every ACP agent | ACP `usage_update.size` ("total context window size in tokens"): the last a completed turn reported, for the LLM the session had confirmed then. A hint, shown and never matched | after each completed turn; kept in `capability-facts.json`, so it outlives a restart |
| `reported`, `observed` | API-key routes | GTA's listing and overflow facts | unchanged |

- The catalogue command runs read only, with the agent's own environment (`CODEX_HOME`)
  and program: `CODEX_PATH`, or else the `@openai/codex` codex-acp depends on, which is
  what codex-acp's sessions run. It sends no prompt and opens no session, within the
  agent's start time limit and 8 MiB of output. `[agents.<name>] model_catalogue =
  { command, format }` names another; `format` is a shape (`codex_models`), not a provider.
  Hidden LLMs and fields other than `context_window` are not read. The evidence names
  the format and the program's name only (`codex_models catalogue of codex`), never an
  argument, which could hold a secret, nor a folder.
- **One budget per report** (`capabilities/reportFacts.ts`). Every fact is checked against
  the protocol's `CapabilityFact` definition first (ID and evidence lengths, key pattern),
  so an invalid one neither takes room nor invalidates the report. Host overrides, stored
  probes and observations and what agents and API routes report come first; the agents'
  catalogues share what is left of the schema's limit in equal parts, a smaller one
  passing its unused part on. One claim per identity (route, LLM, key, source) is kept:
  an equivalent repeat is dropped, otherwise a stated claim wins over an estimate and a
  newer one over an older. Facts are collected by iteration, never spread into a call.
  Host overrides are mandatory and keep room first; if they exceed the limit themselves
  (a pattern expanded over a long LLM list), their route is reported `failed` with
  `configuration_invalid`, so no known negative quietly becomes unknown, and the detail
  names each entry that did not fit: its place in `capability_overrides`, key, LLM
  pattern, how many facts it expanded to and how many were left out, and that the limit
  is shared by every route of the PC (R4-3). Optional facts (stored observations and
  probes, what agents and API routes report) come next: what of them does not fit is only
  counted, per route, in `omitted_facts`, which never blocks (R4-2). The fact store keeps
  each route's newest 1,000 observations.
  Each agent's report carries `model_catalogue` (`state`, `facts_reported`,
  `facts_invalid`, `facts_over_budget`, and for a failed read its `cause`: `not_started`,
  `timed_out` or `no_catalogue`, #203): counts and a cause only, never a row or the
  program's output. The connector's log says the cause too (`model_catalogue_failed`).
  Output that is not a catalogue is a failed read; rows the parser refuses (no usable slug, a window that is
  not a positive integer) count as invalid, a hidden or windowless LLM does not.
  **Profile → Connectors** shows the counts when something was left out, why a read
  failed, and an agent's problem when it failed.
- **Estimates are hints** (R2-1, D17). A fact has a `provenance`: `stated` (the default) or
  `estimate`. ACP marks no `usage_update.size` as the provider's, and claude-agent-acp
  also sends estimates (a seed until the answer states the window, and sometimes after),
  so the connector reports the last size of a completed turn as an `estimate`. The server
  never decides with an estimate: the requirement stays unknown and its basis keeps the
  estimate as `hint`, which the warning shows ("this agent reported about N; DMW can't
  confirm it"). Catalogue facts and an observation an adapter marks as the provider's
  (`authoritative`, provenance `stated`) decide as before; an estimate never replaces a
  stated one. No adapter marks one yet; a proposal to the adapter's owner is pending.
  Within one source the server selects stated facts first, by specificity and recency,
  and an estimate only when no statement decides (R3-2). The connector always sends
  `provenance`; a report without it comes from an older connector, and the server reads
  its `observed` `context_tokens`, which were `usage_update` sizes, as estimates, in new
  and stored reports alike (R3-1). Any other fact without it stays stated.
- An observation is filed under the LLM the session has confirmed at that moment: the
  LLM the agent's `setConfigOption` answer names (its own ID, perhaps an alias; DMW
  guesses none), then each `config_option_update`. A changed LLM starts the turn's
  window over, so two LLMs' sizes never mix; the turn's result and its usage name the
  LLM it ended on. The ACP connection keeps each session's options for its whole life,
  including an update sent between turns, so a continued session starts from the options
  last stated (R3-3). Without a confirmed LLM nothing is recorded: never a route-wide
  fact.
- The fact store's format is `dmw-connector-capability-facts/2`. Loading the earlier `/1`
  drops its route-wide observed `context_tokens` of agents (which held for every LLM)
  and keeps the LLMs' own as estimates; probes are untouched. A file in a format the
  connector does not know (a newer connector's) is kept as it is: none of its facts is
  used, nothing is written to it, and the connector logs
  `capability_facts_format_unsupported` with the format named only if it is of the file's
  own family (R3-8). No turn is blocked.
- Only an agent route's unmarked observed `context_tokens` is read as an estimate: an
  older connector also sent GTA's provider-stated windows unmarked, on API-key routes,
  and those stay stated (R4-1).
- The probe session of a refresh (`session/new`, `session/close`) is bounded by the
  agent's start time limit and the adapter ended after it; the catalogue is reported as
  soon as it is read, whatever the probe session does.
- The connector reports the facts; the server keeps the latest report per connector, so
  "What DMW knows about this LLM" shows each with its source, evidence and time.
- **Look again on this PC** sends `capabilities.refresh` through
  `POST /api/connectors/{id}/capabilities/refresh` (the connector's owner only;
  `connector_offline` when it is not connected); the dialog reads the route options again
  until the connector's next report arrives.

**Unknown warns, lacking blocks.** `RequirementEvaluation.blocks` is true only for
`not_met`. Turn preparation (`ensure_capable`) raises `capability_mismatch` only for those;
an unknown requirement is recorded in `turn_requested.capabilities` with outcome `unknown`,
and the Thread shows a warning on that turn's entry. Route options keep unknown gaps
(`known: "unknown"`), and `runs_every_turn` is true when no gap is `no`. **Go live…** shows
them as a warning ("DMW does not know everything it needs yet") and leaves **Put live**
enabled. Capability overrides stay for judgements and for facts nobody reports.

**Replies need the window their input fills** (built provisionally, awaiting acceptance).
A step states its own minimum; a `reply` had none, so with no context fact it got no
warning. Preparation now adds `context_tokens at_least` an estimated minimum for the
prepared input (`threads.preparation.estimated_characters_per_token`). It counts only the
newly prepared text: not what a continued session holds, nor tool schemas, tool results
or room for the answer. Unknown warns on the turn as above; a known window that is smaller
blocks, as for steps. Route options cannot know a reply's input before it is prepared, so
**Go live…** shows no context gap for replies.

### Asked where the LLM is picked (F39, 2026-10-27)

Johannes decided on 27 Oct ([decisions-frontend.md F39](../decisions-frontend.md#f39--model-capabilities-fetched-kept-with-the-models-and-a-connect-button)):
where an LLM's context size is unknown, DMW asks for it where the LLM is picked and saves
the answer as a reviewed project setting. Facts about one PC stay in its connector.

- **Where.** The go-live form (`HostingChoiceForm`) shows `ContextSizeField`
  (`frontend/src/features/connectors/models/`) under the chosen LLM's facts, while no source
  decided `context_tokens` (`decided` is `null` in the route options).
- **Never a guess.** The field starts empty. An agent's own estimate (the D17 hint) is shown
  beside it and never saved on its own. Only a positive whole number can be proposed.
- **One write path.** The answer becomes a new `capability_overrides` item with one entry
  (route kind, the route's identity, the LLM ID or `*`, `context_tokens`, the number, and
  where the person read it), saved through the same `itemEditAt` and `AddToChangeSet` as the
  overrides form (CAP-4). A curator reviews it; it applies from its merge on.
- **Still to route (to the go-live form's owner):** `assertableGaps`
  (`features/threads/hosting/capabilityFacts.ts`) still offers an "assert" link for an unknown
  `context_tokens`, which opens the overrides form prefilled with the step's *requirement*
  (such as 32,000), not the LLM's size: a second way to answer, and a guessed value. Proposed:
  `assertableGaps` leaves out `context_tokens`, which `ContextSizeField` now asks for; whether
  the link stays for other keys follows the Library's Capabilities tab going (F39).
