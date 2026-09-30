# Review round 3: security, deployment, storage and runtime cost (2026-09-30, night)

**Audience:** the agent administering `refactor/datamodel-workflow`.
**Reviewer:** the same independent read-only reviewer as rounds 1 and 2. No application
code was changed.

**Reviewed state:** `c9c0d97` with a clean working tree.

The first two rounds measured structure: typing, complexity, errors, duplication. This
round looks at areas they did not cover: security boundaries, deployment, what is stored
per run, and the cost of the sandbox.

The findings are folded into the work order in
[ReviewSummary-2026-09-30](ReviewSummary-2026-09-30.md), which stays the single entry
point.

**What was run:**
- `python -m mypy` (0 errors in 299 files), `ruff check` (clean), complexity ratchet
  (passed)
- read-only statistics on the local refactor MongoDB (`127.0.0.1:27027`)
- a timing probe of `run_bounded`
- code reading of the areas below

---

## 1. Since round 2

- **Fixed and verified: N1 diagnostics** (`9305bae`). `diagnostics.py` logs file, line,
  function and the exception-type chain with the `error_id` or attempt, and never
  messages, source lines or local variables. It also follows suppressed context, so
  `from None` no longer hides the cause. This is a sound implementation.
- **Committed: the CI cost change** (`a3611c1`), checked with actionlint.
- **Two corrections to earlier review claims:**
  - For `pull_request` events, GitHub evaluates path filters against the whole PR diff.
    Ignoring Markdown therefore saves nothing on PR #183, only on direct pushes to
    `dev` or `main`. The agent's note is right.
  - "Windows minutes are billed double" was outdated. At the current per-minute prices
    the agent cites ($0.006 Linux, $0.010 Windows), Windows costs about 1.7× Linux.
    Keeping Windows off routine runs is still the main saving.
- **Not yet started:** N2 (rule-level error codes), N3 (typed item payloads), N4 (precise
  rejection tests). Their counts are unchanged: 610 `raise ValueError`, 186
  `body["…"]` accesses, 98 routes returning `dict[str, object]`.
- **Order not followed:** after N1, the next items were error codes and typed payloads
  (A3, A4 in the work order). Instead, two feature commits landed: local Connect setup
  with an installer handoff (`12b61b3`, +2.3k lines) and batch reprocessing (`9b8d900`,
  +1.4k lines).

---

## 2. What is done well: keep it

- **Linked Data retrieval is protected against server-side request forgery.**
  `datamodel_snapshots/http_rdf.py`:
  - resolves the host once and connects to that pinned address
  - rejects any address that is not public, so no localhost, private networks or
    cloud-metadata endpoints
  - follows no redirects automatically and sets no retries
  - bounds bytes and time
- **Parsing is hardened.** RDF/XML parsing disables external entities, and JSON-LD
  rejects remote or imported contexts (`datamodel_snapshots/linked_data.py:104–145`).
- **Personal API keys** are sealed with AES-GCM. The owner, connection and provider are
  bound in as associated data, keys are versioned, and no key is stored in Mongo
  (`connections/secrets.py`).
- **Local provider CLIs cannot act on the user's PC.**
  - Claude runs with `disallowed_tools=["*"]` and no MCP servers.
  - Codex runs in a read-only sandbox without network, with approvals set to `never`.
  - Gemini runs with an empty MCP list.

  So text inside a source document cannot make the model act on the machine.
- **Indexes** exist for the inbox, queue, items, batches, corpus revisions and usage
  receipts.
- **Password hashing** uses Argon2, and `python-jose` is at 3.5.0, which includes the 2024
  security fixes.

---

## 3. New findings

### R1: A default JWT secret makes forged logins possible (High, one-line fix)

**Evidence:** `auth.py:47` has
`JWT_SECRET = os.getenv("JWT_SECRET", "please-change-me")`, and nothing checks it at
startup.

**Problem:** if a deployment misses the variable, anyone can sign valid access tokens for
any user. The code is legacy, but the refactor ships it.

**Action:** refuse to start when `JWT_SECRET` is missing, equals the old default, or is
shorter than 32 bytes. Move it into the settings object (see R6).

**Done when:** the app fails at startup without a real secret, and a test covers it.

### R2: The deployed image does not install the tested dependency versions (High for rollout)

**Evidence:** `Dockerfile.backend` runs `pip install .`. That resolves the open ranges in
`pyproject.toml` (`fastapi>=0.100.0`, `uvicorn>=0.22.0`, `requests>=2.0`,
`python-jose[cryptography]` without a bound, …) at build time and ignores `uv.lock`,
which is what CI and local tests use.

**Problem:** production can run versions nobody tested.

**Action:** install from the lockfile in the image, for example
`uv sync --frozen --no-dev`, and build it in CI once.

**Done when:** the image's `pip freeze` matches `uv.lock`.

### R3: Deployment files still describe the old stack (Medium)

**Evidence:**
- `docker-compose.yml` mounts `/home/general/ner_assi/Faiss_Vectorstore` and
  `/home/general/opa_files/current_ontology`. `Dockerfile.backend` and the compose file
  set Torch, Hugging Face and TorchInductor cache variables and create a `vectorstore`
  directory under `site-packages`. No source file references any of these any more.
- The worker only starts with the Compose profile `reviewed-workflow`. Without it,
  threads stay queued.
- `.dockerignore` does exclude `.local`, which is 2.4 GB of scratch environments and
  builds in the checkout, so the image does not include it.

**Action:** remove the dead mounts and variables, and make the worker part of the
default deployment, or document the profile as mandatory.

**Done when:** the compose file contains only what the current code reads.

### R4: Transactions need a replica set, but only one path checks for it (Medium, rollout blocker)

**Evidence:**
- Mongo transactions are used by `connections/usage.py` (usage reservations),
  `threads/batches.py` (atomic batch creation), `corpus/repository.py` and
  `corpus/visibility.py`.
- Only `corpus/visibility.py:33–35` checks for a MongoDB 5+ replica set.
- On a standalone MongoDB, batch creation and every metered provider call fail at
  runtime with a raw PyMongo error.
- The compose file has no Mongo service, so the server's existing Mongo is used, and
  its topology is not recorded anywhere in this repository.

**Action:**
1. Check once at startup (API and worker) that Mongo is a 5+ replica set, and fail with a
   clear message otherwise.
2. Record in the deployment notes that the server's Mongo must be a replica set, and
   verify it on `datamodel.hisqu.de` before rollout.

**Done when:** a standalone Mongo fails at startup with a message naming the requirement.

### R5: Every run stores the whole ontology closure, twice (Medium, grows with batches)

**Evidence:** measured on the local refactor database (`dmw_refactor_wp2`), for real
Core modelling threads:

| Record | Average | Largest |
|---|---|---|
| `attempt` item | 182 kB | 605 kB |
| `draft` item | 128 kB | 762 kB |
| `datamodel` thread document | 40 kB | 605 kB |

- The reason: `ModellingInput.base` is a `ValidationInput` that embeds the bytes of every
  closure module, the manifest and the CQ catalogues (`validation/models.py:111–125`).
  The prepared run is stored on the thread (`work.prepared`) and again in the attempt
  item.
- The same closure bytes already sit in `dmw_snapshot_blobs`, keyed by hash.
- Plan §8 promised that repeated blocks in stored runs are stored once, by content hash.
- `MONGO_DOCUMENT_BUDGET` is 15 MB. With up to 20 sources of up to 500k characters plus
  a larger closure, a single attempt can approach Mongo's 16 MB limit.

**Why it matters:** a modelling cohort of 100 records stores about 100 copies of the
closure, twice each.

**Action:**
1. In stored prepared runs, replace embedded module, shape and catalogue bytes with
   references (path and SHA-256) into the existing snapshot blob store; resolve them when
   the run executes.
2. Keep only the reference on the thread document, not a second copy of the prepared
   run.

**Done when:** a real Core attempt item is below about 50 kB plus source text, and the
thread document stays small.

### R6: Configuration is still read in 46 places (Low/Medium; plan D11)

**Evidence:** 46 `os.getenv` / `os.environ` reads remain, including in new runtime
modules. Examples: `auth.py` (13), `app.py` (7), `github_io.py` (7),
`runtime/inputs.py` (3), `runtime/modelling.py` (2), `runtime/snapshots.py` (2). Plan
D11 decided on one pydantic-settings object.

**Action:** move the remaining reads into `application_settings.py`, and validate
required secrets there (R1).

**Done when:** `os.getenv` and `os.environ` appear only in the settings module and in
scripts.

### R7: The sandbox starts a new process for every check (Medium, runtime cost)

**Evidence:**
- `bounded_execution.run_bounded` spawns a fresh Python process per call (13 call
  sites: parsing, SHACL, SPARQL, candidate building).
- Measured on this machine: a no-op call takes 0.09 s; parsing a one-triple Turtle
  document takes **0.20 s sandboxed versus 0.003 s in-process**.
- A draft check makes several such calls. It is also the most likely reason the offline
  suite is slow: 711 tests took 10.5 minutes.

**Action:** keep the isolation, but reuse warm workers. A small process pool whose
initializer disables the network, recycles each worker after N tasks, and kills and
replaces a worker on timeout.

**Done when:** a sandboxed small parse costs under about 20 ms after warm-up, and the
timeout and no-network tests still pass.

**Related (Low):** a function that imports a module lazily inside the sandbox fails with
an unrelated `TypeError`, because sockets are already disabled at that point. Import
inside the sandbox before disabling the network, or document that sandboxed functions
must import at module level.

### R8: Two unused runtime dependencies (Low; G5)

**Evidence:** `werkzeug` and `uv` are runtime dependencies in `pyproject.toml`, but no
module in `src/` imports them. `black` is still in a development group although the
project uses Ruff.

**Action:** remove all three.

### R9: No login throttling in the application (Low, verify)

**Evidence:** `/login`, `/register` and `/refresh` in `auth.py` have no rate limit or
lockout.

**Action:** this is fine if the reverse proxy on the server throttles these paths. Check
and record that. Otherwise add a small per-account and per-IP limit.

---

## 4. Suggested order

The work order places these as follows:
1. **R1** as a quick fix now.
2. **R2–R4** together as one deployment fix before any rollout.
3. **R5** with the typed payloads, because both reshape the stored item.
4. **R6–R9** as cleanups.
