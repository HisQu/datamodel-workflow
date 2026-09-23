# WP3 execution record: provider contract and API adapters

Implemented for review on 2026-09-23. [Workpackage3](../Workpackage3.md) is not fully
accepted: this delivers its first two slices, while coordinated DMW adoption and
live-provider evidence remain open. [ProviderOwnership](ProviderOwnership.md)
defines the GTA/DMW/local-runner split and the later local subscription route.

## Reviewable changes

- [GTA #24](https://github.com/HisQu/GTA/pull/24): Patrick's dynamic model discovery,
  reviewed and corrected at `4a2ee4f`. Fixes scope static metadata by provider,
  preserve unknown tool support, retain future raw model IDs, close SDK clients,
  reuse one KISSKI listing and bound Google metadata concurrency. Offline evidence:
  68 tests and nine subtests. The project marks the breaking explicit-provider API
  as version 0.3.0; it is not a published release claim.
- [GTA #25](https://github.com/HisQu/GTA/pull/25): draft completion implementation on
  `refactor/completion-contract`, based on #24. It is deliberately stacked against
  `DynamicModelSelection`; retarget to `main` after #24 merges. Version 0.4.0a1 is a
  review candidate, not the active DMW runtime dependency.
- DMW `refactor/datamodel-workflow`: ownership/rollout documentation and bounded
  Core/GitHub cleanup. No provider pin or running generation engine was switched.

GitHub blocked the normal #24 merge because its protection requires the latest
push to be approved by somebody other than that pusher. Johannes's account pushed
the reviewed fixes; the same account's approval cannot satisfy that rule. Automatic
merge is disabled. No administrative bypass was used. WP3 work uses the corrected
head in a separate `GTA-refactor` worktree, preserving the original GTA checkout.

## Code ownership and delivered behavior

| Concern | Implementation |
|---|---|
| Strict versioned requests, results, tool calls, nullable usage and identity-bound provider state | [models.py](../../../GTA-refactor/src/gta/completion/models.py) |
| Explicit credentials, one total deadline, typed errors, bounded retries and an explicitly shared per-event-loop provider/model limiter | [service.py](../../../GTA-refactor/src/gta/completion/service.py), [errors.py](../../../GTA-refactor/src/gta/completion/errors.py) |
| Deterministic fixtures without hidden fallback output | [mock.py](../../../GTA-refactor/src/gta/completion/mock.py) |
| Tool rendering/parsing and one correction; no tool execution | [tools.py](../../../GTA-refactor/src/gta/completion/tools.py) |
| Four API adapters, SDK lifecycle and response/error translation | [providers](../../../GTA-refactor/src/gta/completion/providers/__init__.py) |
| One existing model catalogue, now dynamic and bounded | [capabilities.py](../../../GTA-refactor/src/gta/capabilities.py) |
| Independent boundary regressions | [review tests](../../../GTA-refactor/tests/test_completion_review.py) |
| Standalone setup, examples and limitations | [GTA completion guide](../../../GTA-refactor/docs/completion.md) |

OpenAI uses Responses; KISSKI uses its OpenAI-compatible Chat Completions endpoint;
Google Gemini and Anthropic use their official async SDKs. Anthropic is an optional
installation dependency. SDK clients are scoped to a call and closed on completion
or cancellation; provider retries are disabled so GTA owns the retry budget.

The new path does not read `.env` or mutate process credentials. API credentials
are separate from the JSON request. `api`, `local` and `mock` are explicit execution
modes; API adapters reject local mode. The later device/login path does not turn a
subscription credential into a server API key.

OpenAI reasoning output and Gemini thought signatures survive native tool replay
as opaque, identity-bound message data. DMW will store them with the full transcript;
GTA interprets them. This is required replay data, distinct from optional provider
session optimization in WP14. Emulation clears native state and returns the same
tool-call shape, with at most one correction inside the same overall deadline.

## Review and compactness pass

Three GPT-6 Sol agents handled independent PR review, ownership/provider research,
and implementation; the orchestrator reviewed and integrated their work. The
additional pass removed bespoke serialization in favor of strict Pydantic models,
shared JSON/version validators, an unused duplicate capability schema and a
single-consumer adapter superclass. No generic plugin framework, CLI launcher,
connection database or second DMW provider abstraction was introduced.

Adversarial tests exposed and fixed incorrect retry-delay clipping, malformed
adapter responses, boolean wire versions, unusable session leakage, retries after
successful but malformed provider responses, timeout misclassification and partial
usage being presented as a known total. Tests also exercise native state using
actual SDK data types. Source modules remain below 250 lines at this revision;
module boundaries follow protocol/policy responsibilities rather than arbitrary
file-size cuts. Existing legacy clients remain until their actual consumers move.

The DMW cleanup centralizes cached GitHub reads with connect/read timeouts, avoids
last-modified history lookups when the requested commit is already immutable, and
does not fetch Core when a historical view is selected. It adds no replacement
cache: WP4 still owns snapshot resolution and derived caching.

## Verification and remaining gates

Local evidence: 101 GTA tests plus nine subtests, strict mypy across 12 completion
modules, focused Ruff and a consistent lockfile pass. The DMW suite remains at
423 backend tests and 33 frontend tests passing; live local Core/corpus checks pass.
All four [GTA CI jobs](https://github.com/HisQu/GTA/actions/runs/35844250401)
pass at `12f4a24`: Windows/Linux on Python 3.10/3.12. DMW frontend type checking
also passes with TypeScript 5.9.3. No paid/live provider calls or local CLI sessions
were run.

| Acceptance | Current evidence / remaining requirement |
|---|---|
| W3-AC1 | Strict JSON roundtrips, deterministic mock and provider-neutral results pass. A DMW stage consumer has not switched. |
| W3-AC2 | Typed auth/request/context/timeout/rate-limit boundaries and nullable usage tested with fake transports. Live provider evidence and monetary-cost reporting remain unclaimed. |
| W3-AC3 | Concurrent credentials stay isolated; shared limiter and queued/in-flight cancellation tested within one event loop. No cross-process quota coordination is claimed. |
| W3-AC4 | Native SDK-shaped and emulated tool roundtrips pass offline. The provider/model live smoke matrix remains open. |

Before changing DMW's dependency pin:

1. Merge #24 after the required independent GitHub approval, then review #25.
2. Migrate the pinned DMW, OPA and NER consumers together to explicit providers/raw
   model IDs. Their old aliases, removed `SUPPORTED_*` imports and calls without a
   provider remain incompatible. Preserve the original work owned by Patrick/Lotta.
3. Finish explicit-credential model discovery without duplicating the catalogue,
   and verify model-specific token estimation where hard context guarantees are
   needed. The current character heuristic is labelled as approximate.
4. Record live API and tool-mode evidence for selected KISSKI, Google, OpenAI and
   Anthropic models, including configured deadlines and fallback decisions.
5. Land a tested immutable GTA pin and matching lock update in DMW with consumer
   contract tests. Delete legacy retry/patch paths only when their users migrate.

WP14 owns optional resume optimization; WP17 owns encrypted personal connections
and billing policy; WP18 owns restricted local execution/pairing; WP19 owns guided
installation and provider-owned sign-in. API batch modes remain a separate slice.
The existing DMW remote-backend CI credential prerequisite from
[the baseline audit](../workpackage2/BaselineReview-2026-09-23.md#pull-requests-and-remote-ci)
also remains open.
