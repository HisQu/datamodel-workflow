# WP3 local catalogue and legacy E2E diagnostics

The WP3 helper checks a narrow set of retained diagnostics on the isolated
[WP2 local instance](../workpackage2/LocalTesting.md): frontend
`http://127.0.0.1:3012`, API `http://127.0.0.1:8012`, and MongoDB
`mongodb://127.0.0.1:27027/dmw_refactor_wp2`. It does **not** exercise the
current annotation thread's generation, review, edit, or acceptance lifecycle.
Use the [maintained research trial](../RefactorLocalAcceptance.md#repeatable-research-loop-without-api-charges)
for that workflow. The research trial has its own database, scripted provider,
worker and browser walkthrough; it does not publish to GitHub.

From the refactor checkout, with the WP2 local instance running:

```powershell
.\.venv\Scripts\python.exe scripts\verify_wp3_local.py setup
.\.venv\Scripts\python.exe scripts\verify_wp3_local.py verify
```

`setup` idempotently creates the local `wp3-reviewer` editor account and stores
its password in ignored `.local/wp3/login.json`. It copies raw regest `10100002`
to dedicated ID `99990001`, recording the source in `wp3_local_provenance`. An
existing copy with that provenance is preserved, including any local edits;
an occupied ID with other provenance is refused. The helper checks the fixed
localhost host, ports and database before connecting. It leaves the original
checkout and historical source record untouched.

`verify` checks frontend HTML routes, the reviewer login, explicit
provider/model catalogue pairs, the read-only Core snapshot preview, and a
raw-regest read. It also runs the retained synchronous
`/api/workflow/e2e/run` **legacy diagnostic** on the copied regest using the
test provider and version `9.9.9002`, or checks its existing local results on
repeat runs. This smoke check can write annotation and ontology records for
that copied ID in the fixed local database. It does not call the removed
`/api/ner/generate` or `/api/ner/progress` flow and does not test the current
annotation-thread UI, worker or provider behavior. A catalogue entry named
`test` is only a listing fact, not proof that test mode works in the new engine.
Do not use this diagnostic as acceptance evidence for a paid provider or for
ontology release. A failed check exits nonzero; inspect `.local/wp2/logs/`.

For current annotation/generation/edit/accept acceptance, follow the
[research trial guide](../RefactorLocalAcceptance.md#repeatable-research-loop-without-api-charges)
from `setup` through the browser review steps. It uses fictional local records
and deterministic provider replies. Its sign-in and database are separate from
`wp3-reviewer` and `dmw_refactor_wp2`.

## Update local provider credentials

For a **personal API key**, sign in and use **Profile → Model connections**.
The key is stored as an encrypted, owner-scoped connection and must be selected
explicitly with a model in a research thread. The
[personal connection guide](../workpackage17/LocalAcceptance.md#manual-checks)
covers adding, testing, revoking and checking usage. An unavailable or revoked
personal connection does not silently switch to an installation key; choose a
new connection explicitly. Local runner subscription login is a separate path.

For **installation-provided API models** and the retained legacy diagnostics,
the WP2 launcher can read `.local/wp2/provider-source.json` containing only an
absolute path to an existing provider env file, for example:

```json
{"env_file":"C:/absolute/path/to/existing/.env"}
```

Edit provider keys in that referenced env file. After work is idle and the
research trial is stopped, restart the **full local WP2 instance** with
`scripts/local_wp2.py stop` and `start`; `stop` also stops the shared Mongo
service used by the trial. Do not run this restart during concurrent testing.
The launcher copies
only allowlisted provider keys, base URLs and default names into those
processes; it does not send them to the frontend or copy them into personal
connections. For example, the current
[credential aliases](../../src/datamodel_workflow/generation/credentials.py)
use `GOOGLE_API_KEY` before `GEMINI_API_KEY`, plus `ANTHROPIC_API_KEY` for
Anthropic; changing only the lower-priority Google alias will not replace a
configured higher-priority key. If the path names the original checkout's
`.env`, editing it also affects other processes that load that file on their
next start. Use a separate
env file when isolation matters. Do not put key values in the profile or commit
it. The optional `.local/wp2/retrieval-source.json` points to an existing
FAISS index for retained legacy generation; it does not configure the research
trial's source search.

## Optional provider discovery and bounded calls

Provider discovery identifies visible raw model IDs; it does not establish
generation eligibility, quota, tool support or output quality. Run the separate
bounded verifier only when provider access is intentional:

```powershell
.\.venv\Scripts\python.exe scripts\verify_wp3_providers.py --env-file C:\path\to\existing\.env
.\.venv\Scripts\python.exe scripts\verify_wp3_providers.py --env-file C:\path\to\existing\.env --model openai=exactRawId
.\.venv\Scripts\python.exe scripts\verify_wp3_providers.py --env-file C:\path\to\existing\.env --model openai=exactRawId --tools
```

Without `--model`, the verifier lists configured IDs and may contact provider
metadata endpoints. A selected pair makes one small completion request;
`--tools` also tests one toy addition call. Results are written under ignored
`.local/wp3/` without prompts, responses, SDK error text or credentials. A live
call may incur charges. Passing this verifier is separate from accepting a
current annotation or modelling workflow.

## Dated WP3 evidence

On 2026-09-23, the earlier WP3 run passed 513 offline backend tests, 38
frontend tests, TypeScript 5.9.3 and focused lint/type checks. Its isolated
WP2 browser checks exercised the then-current annotation generation/edit/accept
and Batch dialogs, plus Core/corpus/reader regression. Those dialog results are
historical evidence, not instructions or acceptance for the current thread
engine.

That run excluded 56 specialist OpenAI entries from the older generation
catalogues, retained `o3-mini`, `o4-mini`, KISSKI's
`qwen3-omni-30b-a3b-instruct` and the listed Test mode, and observed an
embedding-model generation request rejected with HTTP 422 before a placeholder
was created. A bounded live KISSKI completion/tool check for
`qwen3-30b-a3b-instruct-2507` passed; OpenAI `gpt-4.1-nano` was rate-limited.
Updated Google and Anthropic credentials passed discovery (59 Google inventory
models, 30 generation candidates, 12 Anthropic inventory models); their live
completion/tool checks were still pending. Discovery and dated test-mode
observations do not prove paid model capacity or new-engine behavior.

Core preview remains read-only and grants no catalogue or ontology release
approval.
