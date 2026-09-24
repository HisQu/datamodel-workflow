# WP13 inbox integration record

2026-09-24, `refactor/datamodel-workflow`. This is a bounded prototype on the
existing WP9a source/work/thread layout. Patrick retains final interface ownership.
Backend contracts and the current frontend wiring are reviewable; the integrated
rollout and historian acceptance gates in [WP13](../Workpackage13.md) remain open.

## Delivered path

- The existing thread inbox retains persisted messages, source links, annotation
  edit/accept/reject and WP11 modelling generation, correction and owner review.
  Draft and thread revisions remain explicit. Model owner review is displayed as
  separate from publication.
- `POST /api/thread-batches` freezes a bounded request of 1–20 annotation
  documents, exact source `DocumentRef`s, model/prompt/configuration and prepared
  inputs before enqueue. Its manifest is owner/project/branch scoped. Each item
  becomes one ordinary `lane=batch` thread; the existing worker policy caps
  concurrency and shares capacity with interactive jobs. Deterministic child IDs
  make repeated identical starts safe. A pending manifest is reconciled by the
  server worker after an interrupted request. `GET /api/thread-batches?branch=…`
  and `GET /api/thread-batches/{id}` return stored item status, draft references
  and errors after browser reload using projected status fields. The scheduled
  count includes only children with materialized work. A scheduling collision is
  reported per item as `complete_with_errors`; `POST
  /api/thread-batches/{id}/retry-scheduling` retries only missing jobs from the
  frozen manifest without repeating existing provider work. The inbox panel
  retains a partial start identity, offers retry after reload, and links only
  to materialized child threads. Child execution failures remain on their
  existing thread and do not change the manifest scheduling result.
- WP14's continuation preview shows original intent, active corrections, pending
  notes, current draft and carried source/question counts. The inbox offers
  explicit context snapshot and continuation into a new modelling thread. It
  links back to the previous conversation and does not turn unselected notes
  into active instructions.
- Where WP12 publication is configured, a reviewed modelling thread can request
  readiness, enter independent historian ASK/SELECT outcomes and revisions for
  proposed questions and applicable accepted fixtures, and explicitly confirm
  the proposed shape source. Review identifiers are minted on those actions.
  SELECT rows use typed RDF cells; zero rows require an explicit choice.
  Prepare shows named final checks, exact owned source bytes and file hashes.
  Publishing requires an acknowledgement of that exact candidate/head and a
  version. Edited review inputs discard the prepared acknowledgement; a publish
  conflict requires a fresh preparation. An unconfigured publication route shows
  a plain readiness message. No generated answer is silently accepted.

## Verification and practical limits

The Mongo HTTP batch tests cover identical and conflicting start, owner/branch
scope, projected status, reload, interrupted creation before queue enqueue,
independent item failure and retry from frozen work. Concurrent reconciliation
rechecks conflicts through the existing frozen-input authority; manifest
finalization cannot overwrite a concurrent retry's newer scheduling result.
Focused frontend tests cover the shared [ThreadBatchPanel](../../frontend/src/components/threads/ThreadBatchPanel.tsx)
API payloads, batch ID parsing and partial retry after reload,
continuation display, explicit ASK false, typed SELECT rows, reviewed empty
SELECT outcomes on base and accepted fixture, and acknowledgement invalidation.
The focused suites include hidden-tab polling, late branch submission and
continuation response guards.
Frontend production build, Ruff, strict thread mypy and
maintainability scripts pass (the latter still report legacy size/repetition
warnings outside these new components). These are mock or
disposable boundaries: no paid provider, real publication, or staging browser
acceptance is claimed.

Manual staging cases still needed: create and review two same-document threads
independently; start a two-branch batch, close/reload the browser during work and
inspect stored results without a second submission; navigate a failed item and
its next action; correct a two-source modelling thread, preview/copy its
continuation and retain its cited passages; review real CQ, shape and fixture
outcomes, prepare exact publication, change the branch head before publish and
confirm the stale acknowledgement is rejected. Johannes and historians must
approve the delivered interface after Patrick's coordinated staging pass.

## Migration and boundaries

The browser Batch entry now opens the shared inbox panel, which uses the durable
thread-batch API for annotation work. The former browser orchestration and its
three asynchronous e2e routes are retired. The CLI batch runner still uses the
synchronous `/api/workflow/e2e/run` path for ontology/annotation diagnostics;
it has not moved to the annotation-only thread-batch API.
Other legacy route consumers and duplicate polling are still in the WP13/WP15
inventory. This prototype does not claim full Batch Mode B extraction or a
released contract; [WP20](../Workpackage20.md) and [WP21](../Workpackage21.md)
own those gates. Real Core activation and the WP12 staging GitHub test remain
separate. User-owned corpora, source/OCR revisions and external connectors use
the planned WP26–28 source services; their exact revisions must feed the same
frozen thread preparation rather than a second provider engine.
