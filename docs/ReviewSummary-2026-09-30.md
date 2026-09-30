# Review summary and work order (2026-09-30, updated after round 3)

**Audience:** the agent administering `refactor/datamodel-workflow`.
**From:** Johannes, based on three independent read-only reviews and his decisions on
them.

This page is the single entry point. It states what is closed, what is open, in which
order to work, and how the result will be checked. The detailed reviews are the evidence
behind it:
- [Round 1](ReviewFeedback-2026-09-30.md): findings S1–S6, Q1–Q13, P1–P5
- [Round 2](ReviewFollowUp-2026-09-30.md): verification of the fixes, findings N1–N10
- [Round 3](ReviewRound3-2026-09-30.md): security, deployment, storage and runtime cost,
  findings R1–R9

Where this page and the reviews differ, this page wins: it includes Johannes's decisions
(section 2).

**State reviewed:** `c9c0d97`, working tree clean.

**Renumbered after round 3.** Old A2 (diagnostics) is closed. The mapping from old to
new work-order numbers:

| Old | A1 | A3 | A4 | A5 | A6 | A7 | A8 | A9 |
|---|---|---|---|---|---|---|---|---|
| **New** | A1 | A3 | A4 | A6 | A7 | A8 | A9 | A10 |

New items: A2 (JWT secret) and A5 (deployment readiness).

Map all work onto the existing deliveries D1–D7 in
[RefactorCompletionPlan](RefactorCompletionPlan.md). Do not open new workpackages. If
you decide not to do an item, write the reason into the completion plan.

---

## 1. Where the project stands

- **The architecture is right.** One engine loop serves annotation, modelling and
  extraction. GTA owns provider access. Threads, snapshots, the CQ/SHACL checker,
  atomic publishing and deterministic provenance follow the plan.
- **Code quality improved substantially,** and the improvements were confirmed by
  independent measurement.
- **Security boundaries are carefully built:**
  - outbound fetches reach only public addresses and follow no redirects automatically
  - RDF/XML and JSON-LD cannot pull in external content
  - personal keys are encrypted with the owner bound into the ciphertext
  - local CLIs run without tools
- **The weak points are a legacy default secret and the deployment files** (A2, A5).
- **Output quality and token cost are not measured yet.** Johannes will test this
  himself once the implementation is finished.
- **Cloud CI is not running,** because the organisation's Actions minutes are used up.

---

## 2. Johannes's decisions

| # | Topic | Decision |
|---|---|---|
| 1 | Order of work | **Finish the implementation first.** Real-model testing comes afterwards and is done manually by Johannes. No paid or subscription calls by the agent until he says so. |
| 2 | Frontend | **The thread and Pipelines UI is a placeholder.** Johannes will rework it completely. It does not need to be good. **The backend contract is what matters.** |
| 3 | Merge and review | **One increment.** The refactor is a whole rewrite; Johannes and Patrick review it when it is done. No reviewers are needed now, and the upstream pins stay on their branches until then. |
| 4 | Provenance vocabulary | **Lotta owns the FCO mapping.** Her branch is integrated and current. The mapping is adjusted to newer FCO versions when the rest of DMW is done. |
| 5 | Old test data in the local database | **Drop it.** It is deprecated; no export needed. See A8. |
| 6 | Server database | Johannes runs his own MongoDB on the server. Checked on 2026-09-30: it is a replica set (`rs0`, MongoDB 8, primary), so transactions work there. |

What follows from these decisions:
- Finish D2–D6 against their existing contracts, and add nothing beyond them.
- Do not spend effort polishing the frontend. Keep only what is needed to exercise the
  backend.
- The backend contract is the deliverable, so typed responses, error codes and stored
  formats (A3, A4) come before further features.

---

## 3. Closed: verified, do not rework

| Item | What was verified |
|---|---|
| Q7 quality gates | One `ruff check` and one `mypy` in CI, configured in `pyproject.toml`. 0 strict type errors in 299 files. |
| Q6 complexity | Functions above McCabe 15: 40 → 12, all router factories checked per endpoint by `scripts/check_complexity.py`. |
| Q8 prompt text | No model-facing prose in `src/`. Feedback and finish messages are in the prompt sets. |
| Q9 provider rules | DMW reads GTA capabilities; no branching on provider names. |
| Q10 limits | One `RunLimits` model in `generation/limits.py`. |
| P1 provenance source | New attempts freeze `ResolvedModellingWorkflow`; the projector reads recorded facts and is versioned. |
| P3 provenance coverage | One shared core for modelling, annotation, extraction, CQ decisions, corrections and imports. |
| P4 prompt templates | Shared blocks pinned by source and hash. |
| P5 reuse resolvers | CQ and saved-stage reuse share one selector; the separate public-example path has a documented reason. |
| Q13 documentation | One status page; evidence logs archived. |
| Q11 legacy modules | `routes/ontology.py` split; retained modules pass strict typing. |
| S6 frontend review | Not needed: the UI is a placeholder (decision 2). |
| N1 diagnostics | `diagnostics.py` logs frames and exception types with the error or attempt id, and no messages or values (`9305bae`). |
| CI cost change | Committed as `a3611c1` and checked with actionlint. |

**Corrections to earlier review claims:**
- For pull requests, GitHub applies path filters to the whole PR diff. Ignoring Markdown
  therefore saves nothing on PR #183, only on direct pushes to `dev` or `main`.
- Windows minutes cost about 1.7× Linux at current prices, not double. Keeping Windows
  off routine runs is still the main saving.

---

## 4. Open work, in this order

Follow the order. Do not start new D2–D6 capabilities (A6) before A2–A5 are done. After
round 2, two feature commits (`12b61b3`, `9b8d900`) landed ahead of A3 and A4.

### A1. Cloud CI (code done; waiting on the monthly quota)

- **Done:** the workflow runs Linux only on routine events, cancels superseded PR runs,
  and runs Windows on manual dispatch and on `main`.
- **Remaining:**
  1. When jobs start again, get all jobs green on the current head.
  2. Before the final merge to `main`, start the workflow manually once to get the
     Windows result.
  3. Push once per finished change.
  4. Start `connect-release.yml` (Windows and macOS) only when a package is actually
     needed; macOS minutes are the most expensive.
- **Done when:** the latest run on the branch head is green.

### A2. Refuse to start with a default JWT secret (R1; quick fix, do first)

`auth.py:47` falls back to `"please-change-me"`. A deployment that misses the variable
lets anyone sign valid access tokens for any user.

- **Action:** fail at startup when `JWT_SECRET` is missing, equals the old default, or is
  shorter than 32 bytes. Read it through the settings object.
- **Done when:** the app refuses to start without a real secret, and a test covers it.

### A3. Rule-level error codes (N2), then precise rejection tests (N4)

There are 610 `raise ValueError`, 430 of them outside validators. `InvalidRequest` and
`ValueError` are mixed for the same kind of rule (`generation/modelling.py:134–157`
versus `200–240`; `generation/execution.py:240` versus `242`).
`generation/modelling.py:149–150` re-wraps any `ValueError` as `InvalidRequest`. There
are three error codes in total, and the messages are English only.

- **Action:**
  1. Give each rejection rule a stable code, carried by `InvalidRequest`. The codes are
     part of the backend contract; a future frontend translates by code.
  2. Classify the remaining raises in `generation/`, `validation/` and `extraction/`:
     caller mistake → `InvalidRequest`, broken invariant → `IntegrityViolation`.
     `ValueError` stays inside pydantic validators and parsers.
  3. Remove the blanket re-wrap.
  4. In the tests, assert the rule code. Today 458 of 828 `pytest.raises` checks assert
     only the exception type.
- **Done when:** no `except ValueError` re-wrap remains, and a rejection test fails if a
  different rule rejects first.

### A4. Typed stored items and responses; store the closure by reference (N3, R5)

Both change the shape of what is stored, so do them together.

- **Typed payloads:** `ThreadItemRecord.body` is `dict[str, Any]`; only 3 of 15 item
  kinds are validated. There are 186 `body["…"]` accesses, mostly in provenance and reuse,
  and 98 routes return `dict[str, object]`. Add one pydantic body model per item kind
  (discriminated on `type`), validated at the repository boundary, and typed response
  models for item and preview routes. Then delete the hand-written payload interfaces in
  `frontend/src/threads/types.ts` that the schema replaces.
- **Storage:** measured locally, a real Core `attempt` item is up to 605 kB, a `draft`
  up to 762 kB, and the thread document up to 605 kB. The reason is that
  `ModellingInput.base` embeds every closure module, the manifest and the CQ catalogues,
  and the prepared run is stored both on the thread and in the attempt item. Store
  references (path and SHA-256) into the existing `dmw_snapshot_blobs` instead, resolve
  them when the run executes, and keep only a reference on the thread document. Plan §8
  asked for exactly this.
- **Done when:**
  - `body[` appears only in repository and codec modules
  - every route has a typed response model
  - a real Core attempt item is below about 50 kB plus its source text

### A5. Deployment readiness (R2, R3, R4, R9)

Required before any rollout; small once done together.

- **Pinned install:** `Dockerfile.backend` runs `pip install .`, which ignores `uv.lock`
  and resolves open ranges such as `fastapi>=0.100.0` at build time. Install from the
  lockfile instead (`uv sync --frozen --no-dev`).
- **Stale files:** remove the NER Faiss and OPA mounts, the Torch, Hugging Face and
  TorchInductor variables, and the `vectorstore` directory from `docker-compose.yml` and
  `Dockerfile.backend`. No source file reads them.
- **Worker:** make it part of the default deployment, or document the
  `reviewed-workflow` profile as mandatory. Without it, threads stay queued.
- **Replica set:** Johannes's server MongoDB is already a replica set (`rs0`, MongoDB 8),
  so this is not a rollout blocker. Transactions are used by usage metering, batches and
  the corpus, but only `corpus/visibility.py` checks the topology. Still add one startup
  check (API and worker) for a MongoDB 5+ replica set with a clear message, so a
  misconfigured installation fails early. Record the requirement in the deployment
  notes.
- **Login throttling:** `/login`, `/register` and `/refresh` have no rate limit. The
  current server is a test setup, so this is not urgent. Record in the deployment notes
  that production needs throttling either in the reverse proxy or in the app.
- **Done when:**
  - the image's installed packages match `uv.lock`
  - the compose file contains only what the code reads
  - a standalone Mongo fails at startup with a clear message

### A6. Finish D2–D6 against their existing contracts

Use [RefactorCompletionPlan](RefactorCompletionPlan.md) for what remains.
- Implement the general contract once; no further narrow variants.
- Nothing beyond the existing D2–D6 contracts. New ideas go into the completion plan as
  proposals for Johannes, not into code.
- D7 (visual pipeline editor) waits for Johannes's frontend rework.

### A7. Keep the branch reviewable for the final review (S3, S4, N7)

Review happens once, at the end, by Johannes and Patrick.
- **Commits:** one logical change per commit, with net lines in the PR text and a note
  of what was deleted.
- **Pins:** GTA #25, Embedding #25, MongoDBAPI #15 and Ontology-Development #69 stay on
  their branches for now. Keep them reviewable, and keep `pyproject.toml`, `uv.lock` and
  the status page naming the same commit. At the end they merge first, then DMW re-pins
  to default-branch commits.
- **Done when:** the PR text lists the dependency PRs in merge order and the review path
  is current.

### A8. Remove the old-format test data and the code that reads it (N5; approved)

This is test data in the **local MongoDB**, not Git history. It is served by
`threads/history.py`, `ResolvedPromptSet` versions 1 and 2, the archived example fields,
and the `legacy` flag and schema version 1 in `extraction/candidate.py`. No deployment
and no other user has data in those formats.

**Johannes approved dropping it** (decision 5). No export is needed, including for the
KISSKI run on RG `10100081`.

- **Action:**
  1. Delete the old-format read path and its tests, so only the current format remains.
  2. Reset the local refactor databases (`dmw_refactor_wp2`, `dmw_research_trial`) and
     recreate the fixtures with the current seed scripts. Do not touch the server
     database or the original `datamodel-workflow` checkout.
  3. Check that the local app at `http://127.0.0.1:3012/app` starts and the scripted
     walkthrough still passes.
- **Done when:** `threads/history.py` and every schema-version-1 or `legacy` branch in
  `generation/`, `threads/` and `extraction/` are gone, and the local walkthrough passes
  on freshly seeded data.

This can run any time; it touches different code from A3 and A4.

### A9. Cleanups (N8–N10, rest of Q5, R6–R8)

- **Warm sandbox workers (R7):** `run_bounded` starts a fresh process for every call.
  A small parse costs 0.20 s sandboxed against 0.003 s in-process, and this is the likely
  cause of the slow test suite. Keep the isolation with a small warm pool: the
  initializer disables the network, workers are recycled after N tasks, and a worker
  that times out is killed and replaced. Also make lazy imports inside the sandbox fail
  clearly, or forbid them.
- **Settings (R6):** 46 `os.getenv` / `os.environ` reads remain, e.g. `auth.py` (13),
  `app.py` (7), `github_io.py` (7), plus several in `runtime/`. Move them into
  `application_settings.py`, as plan D11 decided.
- **Dependencies (R8):** remove `werkzeug` and `uv` from the runtime dependencies (no
  module imports them) and `black` from the development group.
- **Formatting (N8):** adopt `ruff format` in one mechanical commit and add it to CI;
  enable `B`, `UP`, `SIM` and `RUF` (ignore `B008`).
- **Parameters (N9, Q5):** replace long parameter lists with small frozen parameter
  objects (42 functions take nine or more), and group `ModellingInput`'s ~50 fields into
  sub-models.
- **Private names (N10):** rename shared private helpers (`_digest`, `_now`,
  `_require_sections`, …) to public ones.

### A10. Prepare Johannes's manual testing (S1)

Do this last. The agent does not run real-model calls itself.

- **Action:** make the evaluation ready to run by hand:
  - a short guide: which records, which recipe, which buttons or CLI commands
  - `scripts/evaluate_generation.py` and `scripts/benchmark_context.py` working against
    the pinned Core, for full and for ranked context
  - a results template: input, output and cached tokens; unknown IRIs; reinvented terms;
    SHACL results; CQ outcomes
- **Done when:** Johannes can run about 10 RG records from the guide without help and
  fill in the template.

### Deferred

- **P2 provenance namespace and FCO mapping:** Lotta, after the rest of DMW is done.
  Until then the plain PROV-O projection with `urn:dmw:…` identifiers stays, and nothing
  is exported publicly.

---

## 5. Working rules

1. Follow the order in section 4. Nothing beyond the existing D2–D6 contracts.
2. No real-model calls by the agent.
3. No frontend polish; the backend contract is the deliverable.
4. One logical change per commit, with net lines in the PR text. Push once per finished
   change.
5. An item on this page is closed only after independent re-checking (section 7), not by
   ticking it in the status page.
6. Human decisions are never replaced by fixtures. Keep listing them as open.

---

## 6. Still needed from Johannes

| # | What | Needed for |
|---|---|---|
| 1 | Only if CI is needed before the quota resets: raise the Actions spending limit | A1 |

**Before a production deployment (Johannes, not agent work).** The current setup is for
testing only, so none of this blocks the refactor:
- **Database network access:** the test server's MongoDB (port 27027) is reachable from
  the public internet. It requires a login, but the connection has no TLS. For
  production, limit the port in the firewall to known addresses (or use an SSH tunnel or
  VPN), and enable TLS.
- **Read-only corpus account:** DMW should read the original corpus through a dedicated
  read-only database account (noted in round 1).
- **Login throttling:** decide whether the production reverse proxy limits login
  attempts. If not, the app needs a small per-account and per-IP limit (A5).

---

## 7. How this will be re-checked

The next review runs these and compares against today's values:

| Check | Today | Target |
|---|---|---|
| Latest GitHub Actions run on the head | not started (minutes used up) | green |
| `python -m mypy`, `ruff check src tests scripts`, `scripts/check_complexity.py` | pass | pass |
| Start without `JWT_SECRET` | starts with the default | refuses to start |
| `raise ValueError` outside validators and parsers | 430 | rare and deliberate |
| Distinct error codes | 3 | one per rejection rule |
| `pytest.raises` asserting only the type | 458 of 828 | rejection tests assert the code |
| `body["…"]` accesses outside repository and codecs | 186 | 0 |
| Routes returning `dict[str, object]` | 98 | 0 |
| Largest real Core `attempt` item | 605 kB | about 50 kB plus source text |
| Image installs from `uv.lock` | no | yes |
| Legacy mounts and Torch/HF variables in deployment files | present | removed |
| Startup check for a MongoDB replica set | corpus only | API and worker |
| Sandboxed small parse, after warm-up | 0.20 s | under about 20 ms |
| `os.getenv` / `os.environ` outside settings | 46 | 0 |
| Old-format read path (`threads/history.py`, schema v1, `legacy` flags) | present | deleted |
| Local walkthrough on freshly seeded data | – | passes |
| `ruff format --check src` | 219 files differ | clean |
| Manual test guide and results template | none | ready for Johannes |
