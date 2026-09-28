# WP3 execution record: completion and coordinated provider selection

Engineering implementation and coordinated dependency adoption are delivered for
review on 2026-09-23. Full live-provider acceptance remains conditional: selected
KISSKI text and emulated tools pass; OpenAI completion was rate-limited, Gemini
rejected the configured key, and Anthropic has no local credential.

[Workpackage3](../Workpackage3.md) defines acceptance,
[ProviderOwnership](ProviderOwnership.md) defines the GTA/DMW/runner split, and
[LocalTesting](LocalTesting.md) gives the independent local acceptance procedure.

## Reviewable dependency graph

| Repository | Change and exact pinned commit |
|---|---|
| [GTA #24](https://github.com/HisQu/GTA/pull/24) | Patrick's corrected dynamic discovery: `4a2ee4f97f675c1cd87de3fd7f7937d94baf57dc`. |
| [GTA #25](https://github.com/HisQu/GTA/pull/25) | Completion and explicit-key catalogue: `e20de8e7d20c98b15b4790cd1a5a9c6caa66a002`, stacked on #24. |
| [OPA #78](https://github.com/HisQu/OPA/pull/78) | Explicit provider propagation and metadata cleanup: `fcfe18992e39e6ee13edd57e4ef3f579c437e2a0`. |
| [NER #70](https://github.com/HisQu/NER/pull/70) | Explicit provider propagation through generation and CLI: `ea049def872c2566c45dff5d214d29ee60fe04b0`. |
| [DMW #183](https://github.com/HisQu/datamodel-workflow/pull/183) | Matching [project pins](../../pyproject.toml), [runtime lock](../../uv.lock), [offline requirements](../../tests/requirements.txt) and existing UI/API integration. |

At this WP3 checkpoint, backend consumers pinned the same GTA commit. Frozen installations were tested without
editable siblings or PYTHONPATH overrides. Original checkouts remain preserved.
GTA #24 still requires approval by somebody other than its latest pusher; no branch
protection bypass was used. This is feature-branch integration, not a production
release claim.

The personal runner now pins GTA `926e339627e50ef53ccbd5d6f58e2a36c6d352c5`
for its read-only Codex account/model probe. The backend retains `e20de8e7` because
the pinned NER package requires that exact GTA source. D6 removes the legacy NER
dependency; backend and runner pins can be unified after that replacement is tested.

## Code ownership and delivered behavior

| Concern | Implementation |
|---|---|
| Versioned requests/results, nullable usage, identity-bound replay state | [GTA models](../../../GTA-refactor/src/gta/completion/models.py) |
| Explicit credentials, total deadline, bounded retries and per-loop limiter | [service](../../../GTA-refactor/src/gta/completion/service.py), [errors](../../../GTA-refactor/src/gta/completion/errors.py) |
| Deterministic fixtures, tool normalization and one emulation correction | [mock](../../../GTA-refactor/src/gta/completion/mock.py), [tools](../../../GTA-refactor/src/gta/completion/tools.py) |
| OpenAI Responses, KISSKI Chat Completions, Gemini and optional Anthropic SDKs | [providers](../../../GTA-refactor/src/gta/completion/providers/__init__.py) |
| Single provider-scoped catalogue, explicit-key discovery, no-I/O static metadata | [capabilities](../../../GTA-refactor/src/gta/capabilities.py) |
| Application selection and unknown-capacity policy | [catalogue](../../src/datamodel_workflow/model_catalog.py), [selection](../../src/datamodel_workflow/model_selection.py), [context policy](../../src/datamodel_workflow/ontology_helpers.py) |
| Provider/model identity through existing controls and single/batch requests | [hook](../../frontend/src/hooks/useModelCatalog.ts), [schemas](../../src/datamodel_workflow/api_models.py), [browser annotation batch](../../frontend/src/components/threads/ThreadBatchPanel.tsx) |
| Provider-aware prompt identity and retained generation workers | [preview](../../src/datamodel_workflow/services/ontology_preview.py), [workers](../../src/datamodel_workflow/background_workers.py) |
| Retained local catalogue/Core/E2E diagnostics and bounded provider checks | [local verifier](../../scripts/verify_wp3_local.py), [provider verifier](../../scripts/verify_wp3_providers.py) |

The catalogue preserves raw IDs, including future IDs and identical IDs at different
providers. Missing defaults fall back to test mode, never an arbitrary billable
model. Discovery errors leave other providers usable. Listing establishes account
visibility, not text-generation eligibility or native-tool support for every model.

Browser acceptance exposed a missing requirement from the
[GTA #24 review](https://github.com/HisQu/GTA/pull/24#issuecomment-5694656208):
specialist models were leaking into generation pickers. GTA now owns one opt-in
[text-generation filter](../../../GTA-refactor/src/gta/model_filter.py), used by
both DMW generation catalogues and request validation. Raw discovery stays intact;
the filter excludes known incompatible families and uses Google's listed generation
actions when available, while retaining future IDs and ordinary reasoning models.
The regression tests exercise SDK-shaped inventory through DMW's actual catalogue
builder, including filtered defaults and shared IDs across providers. There is no
frontend name filter or duplicate DMW model taxonomy.

The new completion path takes credentials separately from serialized requests and
never changes process credentials. Full transcripts preserve provider-native replay
data. Emulation clears native state. API adapters reject local mode; WP18/19 still
own subscription linking.

DMW's OPA/NER generation workflows retain their current Assistant facade. WP3
migrates their provider selection and dependency compatibility; WP8 introduces the
new stage consumer. Legacy process workers, retries and the Mongo logging patch
remain until their callers move in WP8/9/15. They do not wrap the new completion
service, so this change does not nest its transport retries.

## Review and compactness

GPT-6 Sol agents worked in separate GTA, OPA/NER, frontend/acceptance and WP4 lanes;
the orchestrator reviewed contracts, dependency integration and live behavior.
Changes remove DMW's duplicate capability table and alias filtering, and OPA's
import-time catalogue loading, duplicate cache, alias inference and async-to-sync
thread bridge. Shared SDK cleanup and validators have real consumers. No provider
plugin framework, runner process or connection database was introduced.

Regression review covered wrong-provider routing, unknown context limits, preview
cache collisions, synthetic batch dispatch, constructor failures and cleanup.
Cleanup cannot mask a primary error or trigger another billable call after success.
The real HTTP check exposed Pydantic ValueError context in the application's error
handler; it now uses FastAPI's JSON encoder to preserve the expected 422 response.
Actual Mongo writes also exposed typed header entities in the batch acceptance
path; those writes now use the standard encoder, with a real BSON regression test.
Synthetic annotation generation uses supplied source text rather than one hardcoded
document ID, so the copied local record supports meaningful edit/accept testing.

## Verification and remaining gates

- GTA: 140 tests and 19 subtests; strict types across 14 modules; Ruff. All four
  CI jobs pass at `e20de8e` (Windows/Linux, Python 3.10/3.12).
- OPA: 105 tests. NER: 13 tests, one intentional live skip. Both ran against frozen
  installations of the exact GTA pin.
- DMW: 513 backend tests and 38 frontend tests, TypeScript 5.9.3, focused lint/types,
  and actual local Core/corpus plus generation/edit/accept/batch checks pass.
  Details are recorded in [LocalTesting](LocalTesting.md).
- Catalogue correction: actual local HTTP checks hide the 56 specialist OpenAI
  entries while preserving ordinary reasoning models and Test mode. A direct
  embedding-model request returns 422 before a Mongo placeholder exists. Repeated
  local Core and synthetic workflow checks pass on the updated frozen dependency
  graph; no paid generation was needed for this regression check.
- KISSKI `qwen3-30b-a3b-instruct-2507`: real text and emulated tool request/result
  roundtrip passed, with one transport attempt and a 60-second bound.
- KISSKI `meta-llama-3.1-8b-instruct` answered the arithmetic directly instead of
  requesting a tool; its tool check failed. This is not a certified tool model.
- OpenAI `gpt-4.1-nano`: discovery succeeded; completion returned a rate-limit
  error. After Johannes updated credentials, Google's generation catalogue returned 30 models
  (59 in its general inventory) and Anthropic discovery returned 12. Their real completion checks remain pending.
  No native live roundtrip is claimed. Sanitized timestamped reports, installed
  GTA commit and usage are under ignored `.local/wp3/provider-check-*.json`.

| Acceptance | Evidence / remaining requirement |
|---|---|
| W3-AC1 | Strict wire roundtrips, deterministic mock and neutral results pass. Stage consumption remains WP8. |
| W3-AC2 | Typed failures/cancellation, explicit credentials and nullable usage pass offline. Live failures remain classified; monetary cost is not invented. |
| W3-AC3 | Credentials and limiter/cancellation tested in one event loop. No cross-process quota guarantee. |
| W3-AC4 | Native SDK-shaped and emulated roundtrips pass offline; selected KISSKI emulation passes live. Native live and remaining credential/quota gates remain open. |

Google display labels now omit the leading `models/` in the shared catalogue;
`input_name` and `provider_model_id` preserve the exact provider identifier. No
frontend model-name rewriting or second routing convention was introduced.

Johannes still reviews the UI as operator and historian. Synthetic results prove
routing and persistence, not historical quality. The [WP4 first slice](../workpackage4/README.md)
is independently reviewable. The [parallel execution map](../ParallelImplementation.md)
keeps storage and validation behind the contracts they actually consume.

DMW's existing remote backend CI also requires approved access to private Git
dependencies; see the [baseline audit](../workpackage2/BaselineReview-2026-09-23.md#pull-requests-and-remote-ci).
