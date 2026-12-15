# `just sandbox`: walks on disposable DMW stacks, as fleet jobs

A walk drives the web app headless as the fictional people of a seeded DMW and returns its
screenshots, logs and verdict. It runs as a fleet job on a host the fleet picks, never on the PC
that asks; the job brings up its own stack, restores a prepared seed, walks, and removes the
stack on every exit.

## Use

A screenshot action may add `"clip": "<CSS selector>"`, for example
`{"wait":0,"shot":"statements","clip":".statements-panel"}`. It must match exactly
one visible element wholly inside the current viewport. Missing, ambiguous or partial
panels fail the walk. `clip` requires `shot` and cannot accompany `full`.
`shots/statements.png.json` records the selector, bounds and viewport beside the PNG.

```sh
just sandbox walk scripts/sandbox_runner/walks/smoke.json   # one walk
just sandbox walk a.json b.json --commit 4010b984b           # the app at any commit (default HEAD)
just sandbox walk a.json --results DIR                       # results there instead of a new run folder
just sandbox walk a.json --dry-run                           # print the jobs, submit nothing
just sandbox walk a.json --decides "deploy batch 8 (ec645b9f5): F133 taste round"
```

`--decides TEXT` is for a walk that a pushed batch's deploy waits on, that batch's taste-round
walks included; TEXT names the deploy, as `just gate --purpose merge --decides` names a merge.
Its job is a deploy check: it ranks with merge gates under the fleet's grant (class
`deploy-check`), one per host (kind `dmw.sandbox-deploy`), so it can't crowd out other work. A
builder's own walks before hand-over, critique rounds on an unpushed branch and exploratory walks
run without it, as `dmw.sandbox` at DMW's own priority.

The walks that share a seed run as one job: one stack, one seed restore, the walks one after
another in the order given, each seeing what the ones before it did. Walks of several seeds make
several jobs, submitted and waited for as one set (`gate_runner.fleet.JobSet`): once one fails,
the set cancels the others. The job runs this tool from
the commit you run it at (committed) and tests the app at `--commit`. The command waits
(`--deadline MINUTES`, default 120), copies each job's results into
`.local/sandbox.results/<run>/<job id>/` and prints one verdict per job; exit 0 only if every walk
ran to its end. Ctrl-C cancels its jobs; `fleet why <id>` says what a job waits for. Its jobs
are owned as a gate's are: `FLEET_OWNER`, else your T3 thread. A seed with RG_data reads the justfile's `rg_data`
(`RG_DATA_DIRECTORY` names another clone).

A job's results: `summary.json` (commits, host, the seed restored or built and its seconds, and
per walk its outcome, seconds, the host's load as it started, and each segment's actions done and
the first that failed); `<walk>/shots/<shot>.png` and `failed-<segment>.png`; `<walk>/after/`
(what a walk's `after` module wrote, "After a walk"); `logs/`
(`drive-<walk>.log` with CONTROLS, URL, PAGE ERROR and CONSOLE ERROR lines, and ACTION FAILED
with Playwright's call log, `server.log`,
`web.log`, `seed.log`); `gate.log`, ending with the host's memory peak.

## A walk file

A staged fixture may declare one global provenance mapping in an adjacent app file:
`server/tests/e2e/rg_d7_world.sandbox.toml` for `staged:tests.e2e.rg_d7_world`:

```toml
provenance_mapping_file = "server/seed/rg/provenance-mapping.toml"
```

This is the only accepted key. The mapping must be an ordinary repository-relative
file under `server/seed` or `server/tests`, with no links or traversal. The app's
provenance parser validates the retained bytes before any cache lookup. One generated
configuration supplies those bytes to stage and server, including cache restores;
the declaration and SHA-256 join the cache identity and seed result evidence.
Absent descriptors retain the neutral default. The same declaration works with
`staged-over-api:`; no additional walk option is needed.

```json
{"seed": "rg-texts",
 "segments": [
   {"as": "administrator", "actions": [{"goto": "/workflows", "shot": "workflows", "dump": true}]},
   {"as": "historian", "locale": "en-GB", "width": 900,
    "actions": [{"goto": "/threads", "full": true, "shot": "threads-900"}]},
   {"actions": [{"goto": "/sign-in"}, {"fill": "…", "label": "E-mail"}, {"click": "Sign in", "wait": 1500}]}]}
```

- **`seed`:** `rg-texts` (Ada Curator, administrator; Konrad Quellenfeld, historian and
  contributor in RG and texts; RG's sample and the texts project, by the repo's own seed
  recipes), or a world of the app's own: `staged:<module>` or `staged-over-api:<module>` (below).
- **A segment** runs as its person (`as`, a name in the seed's accounts) or signed out without
  one. Its person, `locale` (default `de-DE`) and window (`width` 1280, `height` 1000) pick its
  browser context; later segments with the same go on where it left off.
- **Actions:** `goto` (a path from `/`, or `@name` from the seed's pages; it stays on the
  stack's origin, and the driver takes no origin but one on this PC: F144), `click` and `hover` (a text, or
  `true` with a `selector`), `fill`, `select` (an option of a `<select>`, by its text), `press`,
  `wait`, and `until` (a text shows, or with `gone` no longer shows, within `within` ms; with
  `clicking`, each such button that shows meanwhile is clicked, as a tool's **Approve**), and
  `attach` (files beside the walk file, set on a file input by `selector`; read from the walk's
  own folder only, at most 64 KiB in all, and carried in the walk's text), and `drop` (the next
  matching request reaches the server and its answer is lost, for a retry; with `first`, a call
  the seed names runs just before it, as what someone else did meanwhile), and `respond`
  (from then on, every matching request is answered with a JSON file beside the walk, `with`,
  without the server: the log says STAGED and `walk.json` and `summary.json` list it under
  `staged`, so a staged shot shows the web app and is never read as the server's), and `whole`
  (a row's items are each wholly in view or out of it and `next` starts right after the last in view, inside the
  window: a tab strip's tabs and buttons, measured, not only shot). One per
  object; `wait` beside one pauses
  after it; any may add `shot` (the file is `<shot>.png`), `full` (the window grows to the
  tallest scrolling pane first) and `dump` (the page's controls). The options are in the header
  of [`frontend/scripts/sandbox/drive.ts`](../../frontend/scripts/sandbox/drive.ts), the format's
  owner. A walk stops at its first failed action.

## A walk with a real agent

```json
{"seed": "staged:tests.e2e.acceptance_world", "connectors": ["administrator"], "minutes": 40,
 "segments": [...]}
```

- **`connectors`:** the people whose PC runs DMW's connector, on the fleet account's own Codex
  sign-in. The fleet keeps no record of where that lives, so the asker names the host:
  `just sandbox walk <walk.json> --on <host>` pins the job there, and its first step
  ([codex_sign_in.sh](codex_sign_in.sh)) checks the sign-in by stat, `codex login status` and one
  tiny real call on the newest Astra the account lists (`codex debug models`; none before
  gpt-6.3-astra, never a Sol), never printing the credential or a successful answer; without it
  the job fails at once and says why, with the CLI's own error text, keys and tokens cut out. The job holds its host between the two steps. It then builds the connector
  from the app's commit, with the tool wheels a release carries built from that commit
  (`just tool-wheels --release`: the reviewed digests only) as its `find_links`, pairs it for each
  person through the app's own approval, runs it during the walks, then makes it forget the
  stack. The host's Codex home is linked in, never copied, and checked to be still there at the
  end. The connector keeps its pairing key in a keychain of the job's own
  ([keychain.sh](keychain.sh)): a private D-Bus session and a GNOME Keyring downloaded and
  unpacked into the job's folder, never installed, never on the account's own session. Codex is
  given a bus that leads nowhere, so its sign-in stays in its home's `auth.json`. The person's
  paired PC makes Codex the start form's LLM, and the walks pick and check its own default
  ("Default (…)"), never an LLM by name.
- **`scripted_agent`:** `true` adds an agent `scripted` beside Codex on each connector: the
  connector's own scripted ACP agent (`connector/test/fakes/fakeAcpAgent.mjs`), which never
  reaches a provider. DMW carries no adapter for it, so its only permission choice is Auto, and
  a walk shows how Ask first and Full access look when withheld.
- **`minutes`:** how long the walk may take, for its agent's turns (default 10). The job's
  deadline grows by it, up to a held stack's two hours.

## A world of the app's own

`python -m <module> --sandbox-stage` runs in the server's environment at the app's commit:
`staged:` after MongoDB is up and before the server starts, reading the server's configuration as
the server does (`DMW_LOCAL_CONFIGURATION_FILE`); `staged-over-api:` against the started app,
given `SANDBOX_ORIGIN` (the API is at `<origin>/api`) and `SANDBOX_SETUP_TOKEN`. It writes into
`SANDBOX_SEED_OUT` `accounts.json` (`{"<person>": {"email", "name", "password"}}`) and
`pages.json` (`{"<name>": "<path>"}`). A new world needs no change to this tool: it gives only its
stage to [`server/tests/e2e/sandbox_seed.py`](../../server/tests/e2e/sandbox_seed.py)
(`staged_in_process` or `staged_over_api`), which makes its people (`first_administrator`,
`approved_member`) and writes both files.

## After a walk

A walk may name `"after": "<module>"`. Once the walk ends, passed or not, the job runs
`python -m <module> --sandbox-after` against the still running app, with `SANDBOX_ORIGIN`,
`SANDBOX_SEED_OUT` (the seed's files) and `SANDBOX_AFTER_OUT`, which is `<walk>/after/` in the
job's results; its log is `logs/after-<walk>.log`. The module gives its step to
`after_walk` in [`sandbox_seed.py`](../../server/tests/e2e/sandbox_seed.py). That signs one of
the seed's people in by a bearer session and removes any file the step wrote that holds the
session's token or the person's password, failing the walk if it had to. A failed `after`
fails its walk (`summary.json` names it under `after`). The tool knows nothing of what a
module reads: the statement audit's is
[`statement_audit_walk.py`](../../server/tests/e2e/statement_audit_walk.py).

## A held stack, for walks driven from this PC

```sh
just sandbox up --run vf1 --commit b1de1c211 --for 120   # a background task: it stays until down
just sandbox down --run vf1
```

For walks an agent drives step by step with live agent turns. The stack runs as a fleet job of
two steps (`up` seeds it and returns its accounts; `hold` serves it), reached from this PC
through `fleet forward`; the connectors and their dedicated agent logins stay here (decision D1).
`up` pairs the published connector (from `.local/connector-releases`, never installed) for Ada
and Konrad when the seed made them, prints `READY <origin>`, and keeps them running. With
`--connector-build <checkout>` it builds that checkout's connector and runs it with Node instead,
as a walk job does, so a candidate's agent programs and LLMs are what the walk meets. Its run
folder, `.local/sandbox.runs/<run>/`, has the layout the walk helpers read: `state.json`
(`origin`, `worktree` for their browser packages, `connector_exe`, `phase`, `job`),
`accounts.json`, `connectors/<role>/`, `logs/`. Its people are the one cast of
`server/tests/e2e/sandbox_cast.py`, all with that file's held password on every held stack;
walks, tests and rehearsals make new ones. A stack is held at most 120 minutes; `down`, the
job's end or the forward's makes the connectors forget it and asks the hold step to end itself
through a second forward, its control port. The fleet then fetches the hold's outputs as its
step lands, so `job/<id>/` holds `hold.json` and the server log through the hold's end. A hold
that can't be asked, or doesn't end within three minutes, is cancelled, and a cancelled step's
outputs are released unfetched.

## How it works

- **The job** ([job.py](job.py)): kind `dmw.sandbox`, its cores and memory, and its one git input:
  the tool's commit, carrying the app's and RG_data's when it needs them
  ([checkout_commit.py](../gate_runner/checkout_commit.py)); nothing names a host. Its step starts
  containers itself, so the fleet places it only where it sweeps Docker. A walk job declares them (the fleet's F61):
  MongoDB and mongot with the caps `stack.STACK_PROFILE` starts them with, their memory added to
  its ask. A held stack doesn't yet: the fleet removes a declared job's own containers when a
  step ends, and it keeps its databases from `up` to `hold`.
- **On the host** ([job_body.py](job_body.py), [held.py](held.py)): the app's files go into one of
  the gate's snapshot slots (`gate_runner.snapshot`), so installed packages carry over; the job
  stops itself at its deadline and on `fleet cancel`.
- **The browser** ([browser_namespace.py](../browser_namespace.py), shared with the visible-ids
  check): in a network namespace of its own (`unshare`, no
  privileges), so other jobs' Docker networks and containers coming and going on the host can't
  abort its loads (Chromium flushes every connection on any address or link change). Its origin
  reaches the host's 127.0.0.1 over a Unix socket. A host that can't make the namespace runs the
  browser on its own network, says so in `summary.json` (`browser_network`), and a page whose
  loads a network change aborted fails its walk as NETWORK CHANGED.
- **The stack** ([stack.py](stack.py)): MongoDB and mongot from `scripts/mongo_search.py` (1 GiB
  each, labelled with the job, `--rm`), the server from `scripts/templates/server.toml` and the
  web dev server, on loopback ports.
- **The seed** ([seeds.py](seeds.py)): built once per host and stored as a snapshot (`mongodump
  --archive`, the data folder, the seed files) in `~/fleet/cache/dmw-sandbox/seeds/`; later jobs
  restore it in seconds. Its key covers the code that writes it, RG_data's commit and the MongoDB
  image; it lasts a day (worlds hold what times out); a host keeps the three most recently used.
- **This PC** ([cli.py](cli.py), [session.py](session.py), [connectors.py](connectors.py)): submits,
  waits, collects; for a held stack, the forward and the connectors.

## Extend

- **An action:** add it to `ACTION_KEYS`, `Step`, `step()` and `run()` in drive.ts, and to its
  header, when a walk needs it.
- **A seed recipe here:** an `ApiSeed` in `RECIPES` ([seeds.py](seeds.py)); a world the app owns
  needs none (`staged:`).
