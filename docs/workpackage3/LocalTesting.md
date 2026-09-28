# WP3 local provider acceptance

Verified on 2026-09-23: 513 offline backend tests, 38 frontend tests, TypeScript
5.9.3 and focused lint/type checks pass. Against the running full dependency graph,
the WP2 Core/corpus/reader regression and WP3 generation/edit/accept/batch checks
pass. The setup below is already running locally; browser interaction and domain
quality still need Johannes's review.

This uses the existing [WP2 local instance](../workpackage2/LocalTesting.md): frontend
`http://127.0.0.1:3012`, API `http://127.0.0.1:8012`, and MongoDB
`mongodb://127.0.0.1:27027/dmw_refactor_wp2`. The setup helper refuses a changed
target. Keep the original checkout and historical sample untouched. The WP3 helper
copies local raw regest `10100002` to `99990001`, marks its source in
`wp3_local_provenance`, and writes test results only for that new ID. It creates a
separate local editor account, `wp3-reviewer` (permission level 1); `wp2-reader`
remains a reader.

## Optional provider discovery profile

Without a profile, the WP2 launcher behaves as before and the synthetic test model
is available. To let the isolated backend discover your already configured provider
models, create `.local/wp2/provider-source.json` containing **only** an absolute
path to an existing env file:

```json
{"env_file":"C:/Users/Johannes/Documents/MEPHISTO/datamodel-workflow/.env"}
```

The launcher reads that file without interpolation and copies only provider API
keys, provider base URLs, and default provider/model names into the backend
process. It does not copy Mongo, GitHub, JWT, HAIU, or other settings; the CRA
frontend receives none of the provider variables. Do not paste key values into
the profile. Restart the existing WP2 instance for a newly added profile to take
effect. The file is optional and is ignored when absent.

## Prepare and check

After the updated dependencies are installed and the existing WP2 instance is
running, run from the refactor checkout:

```powershell
.\.venv\Scripts\python.exe scripts\verify_wp3_local.py setup
.\.venv\Scripts\python.exe scripts\verify_wp3_local.py verify
```

`setup` idempotently registers `wp3-reviewer`, stores its generated password in
`.local/wp3/login.json`, raises only that local user's permission to 1, and copies
the dedicated raw record. It refuses an occupied `99990001` with different
provenance. It does not touch the original checkout or remote services. Setup was
run locally on 2026-09-23; the account and copied record are ready.

`verify` logs in as the reviewer, checks the frontend route, catalogued explicit
provider/model pairs, Core preview, an existing raw record, and a missing-provider
422 before an annotation placeholder exists. It generates, edits, accepts, and
reopens a source-matched synthetic annotation for `99990001` at version
`9.9.9001`. A repeat run preserves accepted data; only an empty stale placeholder
for that exact version can be reset. It then runs both E2E stages in
synthetic test mode at version `9.9.9002`, using an existing ontology tag as read
context, and checks that both results were stored in local Mongo. It reuses those
versions on a repeat run. These checks do not call a paid model or publish to
GitHub. A failed check exits nonzero and points to backend logs under
`.local/wp2/logs/`.

Open [the local login page](http://127.0.0.1:3012/login) and sign in with
`wp3-reviewer`; the password is in `.local/wp3/login.json`. Use only the copied
record `99990001` for the steps below.

| Step | Click and inspect | Expected result |
|---|---|---|
| 1 | Open Regest `99990001`, then the annotation generation dialog. | Its source text matches local raw `10100002`; the new ID makes it clear this is a copy. |
| 2 | Open the model dropdown in annotation, ontology and Batch dialogs. | Each model shows its provider. Embedding, moderation, speech, video and other known incompatible specialist models are absent. Reasoning models such as `o3-mini`/`o4-mini` remain if listed by the configured provider. Identical raw IDs from different providers stay separate. Unknown context limits remain unknown. |
| 3 | Select **Test mode (dummy annotations)** and generate a new local annotation version. | Progress completes without a provider call; the review dialog opens. Use a version other than the verifier's `9.9.9001` and `9.9.9002`. |
| 4 | Edit one annotation in review and accept. Reopen that annotation. | The edit persists on `99990001` in local Mongo. The historical annotation on `10100002` is unchanged. |
| 5 | Open ontology generation for `99990001`, select **Test mode (dummy ontology)**, and generate. | The existing dummy ontology review/viewer opens. Inspect Structured and Raw; do not click a GitHub publish action. |
| 6 | In Batch, run only `99990001` with both models set to Test mode and an unused version from the available choices. | Both stages complete and their local results reopen; an unavailable real provider does not prevent test mode. |
| 7 | Open [Core explicitly](http://127.0.0.1:3012/app?view=ontology&ontology_source=core), then switch to historical `main` version `v1.17.1`. | Core displays the read-only resolved snapshot closure and each module's source commit; the legacy viewer still shows its historical ontology. Neither view grants release approval. |

The automatic checks establish local routing, persistence, and regression behavior.
Your review of the controls and generated content determines whether the UI is
clear enough to accept. A real provider quick check is optional and separate:
select an explicitly configured provider/model pair and inspect the context and
prompt preview on the copied record. Run real generation only with an intentional
limited test request; it is not part of `verify` and may incur provider charges.

## Optional legacy generation prerequisites

The optional `.local/wp2/retrieval-source.json` profile contains only
`{"faiss_index_path":"C:/absolute/path/to/existing/index"}`. It is already configured
locally from the existing index. The launcher validates that path and passes it only
to the backend. It does not copy or modify the index. Restart the instance after
changing either optional profile; the frontend receives neither keys nor the index
path.

The copied `99990001` has no historical vector, so legacy NER/OPA may generate
without retrieved examples. For a first intentional OPA check, select
`full_ontology`: the local LightRAG workspace is empty and RAG mode needs separate
embedding/LLM configuration. These are prerequisites for the retained legacy
workflow, not a claim that WP6 retrieval or WP8's new completion consumer is done.
Provider discovery alone does not prove that a listed model supports text generation.
Generation catalogues now request GTA's shared `text_generation_only` filter;
the general catalogue remains an unfiltered inventory. Google listing actions are
checked when supplied; narrow model-family exclusions cover providers without that
metadata. Unrecognized future IDs remain candidates rather than certified models.
Known incompatible IDs submitted by a stale dialog or direct API request return
422 before a generation job or placeholder is created. This fixes the missing
filter identified during browser acceptance; it does not establish provider credit
availability or replace the separate live-generation checks below.

After the correction, actual local HTTP checks excluded 56 specialist OpenAI
entries from both generation catalogues, retained `o3-mini`, `o4-mini`, KISSKI's
`qwen3-omni-30b-a3b-instruct` and Test mode, and verified that an embedding-model
generation request returned 422 without creating a placeholder. The repeated
WP3 local Core/review/persistence checks also passed. Reload the page and reopen
the dialog to discard an already-loaded catalogue.

## Update local provider credentials

The active `.local/wp2/provider-source.json` points to
`C:/Users/Johannes/Documents/MEPHISTO/datamodel-workflow/.env`. Edit the existing
values there; the launcher reads only its allowlisted provider settings. This is
the original checkout's credential source, so replacing a key also affects other
processes that load that file on their next start. A separate absolute env-file
path can be configured in the profile if isolation is needed.

- Google discovery now succeeds after the key update. To replace it later, set `GOOGLE_API_KEY` to a
  valid Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey).
  It takes precedence over `GEMINI_API_KEY`; adding the latter while leaving an
  invalid `GOOGLE_API_KEY` will not fix this setup. Google documents a September
  2026 migration from standard keys to authorization keys; that is a possible
  cause, not a diagnosis of this particular key. See
  [Google's key guide](https://ai.google.dev/gemini-api/docs/api-key).
- Anthropic discovery now succeeds with the configured key. To replace it later, create a workspace-scoped API key in Claude
  Console (Settings → API keys) and add `ANTHROPIC_API_KEY` to the same local env
  file. API usage requires Console access and billing; a Claude subscription does
  not supply API credit. See
  [Anthropic authentication](https://platform.claude.com/docs/en/manage-claude/authentication)
  and [subscription/API billing](https://support.claude.com/en/articles/9876003-i-have-a-paid-claude-subscription-pro-max-team-or-enterprise-plans-why-do-i-have-to-pay-separately-to-use-the-claude-api-and-console).
- KISSKI is configured and its selected text/tool check passed. OpenAI discovery
  works, but the previous completion check was rate-limited; generation acceptance
  still needs a successful bounded check with available quota.

DMW installs the pinned `gta[anthropic]` extra, reusing GTA's SDK constraint. This
prepares general discovery and the standalone completion verifier. Existing
annotation/ontology consumers still exclude Anthropic until their engine
migration in [WP8](../Workpackage8.md). Local subscription/CLI connections remain
[WP18](../Workpackage18.md)/[WP19](../Workpackage19.md).

From the refactor checkout, after editing the local credential file:

```powershell
.\.venv\Scripts\python.exe scripts\local_wp2.py stop
uv sync --frozen --group local
.\.venv\Scripts\python.exe scripts\local_wp2.py start
.\.venv\Scripts\python.exe scripts\verify_wp3_providers.py --env-file "C:/Users/Johannes/Documents/MEPHISTO/datamodel-workflow/.env"
```

The last command performs discovery only. Reopen the browser dialog after restart;
successful Google discovery removes its warning. Anthropic can appear in the
general catalogue after configuration, but not in the retained generation dialogs.
Use the separate bounded completion check below to verify an exact Anthropic model
before calling its API integration accepted.

## Optional live provider check

The separate GTA completion verifier reads an explicitly named env file. With no
`--model`, it lists exact raw IDs for each configured provider; discovery can
contact provider metadata endpoints. It does not load that file into the process
environment. Run it only when intentional provider access is appropriate:

```powershell
.\.venv\Scripts\python.exe scripts\verify_wp3_providers.py --env-file C:\path\to\existing\.env
.\.venv\Scripts\python.exe scripts\verify_wp3_providers.py --env-file C:\path\to\existing\.env --model openai=exactRawId
.\.venv\Scripts\python.exe scripts\verify_wp3_providers.py --env-file C:\path\to\existing\.env --model openai=exactRawId --tools
```

Repeat `--model provider=exactRawId` to check several pairs. A selected pair sends
one small request for the exact `WP3_OK` reply. `--tools` additionally asks for one
`add_numbers(2,3)` call, executes only those exact toy arguments, and checks the
answer `5`. OpenAI, Google, and Anthropic use native tool calls; KISSKI uses GTA
tool emulation. Each pair has one attempt and a 60-second overall deadline, with
at most 512 output tokens per completion. Results and token usage go to
`.local/wp3/provider-check-*.json`; reports omit prompts, responses, SDK error
text, and credentials. Each report records the DMW revision and dirty-worktree
flag, the installed GTA version and pinned commit, usage, and bounded call limits.
These checks are separate from the isolated WP2 workflow. The bounded live run on
2026-09-23 passed for KISSKI `qwen3-30b-a3b-instruct-2507`, including emulated tools.
OpenAI `gpt-4.1-nano` was rate-limited. The updated Google and Anthropic credentials
now pass discovery (Google: 59 inventory models, 30 generation candidates;
Anthropic: 12 inventory models); real completion/tool checks
remain pending. Discovery is not billed-generation acceptance.
Use the verified KISSKI pair to repeat that check:

```powershell
.\.venv\Scripts\python.exe scripts\verify_wp3_providers.py --env-file C:/Users/Johannes/Documents/MEPHISTO/datamodel-workflow/.env --model kisski=qwen3-30b-a3b-instruct-2507 --tools
```

Passing this runbook greenlights WP3 provider selection and the local synthetic
workflow. It does not greenlight GitHub publishing, a new WP4 snapshot UI, or
production deployment.
