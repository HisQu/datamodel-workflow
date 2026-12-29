# C-M · MCP endpoint

Status: draft for M3 · Owner: the API layer (`dmw.api.mcp`) · Container: DMW server ·
Language: Python 3.13

A second door into the same module functions as the HTTP API, with no logic of its own
(architecture §4.2). The tools call modules A, B, C and D; module C records each call.

## Responsibility

Give an agent that runs for one Thread the DMW tools that Thread allows, with the host's
rights, and record every call in the Thread's log.

## Satisfies

FR-THREAD-9 (tools that condense context to the relevant data and data model parts),
FR-THREAD-8 (agents find and quote Threads), FR-WF-1 (the tools a step may use),
FR-MODEL-2 (checks on proposals), FR-MODEL-7 (annotation output); NFR-3, NFR-5, NFR-6,
NFR-10 for its part.

## Transport

The Streamable HTTP transport of MCP 2025-11-25, in its stateless form:

- `POST /api/mcp`: one JSON-RPC message per request. Requests are answered with
  `Content-Type: application/json`; notifications and responses with 202 and no body.
  JSON-RPC batches are rejected (400).
- `GET /api/mcp` and `DELETE /api/mcp`: 405. There is no server-initiated stream, so no sampling,
  elicitation or `tools/list_changed` in the MVP.
- No `MCP-Session-Id`. Every request carries its token, so there is no MCP session to
  hijack or lose; the agent session that matters is DMW's own (T-5).
- `MCP-Protocol-Version` must be one of `supported_protocol_versions`, otherwise 400, as the
  spec requires.
- If an `Origin` header is present and not in `allowed_origins`, the answer is 403 (the
  spec's protection against DNS rebinding). Agents send none; browsers do.
- Methods: `initialize` (server `dmw`, capabilities `{tools: {listChanged: false}}`,
  `instructions` from configuration), `ping`, `tools/list`, `tools/call`.
- `tools/list` returns the tools of the token's Thread: for an isolated session the
  step's tools, otherwise every tool the Thread's Workflow steps and conversation settings
  allow. Which of them a given turn may call is checked on each call, because one agent
  session serves turns with different tool sets.
- Every tool declares `inputSchema` and `outputSchema`; results carry `structuredContent`
  and the same JSON as text, for clients that read only text.

## Published schemas

`tools/list` publishes a projection of each tool's Pydantic models made for agents
(`api/mcp/client_schemas.py`); calls are still validated against the full models. Agents fit
a tool's schema into a budget of their own. Codex compacts an input schema above 5,000 bytes
of its type and descriptions: it drops the descriptions, then the `$defs` (a `$ref` becomes
"anything"), then every object deeper than three levels (openai/codex
`tools/src/json_schema/compaction.rs`). The unchanged 74 KB edit union of
`propose_change_set` reached Codex as `edits: Array<unknown>`, so agents guessed the edit
shape (X-1, 29 Oct). The projection:

- inlines local `$ref`s; a union two or more definitions use stays one definition, written
  once (the item content that `create` and `replace` both take); a type that contains itself
  is written once, then named;
- writes `anyOf` for `oneOf` and drops the OpenAPI `discriminator`: the branches differ by
  their discriminator's constant, so a value still matches one of them only;
- drops Pydantic's generated titles and keeps descriptions;
- keeps the schema's type (its type keywords, without descriptions and value limits) within
  `maximum_tool_input_type_bytes`, so a client that drops descriptions still has every
  type. Above it, the largest branch of a union nested in another union's branch is
  published as an object with its discriminator and the tool's hint where its shape is
  shown, until the type fits. A tool's own choices, its top-level unions, are always
  written out.
- `propose_change_set` offers content of the item kinds the session may change only: an
  isolated session's turn, otherwise every kind the Thread's steps and reply settings
  allow (the call refuses any other). A session whose steps name none sees every kind.

Within the default budget every library step that proposes keeps every type of its kinds;
the process assistant's talk, which may change ten kinds, leaves out its six largest.
`just verify`'s live turns call the real published `propose_change_set` on both agents.

## Tokens

- **Issued** by module C, through module A, for each `fresh` or `isolated` agent session
  and each API-key session ([threads.md T-5](threads.md#t-5--agent-sessions-are-caches-the-log-is-the-truth)),
  and sent to the host's connector in `turn.start` ([connector-protocol.md](connector-protocol.md#messages)).
- **Form:** `dmwm_` and 32 random bytes, base64url; the prefix lets secret scanners spot
  it, like A's `dmws_` and `dmwi_`.
- **Stored** by A (`accounts_scoped_tokens`) as SHA-256 only, with the user (the host), the
  project, the scope `{kind: "thread_agent_session", thread_id, session_key,
  connector_id}`, the expiry and a state. A stores the scope and never interprets it, as
  with curator item kinds ([accounts.md](accounts.md#concepts)).
- **Lifetime** `token_lifetime_minutes`; module C closes the agent session before its
  token expires. **Revoked** when the session closes, the Thread is saved or closed, the
  host changes, the connector is revoked or the user disabled.
- **Presented** as `Authorization: Bearer …`, never in a URL. An invalid, expired or
  revoked token gets 401 with `WWW-Authenticate: Bearer error="invalid_token"` and no
  reason, like A's `authentication_required`.
- **Not OAuth.** MCP authorization is optional; DMW provisions the token to the agent
  through the connector, as a static header. The endpoint does what the spec asks of a
  resource server (bearer header only, its own tokens only, 401 and 403), but publishes no
  protected-resource metadata, because no authorization server can issue these tokens. A
  token is valid at this endpoint only, and DMW never passes it on (the spec's rule against
  token passthrough).
- **A's interface** (new): `issue_scoped_token(user, project, scope, lifetime) → token`,
  `authenticate_scoped_token(token) → (principal, project, scope)`,
  `revoke_scoped_tokens(scope filter)`.

## Handling one tool call

```mermaid
sequenceDiagram
  participant AG as Agent (host's PC)
  participant E as MCP endpoint
  participant A as Accounts (A)
  participant C as Threads (C)
  participant X as B / C / D functions
  AG->>E: POST /api/mcp tools/call (Bearer dmwm_…)
  E->>E: Origin, protocol version, body size
  E->>A: authenticate_scoped_token
  A-->>E: host principal, project, scope
  E->>C: active turn of this agent session; allowed tools; call count
  E->>A: require(host, action, project)
  E->>X: the tool's function, with the Thread's bindings
  X-->>E: result with the exact versions read
  E->>C: record_tool_call (entry), record_step_output if a submission
  E-->>AG: result (or isError with a problem)
```

1. Token valid → principal (the host), project, scope. The token is checked before the
   body is read, and the body is read only up to `maximum_request_bytes`, so an
   unauthenticated request costs no memory (security review L-7).
2. The Thread's open turn is `running` and belongs to this agent session; otherwise
   `no_active_turn`. A call from that session while the turn is still `dispatched` is
   the turn's acceptance, as the connector hub records `turn.accepted`. The connector
   starts the agent as it sends `turn.accepted`, and the hub may store that after the
   agent's first call has arrived. The same rule applies to a `turn.finished` for a
   still-dispatched turn ([connector-protocol.md, Delivery](connector-protocol.md#delivery-acknowledgements-and-idempotency)).
   A call from any other session, or with no open turn, accepts nothing and is refused.
   `tools/list` and `initialize` need no active turn and accept nothing.
3. The tool is in the turn's DMW tools (`tool_not_allowed`): its step's own and every read
   ([threads.md T-3a](threads.md#t-3a--what-a-run-reaches)). The turn has made fewer than
   `maximum_tool_calls_per_turn` calls (`tool_call_limit_exceeded`), the token is within
   `calls_per_minute_per_token` (`rate_limited`).
4. A's permission for the tool's action, for the host. A turn that another participant's
   message started still acts with the host's rights; the turn records whose messages it
   covered (Q-42). Then the arguments are checked against the tool's input schema.
5. The tool runs. Reads use the Thread's bindings unless the input names an exact
   version, and every result names the exact versions it read (NFR-16). An exact
   version the agent names (`read_source_text`'s reference, `submit_annotations`'
   `document`) must belong to the Thread's project; another project's is
   `resource_not_found`, as if it did not exist (security review M-3,
   `collection_versions.require_in_project`). Thread starts, forks, attached Workflows,
   ad hoc steps and agent instructions pass the same check in module C, next to the
   bindings check.
6. Module C appends the `tool_call` entry, and a `step_output` entry for a valid
   submission.

### Results in parts

Live on 4 Dec, a worked vita that `read_process_item` returned was under
`maximum_tool_result_characters` but over Claude Code's own limit on one tool result.
Claude Code then saved the result to a file outside the Run's box and told the agent to read
it with a shell. The shell was refused, so each Run lost one round. So the endpoint, which
owns the one size rule, never sends more than `maximum_inline_result_characters` in one
answer (default 20,000, below the agents' limits). The same rule holds on every route.

- A result over `maximum_tool_result_characters` stays a tool error (`content_limit_exceeded`).
- A result over `maximum_inline_result_characters` is cut into parts by characters. The
  text cut is the compact JSON text a whole answer carries, which is lossless (an integer
  beyond 2^53 stays exact) and never larger than the cap. Each part fits an answer even with
  its characters escaped, so it holds at least half its room. The settings are refused at
  start when the largest result would need more than half of `maximum_tool_calls_per_turn`.
  So a turn can always read a result to its end (11 parts at the defaults).
- The call is answered with the first part: `{result, tool, part, parts, text}`. A sentence
  before the part says that the parts, joined in order, are one JSON text, that a part alone
  is not, and how to read the next part. Every tool's published output schema allows this
  answer beside its own. The limit bounds the text and the structured content each, as the
  cap does.
- `read_thread_entries` sizes a value's piece to one inline answer, so a piece never comes in
  parts itself.
- `read_result_part(result, part)` gives the other parts. It needs no right of its own, and
  every turn reaches it (T-3a). A turn that does not have it gets its results whole, as
  before.
- Module C holds the parts in memory (`ResultParts`), as it holds clean drafts. Only the
  turn whose call made the result can read them, and at most 64 results are held. A part of
  a result that is no longer held is refused with "call the tool that gave it again"
  (`resource_not_found`). This covers another turn, eviction and a restart. Nothing is
  stored: the `tool_call` entry records the call as before.

## Tools

Every tool the endpoint serves, in the order of `server/src/dmw/api/mcp/tools/registry.py`;
the step catalogue (`DMW_TOOLS`) names the same tools, and a test holds the two together. Names
are what the agent sees after its MCP prefix (`mcp__dmw__…` in Claude Code). Each tool also has
a title in every UI language: the step catalogue serves it to people, `tools/list` leaves it
out. Every input and output below is a Pydantic model; `tools/list` serves the schemas. A `?` marks an optional
input. Memory authorization and visibility are owned by the memory service through module
A's permission port ([memory.md MEM-2](memory.md)); this endpoint adds no independent policy.

| Tool | Input | Output | Action |
|---|---|---|---|
| `read_source_text` | `reference`: a `VersionRef`, a `SegmentRef`, or a document key resolved at the bound corpus version; `offset?` (code points); `max_characters?`; `include_segments?` | `document` (`VersionRef`), `segment` (`SegmentRef` or null), `key`, `metadata`, `text`, `offset`, `total_characters`, `truncated`, optional `segments` tree with each segment's path, ref and span | `read_project` |
| `search_corpus` | `query` (1–500 characters, DMW's one search syntax: [content.md D-16](content.md#d-16--corpus-search-m3)), `segment_type?`, `limit?` | `corpus_versions`, `hits: [{segment, document, document_key, snippet, score}]`: documents, each with the segment where it matches most and its exact version; the Run's corpus version, or each of the project's where it binds none (threads.md T-3a) | `read_project` |
| `describe_corpus` | none | `corpora: [{corpus_version, documents, described_documents, segment_types: {type: count}, metadata_keys}]`: the Run's corpus version, or each of the project's corpora that is not archived where it binds none; counts and kinds only, never a text, key or title; types and keys count the first `described_documents` (at most 200) | `read_project` |
| `search_ontology_terms` | `query` (an IRI, a CURIE, or label, abbreviation or definition text), `term_kinds?`, `limit?` | `content_version`, `terms: [{iri, kind, labels, definition, module, deprecated, replaced_by, matched: {field, text}}]`, best first by the one term lookup (below); the data model only | `read_project` |
| `read_ontology_slice` | `iris` (1–50 IRIs or CURIEs), `depth?` 0–2, `format?`: `turtle` or `term_cards`, `relations?` (schema-graph relations: `subclass_of`, `subproperty_of`, `domain`, `range`, `restricts`, `restricts_to`, `instance_of`, `inverse_of`, `equivalent_to`), `direction?` (`outgoing`, `incoming`, `both`), `connect?` | `content_version`, `modules` read (`VersionRef`s), the slice, its `edges`, with `connect` the `paths` joining the terms, `missing_iris`, `truncated` | `read_project` |
| `select_ontology_slice` | `text?` (a passage, ≤ 20,000 characters), `iris?` (≤ 20 anchors); one of them | `content_version`, `modules`, the slice as compact cards (`slice`), `terms: [{iri, tier, why}]`, `candidates`, `status` (content D-19) | `read_project` |
| `read_term_cards` | `iris` (1–50 IRIs or CURIEs), `annotation_properties?` (≤ 20) | `content_version`, `modules`, `cards` (kind, labels, definition, parents, domain, range, module, `replaced_by` of a retired term, the annotations asked for), `unknown_iris` | `read_project` |
| `find_term_usage` | `iri` | `content_version`, `domain_of`, `range_of`, `subclasses`, `items` naming the term (shapes, questions, examples, label lists, process items) | `read_project` |
| `list_ontology_modules` | none | `content_version`, `modules`: each one's name, exact version, `release` (the `owl:versionInfo` its own file names) and `upstream` (the repository, commit and path the project pins it to, TA-2). The versions to quote, not those a guideline's text names (Daniel's D-4, issue #247) | `read_project` |
| `read_competency_questions` | `tags?`, `query?`, `include_sparql?`, `limit?` | `content_version`, `questions: [{question_ref, question, tags, sparql, example_answer}]` | `read_project` |
| `search_reference_vocabularies` | `query` (1–500), `vocabularies?` (names), `kinds?`, `offset?`, `limit?` (default 10), `token_budget?` (200–8000, default 1500) | `content_version`, `vocabularies: [{name, version, terms, problem}]`, `total_matches`, `cards`, `next_offset`, `cut_by_budget` ([Reference vocabularies](#reference-vocabularies)) | `read_project` |
| `read_reference_concept` | `iri`, `vocabulary?` | `content_version`, `vocabularies`, `concept` in full with its neighbourhood, or null | `read_project` |
| `search_dmw_vocabulary` | `query` (1–500), `vocabularies?` (`dmw-process`, `dmw-terms`), `kinds?`, `offset?`, `limit?` (default 10), `token_budget?` (200–8000, default 1500) | `vocabularies: [{name, version, namespace, terms}]`, `total_matches`, `cards`, `next_offset`, `cut_by_budget` ([DMW vocabularies](#dmw-vocabularies)) | `read_project` |
| `read_dmw_term` | `iri` | `vocabularies`, `term` in full with its neighbourhood, or null | `read_project` |
| `read_data_type` | `iri`, `limit?` (1–50, default 20) | `content_version`, `core_vocabularies`, `ontology_modules` read; `iri`, `status` (`usable`, `no_single_base`, `not_a_data_type`, `unknown`), `defined_in`, `term` or null; `base`, `lineage` (the type and each data type it extends, more specific first, with labels); `representation`; `filled_inputs` and `giving_outputs` (step and Workflow ports with every alternative, versions, tool) with totals; `extension` ([Data types](#data-types)) | `read_project` |
| `search_threads` | `query`, `limit?`, `include_this_thread?` | `hits: [{entry, thread_title, author_label, at, snippet}]` in this project | `read_project` |
| `read_thread_entries` | `entry` (`ThreadEntryRef`, or `#N` for entry N on the session's own path), `before?`, `after?` (0–20); or `value` (`@text`, `@output`, or an input value's name) and `offset?` | cards of the entries on that entry's path: kind, author label, time, a short text (its share of the answer cap, at most 2,000 characters as the answer writes them), and `shortened` (the values the card cuts, with `total_characters`, as many as fit its share; a last text line counts the rest and says that the entry alone, or a larger answer limit, names them all); the cards that fit the answer cap, in path order (the asked entry and those after it first), and `note`, which counts the entries left out and says to read fewer at a time; with `value`, one `piece` of that value of the one entry from `offset`, at most 20,000 characters and within the answer cap, never empty while the value goes on, with `next_offset`; values are `@text`, `@output`, the start's and a run's typed inputs (`<step>.<input>`); an offset past the value's end, a missing entry or value is refused (a missing value's refusal names the entry's values that fit 300 characters and counts the rest in `more_values`) (19 Nov: no value a Run holds is out of an agent's reach) | `read_project` |
| `search_memories` | `query`, `limit?` (≤ 20) | `hits: [{memory_id, title, note snippet, last_used_at}]` | `read_project` |
| `read_memories` | `memory_ids` (1–10) | `memories: [{memory_id, title, note, sources: [{entry, thread_title \| null, text \| null}]}]` | `read_project` |
| `save_memory` | `title`, `note?`, `reason`, `sources: [{entry, quote, occurrence}]` (1–5), `replaces?` | `memory_id`, `state` (`active` or `proposed`) | `read_project`; the memory is the host's alone (MEM-2, J-01 (a)) |
| `list_skills` | none | the step's `skills: [{name, description, use, skill}]` | `read_project`; only the turn's skills (processes.md P-10) |
| `read_skill` | `name` | `skill` version, `digest`, `skill_md`, `files` | `read_project`; only the turn's skills |
| `read_skill_file` | `name`, `path` | `text` of one bundled file | `read_project`; only the turn's skills |
| `list_process_items` | `kinds?`, `text?` | `content_version`, `items` (prompts, label lists, steps, Workflows, tools, skills, artifacts) | `read_project` |
| `find_process_items` | `query`, `kinds?`, `limit?` | `content_version`, ranked `items` with pinned versions, descriptions and interfaces | `read_project` |
| `item_usages` | `ref` (item ID or `item@blob`) | `content_version`, `usages`: consuming item version, bound target version, field | `read_project` |
| `read_process_graph` | `about?` (item ID) | `content_version`, `n_triples` in the DMW process ontology | `read_project` |
| `read_process_item` | `item` (`VersionRef`) | `reference`, `kind`, `content`; an item over the result limit is refused (413) | `read_project` |
| `validate_definition` | `content`, `item_id?` | `valid`, `problems` (format and cross-item rules); nothing is committed | `read_project` |
| `run_tool` | `tool` (a tool `VersionRef`), `parameters?`, `inputs?` (values by name) | `tool`, `run` (the `ThreadEntryRef` of the run's result), `outputs` (`{kind, value}` by name) | none: the turn's `item_tools` decide (W2-6) |
| `propose_change_set` | `title`, `description?`, `client_key?` (new proposals only), `change_set_id?` with `expected_head?` (to add a commit to a change set this Thread opened), `edits` | `outcome` (`proposed`, or `nothing_to_change` when every edit would store what the latest version holds, with no change set), `change_set_id`, `head`, per item: kind, ID, new `VersionRef`, added and removed triple counts, touched terms; the check run summary | `propose_change` |
| `run_checks` | `change_set_id` | the check run: overall status; per check its ID, kind, status, summary, finding count and the first findings | `propose_change` |
| `read_change_set` | `change_set_id`, `offset?`, `limit?` (1–100, default 20), `triples_per_unit?` (0–20, default 3), `token_budget?` (200–8000, default 2000) | the header, review state and one page of review units ([Change sets](#change-sets)) | `read_project` |
| `resubmit_change_set` | `change_set_id`, `reason` | `change_set_id`, `state`, `head`, the new check run | `propose_change`; only a change set this Thread opened |
| `submit_annotations` | `annotations: [{segment_path, quote, occurrence, label, note}]`, `document?` (default: the Thread's subject) | `accepted` (this call's), the turn's annotations for the document so far, each anchored as `{segment, start, end}`, and `refused: [{index, reason}]`. What anchors is recorded and added to the turn's output; a span with the same label is replaced, not doubled; with nothing that anchors, `output_invalid` (TB3-03) | the turn's step must declare an `annotations` output |
| `check_instance_data` | `document?` | `problems: [{line, reason}]` (`line: null` for the draft as a whole), `coverage` (statements, triples, individuals, individuals per class), `draft_sha256`; records nothing | comes with `submit_instance_data`; reads the turn's draft file from its host's connector (`draft.read`, [threads.md T-3b](threads.md#t-3b--an-agent-steps-large-output-is-a-draft-file)) and runs the submission's own check |
| `submit_instance_data` | `document?`; the statements are the turn's draft file, one JSON object per line (`{turtle, evidence: [{segment_path, quote, occurrence}], note, claim}`, one optional `{prefixes}` line) | `accepted`, `triples`, `output_entry` (the `step_output` entry it is recorded in); never the statements themselves, so a large extraction's answer stays under the result limit; the call records the draft's SHA-256, size and statement count | the step declares an `instance_data` output; terms of the bound data model only, its shapes pass ([knowledge-data.md K-9](knowledge-data.md#k-9--instance-data-a-second-kind-of-extraction-result-m3-4-q-113-q-118)); every problem by line, nothing recorded until all pass |
| `propose_term_candidates` | `change_set_id`, `head`, `candidates` (scores 0–1, evidence), `tool_run_entry?` | `proposed` candidate proposals for curators (curation-ui.md CU-6) | `propose_change` |
| `correct_reviewed_result` | `messages`: the entry numbers of the person's messages asking for it, each their own, covered by this reply and newer than the review | `review` (the waiting review's `ThreadEntryRef`), `next`; after the reply, that review's talk runs with the person's messages ([workflows.md TA-6](workflows.md#as-built-talk-with-the-agent-f105-2026-10-28)) | `read_project`; a reply turn while a review that offers a talk waits |
| `read_result_part` | `result`, `part` (from 1) | one part of a result too large for one answer: `result`, `tool`, `part`, `parts`, `text` ([Results in parts](#results-in-parts)) | none of its own; only the turn whose call made the result |

The three skill reads are offered only to a session without a Run's box. A session whose
connector agreed `run_boxes/1` gets a token marked so (`skills = files`); it fetches the
turn's skills into the box instead, and its skill reads are neither listed nor callable.
`GET <path>/skills` with that token answers each of the turn's skills as `read_skill`
renders it, every file of its folder as text, at most `maximum_skill_folder_bytes` in all.
It needs the host's right to read the project, as the skill reads do, and refuses a token
without the mark ([threads.md T-3c](threads.md#t-3c--a-runs-box-on-its-host)).

Details that matter:

- **Depth of a slice:** 0 is the triples whose subject is one of the terms; 1 adds their
  direct parents and children and the properties with them as domain or range; 2 adds
  one more step. This is how the agent reads "this part of the ontology" without the
  whole data model in context (FR-THREAD-9, intent ¶1).
- **Proposal retries.** A new proposal may name `client_key` (1 to 200 characters), unique
  per project and caller. Persist the key before calling and retry with the same payload
  and actor. Retries return the original change set, including after a lost response or
  interrupted opening; completed retries add no edits or check run. The key remains
  reserved when the change set is merged or scrapped. Omitting it opens a new change set.
  Supplying both `client_key` and `change_set_id` is `invalid_value`: commits to an existing
  change set still use `expected_head`. HTTP accepts the same key in the proposal body.
- **Edits** in `propose_change_set` are `create_item {kind, content}`, `replace_item
  {item_id, based_on, content}`, `patch_rdf_item {item_id, based_on, add_turtle,
  remove_turtle}` and `remove_item {kind, item_id, based_on}`. `based_on` is the version
  the agent read; if the item has another version where the change set starts, the call
  fails with `content_version_conflict` and the current version, and nothing is written,
  so an agent never overwrites a change it did not see. Item kinds are limited to the
  step's `allowed_item_kinds` (for reply turns: the Thread's settings). Patches let an
  OPA-like step add classes without sending the whole module.
- **Annotations** are all or nothing. The server checks: the segment path exists in that
  document version; the quote occurs at least `occurrence` times inside that segment; the
  label is a key of the label list version the step's placeholder resolved to; no
  duplicate span and label; at most `maximum_annotations_per_submission`. A failure lists
  every bad item with its index and reason (`output_invalid`), so the agent can correct
  them in the same turn. A later valid submission in the same turn replaces the earlier
  one ([workflows.md W-6](workflows.md#w-6--outputs-have-named-parts-of-typed-kinds)).
- **A change set as output:** when the step's output is `change_set`, the latest
  successful `propose_change_set` of the turn is its result.

### Reference vocabularies

A reference vocabulary is consulted, never imported (checks.md TA-1). The RG binds the
historians' taxonomy (624 KB, 950 terms). Before these tools only the term matcher's tool
step could read it, and `read_process_item` refuses the artifact
([phase-2 report §5](../demo/rg/ontology-move-phase-2.md#5-findings)). The two tools let an
agent find the concept a new term should map to, and see whether the term already exists,
without the vocabulary in its context.

- **Found by role.** The tools read the artifact the project binds to
  `reference_vocabularies` at the Thread's content version, and each vocabulary it names.
  A project that binds none gets empty results; a vocabulary that cannot be read is listed
  with its `problem`. Names in `vocabularies` come from that listing.
- **What matches** is the one term lookup's (`content/ontology/term_lookup.py`), which
  `search_ontology_terms` and the Data model page's term search use too: the exact IRI
  (or a CURIE, with the closure's prefixes), labels (`rdfs:label`, `skos:prefLabel`),
  alternative labels (`skos:altLabel`, `skos:hiddenLabel`, OBO's alternative term),
  trigger forms (the vocabulary's or the project's trigger properties, such as
  abbreviations), the IRI's local name and definitions (`skos:definition`, IAO's
  definition, `rdfs:comment`; only where the query starts a word), in any language. Case,
  accents and spacing are ignored (`pfrunde` finds `Pfründe`). Terms are OWL classes and
  properties, SKOS concepts and schemes, and individuals.
- **Ranking.** By match first (exact IRI, whole text, start, part, every word of the
  query), then by field (label, alternative label, trigger form, local name), so a whole
  abbreviation beats a label that only contains the query (orchestrator, 3 Dec);
  definitions after every name match. Last, a query of several words also finds terms
  that share only some of its words across their names and definitions (a definition word
  only where it starts a word), most shared words first. There a word counts only if it
  has at least three characters and at most half the searched terms hold it, so filler
  words count in no language and no word list is needed. Within each of these tiers, a
  retired term follows a live one, then the order is by label. Each hit names the field
  and text that matched; for a term that shares only some words, the field that holds the
  most of them.
- **Cards** carry `iri`, `vocabulary`, `kind`, `labels` (`text@lang`), a definition
  excerpt (240 characters), `parents` as `{iri, label}`, `matched` (the field, and its
  text when the excerpt does not show it), up to five alternative labels and trigger forms
  with their totals, `schemes`, and for a retired term `deprecated` and `replaced_by`. Cards are added until the next would pass
  `token_budget` (estimated with `threads.preparation.estimated_characters_per_token`,
  capped by `maximum_tool_result_characters`). The first card always comes; `next_offset`
  pages on.
- **A concept read** gives every label, trigger form, definition, example and note (each
  at most 4000 characters), SKOS mappings, domain and range, and the neighbourhood:
  parents, children, siblings, `skos:related` terms and the properties with the concept as
  domain or range, each list at most 50 with its total.
- **Pure.** No LLM and no embedding. The index is built from the parsed Turtle once per
  artifact version (`content/term_alignment/vocabulary_index.py`, `vocabulary_search.py`)
  and kept for the eight most recently read. On the RG taxonomy: 0.05 s to index, about
  25 ms a search, 600 to 5000 characters a page instead of 617 000.

### DMW vocabularies

DMW's own vocabularies are the DMW process ontology `dmwp:` (`dmw-process.ttl`, release
1.0.0, PG-1) and the terms vocabulary `dmwt:` (`dmw-terms.ttl`, identifiers.md ID-2). Before these tools an
agent saw only the `dmwp:` terms the process graph uses, so a project term could not be
given its DMW parent by search (core-skills.md CSK-3).

- **Where they are read.** From the server's files, where the code loads them today.
  `content/process/graph/dmw_vocabularies.py` `dmw_vocabulary_files` is the one function
  that says where; Q-111 repoints it to the content of a DMW project. Being built in this
  package (AR-04): these tools take the process ontology from the content version's pinned
  data-model closure (`content/services/process/model_closure.py`), the same one the process
  checks, type resolution and the Data model page read (process-governance.md PG-3).
- **Same reads as reference vocabularies.** The same index, matching, ranking, cards and
  budget as [Reference vocabularies](#reference-vocabularies), parsed once per server run.
  A `dmwp:` term the exporter never writes itself has `abstract: true`; one whose item
  format is not built yet has `reserved_for` with its work package. Neither is a type to
  extend for an item.
- **Versions.** Each vocabulary's version is cited as every ontology's is: its name, its
  `owl:versionInfo` and the first 12 hex digits of the file's SHA-256 as build metadata
  (`dmw-process 1.2.0-dev+1a51772e41fb`, W-12); `references_read` names both.
- **Resource.** Both tools read process items' vocabulary (`process_items` in the
  Workflow view's map), and need no binding.
- **Scope.** `read_dmw_term` reads the server's core vocabulary files only: the core a
  Thread runs with, since the core is in code (ADR-0029 V-c), but not the project's or its
  libraries' ontology modules. A project or library type, and any type as a Thread's
  pinned closure has it, is `read_data_type`'s.

### Data types

`read_data_type` (ADR-0032 D9) is the one bounded read of a data type as the Thread's
pinned closure has it, for an agent that reuses or extends types (types-tooling R5).

- **Owner.** Module B's `TypeContractService` (`content/services/process/type_contracts.py`)
  builds the contract from the existing owners: the type model of the content version's
  pinned closure (`process_contracts.type_model`) for the lineage and base, D7's fit rules
  for the ports, the step and Workflow listings for the versions, and the vocabulary index
  for labels and definitions (`read_dmw_term`'s own read for a core term). The tool only
  carries it.
- **Pins.** The Thread's `content_version`, with the library versions it pins; every
  ontology module read carries its exact `reference` and a separate `version` (the bare
  blob ID for an edit's `based_on`), as do the module entries in ontology search, slices
  and term cards. The core keeps its vocabulary version. A library's later version changes nothing for a Thread pinned to an earlier
  one.
- **Bounded.** At most `limit` filled inputs and giving outputs, with their totals. Each
  port keeps its whole list of alternatives, each with its cardinality and facets.
- **Presentation.** The lineage is also the order module B tries for a view, the base's
  last (ADR-0032 D8, Amendment 3); which classes have a view is module B's
  (`datatypes/presentations.py`), and the web app renders the view it is named.
- **Limit.** The core is the server's build. A Thread does not record the core vocabulary
  version it started with, so after a server upgrade a running Thread reads the new core.

### Change sets

An agent reviews a change set, or answers the review of its own, without the review page
(core-skills.md CSK-6, CSK-7; RG campaign finding RGC-5).

- **`read_change_set`** reads any change set of the Thread's project; another project's
  is `resource_not_found`. The header always comes: title, `description` (cut at 2000
  characters, with `description_truncated`), state, base and head, who opened it and when,
  `opened_here` (this Thread opened it), the state history with its reasons, the changed
  items (kind, ID, name, old and new versions, triple counts or changed fields), the
  checks of the head (status, counts by status, each check that did not pass with its
  first finding), the conflict check (counts, the first ten findings), each reviewer's
  newest decision, the open findings of a merge (reviews.md R-3), up to 20 candidate
  duplicates (curation-ui.md CU-6) and the discussion of the review (reviews.md R-7: the
  newest 20 comments, cut at 500 characters, and the issues).
- **Review units** follow in the review page's order (curation-ui.md CU-2): key, kind,
  change, term, the items whose curators decide it, triple counts, up to
  `triples_per_unit` added and removed N-Triples, and the marks on it with their notes and
  whether they still count at the head. Units are added until the next would pass
  `token_budget` after the header; the first always comes, and `next_offset` pages on.
- **Answering a review.** The agent adds commits with `propose_change_set` (`change_set_id`
  and `expected_head`); a change set that is `open` takes them as they are. One that was
  sent back is in review again with the first such commit (content.md, States and
  lifecycle); `resubmit_change_set` resubmits one sent back without a new commit, and
  changes nothing on one that is open again. Both tools take
  only a change set a `propose_change_set` call on this Thread's path opened, the rule
  `propose_change_set` already had; the action is `propose_change`, as for proposing. A
  change set in another state is `illegal_state_transition`.
- **Recorded:** the arguments, the state, head and unit counts; `references_read` names
  the head and base versions.

## What each tool needs from the modules

| Tool | Function | New in M3 |
|---|---|---|
| `read_source_text` | B `corpora.open_document`, `open_segment`, document by key at a version | by key |
| `search_corpus` | B `corpus_search.search([corpus versions], query, segment type, limit)` behind the `CorpusSearch` port: MongoDB Search by default, SQLite FTS5 in light mode (D-16), each index built on first use from the document blobs and reused for unchanged blobs | yes |
| `describe_corpus` | B `describe_corpus_version(corpora, version)` (`content/services/corpus/corpus_descriptions.py`): the listing's document count, then segment types and metadata keys of the first 200 documents | yes |
| `search_ontology_terms`, `read_ontology_slice` | B `ontology.search_terms`, `ontology.slice(content version, IRIs, depth, walk)` over the canonical RDF items (content D-9) and the schema graph (D-15) | yes |
| `select_ontology_slice` | B `term_alignments.trigger_properties(content version)`, then `ontology.select_slice(content version, request, triggers)` (content D-19) | yes |
| `read_competency_questions` | B `project_content.iter_items` in listing order and `open_item` for competency questions, filtered | filter only |
| `search_threads`, `read_thread_entries` | C `search.search_threads`, `threads.read_entries` | in C |
| `propose_change_set` | B `project_change_sets.propose_change_set` and `commit_item_edits`, with `ReplaceItem.expected_version` and a new `PatchRdfItem` edit | the two edit changes |
| `run_checks` | B `project_change_sets.run_checks` | no |
| `search_dmw_vocabulary`, `read_dmw_term` | B `search_dmw_vocabularies`, `read_dmw_term` over `dmw_vocabulary_files` (`content/process/graph/dmw_vocabularies.py`) | registered 2026-10-21 |
| `read_data_type` | B `type_contracts.contract(content version, IRI, limit)` | registered 2026-10-27 (ADR-0032 D9) |
| `read_change_set`, `resubmit_change_set` | B `project_change_sets`, `reviews.review_view`, `review_marks.units_and_marks`, `candidates.list_candidates`, `discussions.discussion_of`, `project_change_sets.resubmit_change_set`; C `tool_support.change_set_opened_here` | registered 2026-10-21 |
| `submit_annotations` | B label list read; C `tool_support.record_step_output`, which validates and anchors | in C |
| `propose_term_candidates` | B `dmw.content.candidates` (curation-ui.md CU-6): candidate proposals for a change set's head, `source: tool_run` or `agent_turn` | registered 2026-10-21 |
| `search_reference_vocabularies`, `read_reference_concept` | B `reference_vocabularies.search` and `concept` over the vocabularies bound by role (`content/services/reference_vocabularies.py`) | registered 2026-10-21 |
| `read_term_cards`, `find_term_usage`, skill and process-item tools | B `ontology`, `process_items`, `process_discovery`; C the turn's skills (processes.md P-6, P-10 to P-12) | after M3 |

## What is recorded

Each call is one `tool_call` entry ([threads.md T-2](threads.md#t-2--entry-kinds)):

| Field | Content |
|---|---|
| `turn_id`, `tool`, `started_at`, `duration_milliseconds` | |
| `arguments` | what the tool's recording rule keeps: queries, references, item IDs, `based_on` versions, counts. Not item content or annotation lists: those are in Git or in the `step_output` entry. |
| `outcome` | `ok`, or the problem code |
| `result_summary` | counts, sizes, `truncated`, the change set ID and head |
| `references_read` | every `VersionRef`, `SegmentRef`, `CollectionVersionRef` and `ThreadEntryRef` the result came from |
| `summary` | for a call that succeeded, the tool's own one-line account in English and German (`en`, `de`): what it did and what came back, filled from the recorded arguments and result summary ([web-app.md WA-4](web-app.md#wa-4--tool-calls-condensed-per-agent-turn)) |

These are the facts provenance needs about what the agent read ([threads.md T-14](threads.md#t-14--facts-for-provenance-fr-data-3)).
Result bodies are not stored: given the exact versions and the tool's version, they can be
produced again. Tool calls are not search-indexed. Local tool calls on the PC are recorded
by the connector in the turn result, not here.

## Errors

- **JSON-RPC errors** are for the protocol only: -32700 parse error, -32600 invalid request
  (including batches), -32601 unknown method, -32602 invalid params (an unknown tool),
  -32603 internal error with the request ID in `data`.
- **Tool errors** are results with `isError: true`, so the agent sees them and can
  correct itself (the spec's intent). `structuredContent` is `{problem: ProblemDetails}`
  (architecture §7) and the text is the same JSON. Arguments that fail the tool's input
  schema are a tool error too, as MCP 2025-11-25 recommends for input validation:
  `request_validation_failed`, whose `detail` names the tool and each wrong argument in
  plain words ("`reference`: Field required") and says to correct them and call again;
  `details.problems` lists `{location, problem}` for each. The Thread records such a call
  like any refused one, with the wrong arguments' paths (`fields`) and no values (NFR-5).
  Codes: `no_active_turn`,
  `tool_not_allowed`, `tool_call_limit_exceeded`, `rate_limited`, `permission_denied`,
  `request_validation_failed`,
  `resource_not_found`, `content_version_conflict`, `rdf_syntax_invalid`,
  `definition_invalid`, `output_invalid`, `content_limit_exceeded`, `internal_error`.
- **HTTP errors** before JSON-RPC: 401 (token), 403 (origin), 400 (protocol version,
  missing `Accept`, batch), 405 (GET, DELETE), 413 (body over `maximum_request_bytes`).
- New codes in the registry: `no_active_turn` (409), `tool_not_allowed` (403),
  `tool_call_limit_exceeded` (429), `rate_limited` (429), `output_invalid` (422).

## Configuration

Section `[threads.mcp_endpoint]`. Connectors are told the URL `public_origin` (from
`[threads.connector_hub]`) followed by `path`.

| Setting | Default | Range |
|---|---|---|
| `path` | `/api/mcp` | under `/api`, which the web server forwards (Q-35) |
| `supported_protocol_versions` | `["2025-11-25", "2025-06-18"]` | MCP versions with structured tool output |
| `allowed_origins` | `[]` | origins allowed when an `Origin` header is sent |
| `server_instructions` | a short text on what DMW's tools are for | ≤ 2000 characters |
| `token_lifetime_minutes` | 720 | 10 to 1440 |
| `maximum_request_bytes` | 4194304 (4 MiB) | ≥ 1 |
| `maximum_tool_calls_per_turn` | 200 | ≥ 1 |
| `calls_per_minute_per_token` | 120 | ≥ 1 |
| `maximum_tool_result_characters` | 100000 | ≥ 1000 |
| `maximum_inline_result_characters` | 20000 | ≥ 1200; a larger result comes in parts, at most half of `maximum_tool_calls_per_turn` of them (Results in parts) |
| `maximum_skill_folder_bytes` | 16777216 (16 MiB) | ≥ 1; a turn's skills as its connector fetches them (threads.md T-3c) |
| `maximum_search_results` | 50 | 1 to 500 |
| `maximum_slice_iris`, `maximum_slice_depth` | 50, 2 | ≥ 1; 0 to 3 |
| `maximum_annotations_per_submission` | 2000 | ≥ 1 |
| `maximum_tool_input_type_bytes` | 4800 | ≥ 2000; below Codex's 5,000-byte compaction (Published schemas) |

New in `[content]`: `search_index_directory` (`data/search-indexes`).

## Quality

- **NFR-6:** tokens are scoped to one agent session of one Thread, expire, are revoked on
  every change of host or state, are stored as digests and never logged. A leaked token
  reaches only that Thread's tools while its turn runs.
- **NFR-10:** every read is paged or truncated, searches are capped, slices are bounded
  by IRIs and depth, request bodies by size; `run_checks` goes through D's limits.
- **NFR-5:** every failure is a JSON-RPC error or a tool result with a problem; nothing is
  answered with an empty success.
- **Security:** the endpoint is reachable from users' PCs, so it is on the same origin
  and TLS as the API. Tools never fetch anything from the network and never run code;
  SPARQL from competency questions runs only inside the check engine (checks.md).

## Testing

Offline, with in-memory modules: token checks (valid, expired, revoked, wrong scope);
`no_active_turn` between turns; `tool_not_allowed` per turn; each tool's input and output
schema and its recorded fields; `based_on` conflicts; annotation anchoring (quote found,
quote missing, second occurrence, wrong label, wrong segment), all or nothing. Protocol:
Origin, version header, 405, batch rejection, `isError` shape. One end-to-end test drives
the endpoint with the MCP TypeScript SDK client, as the connector does.

## Open points

Q-42 (whose rights the agent uses), Q-44 (DMW skills, possibly as MCP prompts or
resources later), Q-50 (cost limits). Proposed 2026-10-20: eight new tools for skills,
process items, term cards and term usage ([processes.md, Provided interface](processes.md#provided-interface)).

## Carry-over

None.

## As built in M3

Code: `server/src/dmw/api/mcp/`. No MCP library: the stateless form needs four JSON-RPC
methods, and a library would bring a session layer DMW does not use.

- A request without `MCP-Protocol-Version` is accepted (`initialize`, and clients that send
  none); a header naming an unsupported version is 400.
- `tools/list` for an isolated session lists the tools of that session's open turn in any
  state, so an agent sees them before the server has stored `turn.accepted`.
- `propose_change_set` takes the HTTP API's edit shape (`operation`: `create`, `replace`,
  `patch_rdf`, `remove`, as in `POST /content/change-sets/{id}/commits`), so one concept
  has one shape. `description` is stored on the change set it opens and returned as
  `change_set.description` by the HTTP API (RGC-18); adding a commit keeps it.
- `read_source_text` resolves a document key through B's `corpora.find_document_by_key`,
  which pages the corpus version's listing by `content.maximum_listed_items`.
- A call is recorded only when the session has an open turn; a call refused with
  `no_active_turn` has no turn to belong to. Refused calls of an open turn are recorded
  with their problem code.
- A result over `maximum_tool_result_characters` is a tool error
  (`content_limit_exceeded`), never a cut-off success. A smaller one over
  `maximum_inline_result_characters` comes in parts (Results in parts).
- `schema/mcp-tools/` is not exported yet; `tools/list` serves every tool's input and
  output schema, and a test holds the endpoint's tools equal to the step catalogue's.


## As built: `run_tool` (W2-6, 2026-10-28)

ADR-0016 and the F84 design pass (D-10, K-04) set the design; built provisionally, awaiting
acceptance where it departs from processes.md P-10.

- **Served here, not by a local facade.** P-10 and E-10 put `run_tool` in the connector's
  local MCP facade. It is a tool of this endpoint instead, gated and recorded like every
  other call; the facade stays later work (E-10), and would forward `run_tool` here.
- **What the turn may run** is frozen with it as `item_tools`: the step's `tools.item_tools`,
  the tools its skills bundle, and the tools the messages it answers give it (a `tool`
  mention, "Add… a tool"). The turn note names them; `run_tool` joins the turn's DMW tools
  when there is one. Any other version is `tool_not_allowed`.
- **The run** is module C's (`threads/services/mcp_calls/tool_runs.py`): prepared by the
  tool turn builder like a tool step (reviewed only, `tool_not_reviewed`; not withdrawn;
  the values checked against the tool's header, `invalid_value` listing each problem), and
  recorded as `tool_turn_requested` with `called_in` naming the agent turn. It runs on the
  Thread's connector as an ordinary tool `turn.start` (consent, journal, limits as for a
  tool step); its outputs and `tool_turn_finished` are recorded as for a tool step.
- **The answer** waits for the run's result at most `run_tool_wait_seconds` (new, default
  50): below the 60-second request timeout MCP clients default to (the TypeScript SDK the
  API-key route uses, Codex's `tool_timeout_sec`). A failed or refused run is a tool error
  with the run's own problem (`tool_consent_required` included, so the agent can say what
  the PC owner has to approve); a run still open then is `tool_timed_out`, and its result
  still arrives in the Thread. A connector that speaks `tool_runs_in_turn/1` runs it in
  its agent turn's slot (`called_in`), so agent turns holding every slot don't starve
  the runs they wait on ([connector-protocol.md](connector-protocol.md#as-built-tool-runs-without-a-step-w2-6-2026-10-28)).
- **The turn note** names each tool's declared inputs and parameters, so the agent can call
  it without reading the tool; a reply that may run a tool requires the `tools` capability.
  Save as Workflow keeps the reply's `item_tools` in the saved step.
- **Recorded:** the tool, the parameters and each input's digest, not input values (the
  run's request entry holds them); the result summary names the run's turn and entries.
- **`tools/list`** of a shared session always lists `run_tool`: agents list tools once per
  session, and a later reply may be given a tool. An isolated session lists its turn's.
- The Security line "tools never run code" stays true of this server: `run_tool` runs code
  only on the host's PC, through the connector's tool runtime.
- **Skills (K-04):** the generated Tools section's call (`{"tool": "<ref>"}`) is a valid
  `run_tool` input; `tests/api/mcp/test_skill_tools_section.py` holds the rendering and the
  input schema together. The rendering is unchanged, so recorded skill digests stay.
