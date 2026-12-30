# DMW v2: named shortcuts for the steps in README.md ("Set up" and after).
# `just` lists them in README order. Each recipe runs the commands its README step names.
#
# Ports and the app's address come from .local/dmw/settings.env, which
# `just configure-local` writes. To use other ports, pass them once to that step:
#   just web_port=5191 server_port=8091 mongo_port=27091 configure-local
#   just docker_port=8091 configure-local docker      (Path B)
#
# Only the recipe that starts a program sets its DMW_* variables: the server stops on any
# DMW_* variable it does not know, so none is exported to every recipe.
#
# `--light` (`just db-start --light`, `just server --light`, `just up --light`) runs DMW without
# MongoDB Search: no mongot, and the server gets the settings of light-mode.env, which states
# them once for both paths. Without it, mongot runs and the server keeps its own defaults.

# A filename, not `dotenv-path`: where the file is missing (a fresh worktree), `dotenv-path`
# makes just load the nearest `.env` above instead, such as one in the home folder.
set dotenv-filename := ".local/dmw/settings.env"
set shell := ["sh", "-euc"]
set windows-shell := ["powershell.exe", "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command"]

web_port := env("LOCAL_WEB_PORT", "5173")
server_port := env("LOCAL_SERVER_PORT", "8000")
mongo_port := env("LOCAL_MONGO_PORT", "27017")
# Path B's one published port; `just up` hands LOCAL_DOCKER_WEB_PORT from settings.env to compose.yaml.
docker_port := env("LOCAL_DOCKER_WEB_PORT", "8080")
origin := env("LOCAL_ORIGIN", "http://127.0.0.1:" + web_port)

local := justfile_directory() / ".local" / "dmw"
light_mode_settings := justfile_directory() / "light-mode.env"
# Pins are read from their one owner, never written here: versions.toml, and scripts/tool_wheels.toml for first-party wheels. A pin that isn't there stops every recipe and names itself. Who evaluates this justfile outside a checkout copies these files beside it (JUSTFILE_READS in scripts/gate_runner/common.py).
_versions := read(justfile_directory() / "versions.toml")
_tool_wheels := read(justfile_directory() / "scripts" / "tool_wheels.toml")
_python := replace_regex(_versions, '(?ms)\A.*?^python = "([^"]*)".*\z', '$1')
# The Python of the scripts.
python_version := if _python =~ '^3\.[0-9]+$' { _python } else { error("versions.toml pins no python") }
script := "uv run --no-project --python " + python_version
setup := script + " scripts/local_setup.py"
deploy := script + " scripts/deploy_setup.py"
connector := "node connector/dist/cli/main.js"
connector_config := local / "connector.toml"
# check-tray's Rust builds share one target folder in this user's cache, not 1.5-4 GB in each worktree; cargo locks it while it compiles, so two checks wait for each other (BV-12). A CARGO_TARGET_DIR of your own wins. A release build compiles in a temporary folder of its own (build-unsigned-release.mjs), since Tauri bundles after cargo's lock ends.
cargo_target := env("CARGO_TARGET_DIR", cache_directory() / "dmw" / "cargo-target")
# The embedding package (HisQu/Embedding, branch dev) that fetches models for local tools: its wheel from `just tool-wheels`, its version scripts/tool_wheels.toml's; the Python and huggingface-hub it fetches with, versions.toml's [[model_fetch]].
_embedding := replace_regex(_tool_wheels, '(?ms)\A.*?^name = "embedding"\r?\nversion = "([^"]*)".*\z', '$1')
embedding_package_version := if _embedding =~ '^[0-9]+(\.[0-9]+)+$' { _embedding } else { error("scripts/tool_wheels.toml pins no embedding version") }
_model_fetch := replace_regex(_versions, '(?ms)\A.*?^\[\[model_fetch\]\]\r?\nname = "embedding"\r?\npython_version = "([^"]*)"\r?\nhuggingface_hub = "([^"]*)".*\z', '$1 $2')
model_fetch_python := if _model_fetch =~ '^3\.[0-9]+ [0-9]+(\.[0-9]+)+$' { replace_regex(_model_fetch, ' .*', '') } else { error("versions.toml pins no [[model_fetch]] embedding") }
huggingface_hub_version := replace_regex(_model_fetch, '^.* ', '')
# The OWL-RS commit NRESE is built from (Q-79), versions.toml's [[built_image]] nrese. The local image tag derives from it here, and compose.exchange.yml reads the tag as DMW_NRESE_IMAGE.
_nrese_commit := replace_regex(_versions, '(?ms)\A.*?^\[\[built_image\]\]\r?\nname = "nrese"\r?\ncommit = "([^"]*)".*\z', '$1')
nrese_commit := if _nrese_commit =~ '^[0-9a-f]{40}$' { _nrese_commit } else { error("versions.toml pins no [[built_image]] nrese commit") }
nrese_target_cpu := "x86-64-v3"
nrese_image := "dmw-nrese:q79-" + replace_regex(nrese_commit, "^(.{7}).*$", "$1") + "-" + nrese_target_cpu
nrese_source := "https://github.com/Krarilotus/OWL-RS.git"
# The worker budget for local checks, so a builder beside a gate takes only its share of the CPUs: CHECK_WORKERS=2 caps the server tests' pytest workers, both Vitest configs and the NRESE build's Cargo jobs. Unset, each tool keeps its default.
# Not DMW_WORKERS: the server refuses any DMW_ variable that names no setting, and every recipe sees it.
workers := env("CHECK_WORKERS", "")
# The connector data folder whose dedicated agent logins `just verify`'s live turns use; empty: the shared checkout's (scripts/verify/live_acp_turn.mjs).
connector_data := env("DMW_CONNECTOR_DATA_DIRECTORY", "")

# List the recipes.
default:
    @just --list --unsorted

# ---------------------------------------------------------------- set up

# Check that the tools for your path are installed (`just check-prerequisites docker` for Path B).
check-prerequisites path="native":
    {{setup}} check-prerequisites --mode {{path}} --mongo-port {{mongo_port}}

# Install the dependencies of the server, the web app and the connector.
install: && check-browser
    uv sync --directory server --locked
    npm --prefix frontend ci --no-audit --no-fund
    npm --prefix connector ci --no-audit --no-fund

# Write the git-ignored local configuration with a new setup token (`just configure-local docker` for Path B).
configure-local path="native" claude_config_dir="":
    {{setup}} configure-local --mode {{path}} --web-port {{web_port}} --server-port {{server_port}} --mongo-port {{mongo_port}} --docker-web-port {{docker_port}} {{ if claude_config_dir == "" { "" } else { "--claude-config-dir=" + quote(claude_config_dir) } }}

# Send mail through Resend (hidden prompt for the key, or RESEND_API_KEY); `just mail-setup --off` switches it off.
mail-setup *options:
    uv run --project server python scripts/mail_setup.py setup {{options}}

# Send one test mail through the configured sender and report Resend's answer.
mail-test recipient:
    uv run --project server python scripts/mail_setup.py test {{quote(recipient)}}

# Print the setup token for the first administrator again.
setup-token:
    {{setup}} setup-token

# ---------------------------------------------------------------- Path A: run without Docker

# Start MongoDB with MongoDB Search beside it: the containers dmw-mongo and dmw-mongo-mongot (dmw-mongo-<port>... on another port). `just db-start --light`: no mongot, and a running MongoDB service will do.
db-start *options:
    {{setup}} db-start --mongo-port {{mongo_port}} {{options}}

# Stop the MongoDB and mongot containers `just db-start` started (their data stays).
db-stop:
    {{setup}} db-stop --mongo-port {{mongo_port}}

# Run the DMW server in this terminal (Ctrl+C stops it). `just server --light`: light mode, without MongoDB Search (light-mode.env).
server *options: (_server options)

# Run the web app's dev server in this terminal (Ctrl+C stops it).
web: _web

# ---------------------------------------------------------------- Path B: run with Docker Compose

# Build and start web app, server, MongoDB and mongot in containers, and wait until they are healthy. `just up --light`: no mongot, the server in light mode (compose.light.yaml).
up *options:
    {{ if options == "--light" { "docker compose stop mongot" } else if options == "" { "" } else { error("Unknown option `" + options + "`: the one option is --light.") } }}
    docker compose {{ if options == "--light" { "-f compose.yaml -f compose.light.yaml" } else { "" } }} up --build --detach --wait

# Stop the containers (the data volumes stay).
down:
    docker compose down

# ---------------------------------------------------------------- a server installation (docs/deploy.md)

# Pack a commit for a server: a .tar.gz under .local/ of its tracked files, the pinned GTA its server image installs and the NRESE build of its pin (`just nrese-artefact` makes it; without it the archive is refused). Copy it over and unpack it there.
deploy-archive commit="HEAD":
    {{script}} scripts/deploy_archive.py {{quote(commit)}}

# Build NRESE's binary at the pin of a commit's versions.toml (default HEAD) as a fleet job (owned by FLEET_OWNER), from the image the exchange lane runs, once per pin: the binary, its SHA-256, OWL-RS's licences and build.json, kept on this PC in ~/fleet/cache/dmw-gate/nrese-artefacts/<pin>/ beside the build made before it. Run it whenever the pin moves, and for an older commit whose build is gone from the store.
nrese-artefact commit="HEAD":
    {{script}} scripts/nrese_artefact.py submit {{quote(commit)}}

# Write the installation's folder (.local/deploy, or DEPLOY_DIRECTORY): MongoDB's secrets, the vault's key, the setup token and the server's configuration for https://<domain>. Then the front: the ACME email address, or `internal` for Caddy's own CA; or `--behind-proxy 127.0.0.1:3012` when the host's own proxy ends https. Keeps what it wrote before.
deploy-configure domain *options:
    {{deploy}} configure {{quote(domain)}} {{options}}

# Check the installation's configuration without starting it: its files on this host, then the server's own loader inside the built server image (`--host-only` skips the build).
deploy-check *options:
    {{deploy}} check {{options}}

# Check, build and start the installation (compose.yaml, compose.production.yml and its front), and wait until it is healthy.
deploy-up:
    {{deploy}} up

# Stop the installation (the data volumes stay).
deploy-down:
    {{deploy}} compose down

# Restart the services named, such as `server` after an edit of dmw.toml.
deploy-restart +services:
    {{deploy}} compose restart {{services}}

# Follow the installation's logs, of every service or the ones named.
deploy-logs *services:
    {{deploy}} compose logs --follow --tail 200 {{services}}

# Print the first administrator's setup token.
deploy-setup-token:
    {{deploy}} setup-token

# Back up the database and the server's files into the installation's backups/ (the server stops for it).
deploy-backup:
    {{deploy}} backup

# Put a backup back, replacing the database and the server's files (the server stops for it).
[confirm("Replace the installation's database and files with this backup? [y/N]")]
deploy-restore folder:
    {{deploy}} restore {{quote(folder)}}

# List what the installation's retention.toml lets go (old backups, code folders, archives) and why the rest stays; removes nothing without --yes, and nothing at all without retention.toml (docs/deploy.md D-9).
deploy-retain *options:
    {{deploy}} retain {{options}}

# Load a project onto a server you deploy (docs/deploy.md D-7): `just deploy-load https://<domain> seed-rg-full <administrator's email>`. The one way a loader writes to a server that isn't on this PC (F144): it names that server to the loaders for this run only, and runs only a seed-* recipe.
deploy-load $DEPLOY_ORIGIN recipe *arguments:
    just origin={{quote(DEPLOY_ORIGIN)}} {{ if recipe =~ '^seed-[a-z0-9-]+$' { recipe } else { error("deploy-load runs a loader, a seed-* recipe, not " + recipe) } }} {{arguments}}

# Rehearse a deploy of a commit (default HEAD) as a fleet job on a sandbox host (owned by FLEET_OWNER, else your T3 thread; docs/deploy.md, D-12): the production stack with Caddy's own CA on https://localhost:18443, held `--hours 2` for `fleet forward` (0: not at all) until `fleet cancel`, then taken down with its volumes. `--from <deployed commit>` first starts that commit's stack, stages a world on it (`--stage <module>`, else Ada, Konrad, fictional Runs and two projects the restarted old stack offers the DMW library), starts the commit's stack on its volumes and checks the stored data it rewrote, the Runs list, every sign-in and that the DMW library's offers were applied; `--decides "<the deploy that waits on it>"` ranks it with merge gates. `--clean-clone` instead runs README's Path B on the commit's files as a stranger does (`just configure-local docker`, `just up`, the first administrator, `just seed-example-register`), times each command and records what the seeded project holds (scripts/deploy_rehearsal_clone.py).
[windows]
[positional-arguments]
deploy-rehearse *options:
    #!python
    # PowerShell would parse the options again, so Python forwards each one as given.
    import subprocess, sys
    sys.exit(subprocess.call([sys.executable, "scripts/deploy_rehearse.py", "submit", *sys.argv[1:]]))

# The rehearsal on Linux and macOS: the shell forwards each option as given.
[unix]
[positional-arguments]
deploy-rehearse *options:
    python scripts/deploy_rehearse.py submit "$@"

# ---------------------------------------------------------------- use it

# Open the app in the browser.
open:
    {{script}} python -m webbrowser {{origin}}

# Keep one seed's process definitions canonical and pinned to each other's current versions, and its generated artifacts its converters' files (dmw/seeding/seed_repin.py): `just seed-repin library`; `--check` reports only.
seed-repin seed *flags:
    uv run --directory server dmw-seed-repin --seed seed/{{seed}} {{flags}}

# Load the example register (Valdoria's fictional register: the v1 workflow as processes) into a project; asks for the password.
seed-example-register email project="demo" *flags:
    uv run --directory server dmw-seed-processes --project {{project}} --email {{email}} --server {{origin}} {{flags}}

# Build the converter's wheel and put the annual reports into the connector's workspace.
annual-reports-prepare:
    {{script}} scripts/annual_reports_prepare.py

# Load the annual-reports example's starter into a project; asks for the password.
seed-annual-reports email project="reports" *flags:
    uv run --directory server dmw-seed-processes --project {{project}} --email {{email}} --server {{origin}} --seed-directory seed/annual-reports {{flags}}

# Add the annual-reports example's prepared layer (the items a live session builds) on top of its starter.
seed-annual-reports-prepared email project="reports" *flags:
    uv run --directory server dmw-seed-processes --project {{project}} --email {{email}} --server {{origin}} --seed-directory seed/annual-reports --with-prepared {{flags}}

# Build the text converter's wheel for the connector; the documents are uploaded in the web app (Dokumente, Importieren).
text-corpus-prepare:
    {{script}} scripts/text_corpus_prepare.py

# Load the text-corpus starter: a project pinning the DMW library the server installs (Ingest text documents), with its segmentation rules, Annotate a document and an empty corpus; asks for the password.
seed-text-corpus email project="texts" *flags:
    uv run --directory server dmw-seed-processes --project {{project}} --email {{email}} --server {{origin}} --seed-directory seed/text-corpus {{flags}}

# Load the project that develops DMW's own ontologies (J-15 a): the released DMW process ontology and DMW terms as its modules, their shapes, competency questions and test data, pinning the DMW library the server installs; asks for the password.
seed-dmw-process-ontology email project="DMW process ontology" *flags:
    uv run --directory server dmw-seed-processes --project "{{project}}" --email {{email}} --server {{origin}} --seed-directory seed/dmw-process-ontology {{flags}}

# Update an existing "DMW process ontology" project to this release's seed (dmw-process.ttl, dmw-terms.ttl, shapes, questions, examples, publication), replacing only items whose current version was made by a seed load (stops before writing if any differing item was edited outside the loader): `just seed-dmw-process-ontology-update <email> <project ID>`; asks for the password.
seed-dmw-process-ontology-update email project_id *flags:
    uv run --directory server dmw-seed-processes --project-id {{project_id}} --email {{email}} --server {{origin}} --seed-directory seed/dmw-process-ontology --replace-seeded {{flags}}

# The folder that holds the shared checkout and the components beside it, from the shared checkout or from a package worktree, which `just wt new` makes at .local/wt/<package> in it (scripts/worktrees.py). A match and joins only, which no path fails: just evaluates every assignment for every recipe, a gate's snapshot has no git, and a build container's checkout sits right under `/`, which has no parent or file name (batch 61; test_rg_data_location.py).
_checkout_folder := if justfile_directory() =~ '[\\/]\.local[\\/]wt[\\/][^\\/]+$' { justfile_directory() / ".." / ".." / ".." } else { justfile_directory() / ".." }
# A read-only Git object source for RG_data. The seed records the commit; its branch is ignored.
rg_data := env("RG_DATA_DIRECTORY", _checkout_folder / "components" / "RG_data")
rg_per_volume := env("RG_SAMPLE_PER_VOLUME", "40")
rg_work := local / "rg-import"
rg_sample := "--per-volume " + rg_per_volume + " --include-example-sources ../../server/seed/rg"

# Load the RG project: RG's data, processes and bindings pinning the DMW library the server installs, 40 entries from each of RG 1 to 9 and those its few-shot examples come from, and the saved example Threads (docs/demo/rg/README.md); asks for the password.
seed-rg email project="RG" *flags: (_seed-rg email project rg_sample "sample.jsonl" flags)

# The same with every RG entry (72,696 in the current RG_data): about 37 minutes on a Windows PC.
seed-rg-full email project="RG" *flags: (_seed-rg email project "--all" "all.jsonl" flags)

# Print the RG_data commit each corpus of the RG project records, and write nothing: the check before an RG load, which refuses documents of another commit unless given --move-corpus-source (F158), which proposes the move for review and loads only the corpus (docs/deploy.md D-7). A deployed server: `just deploy-load https://<domain> seed-rg-source <email>`.
seed-rg-source email project="RG":
    uv run --directory server dmw-seed-processes --project {{project}} --email {{email}} --server {{origin}} --seed-directory seed/rg --show-corpus-source

[private]
_seed-rg email project prepare documents flags:
    uv run --directory tools/rg --project ../../server python -m dmw_rg.prepare --rg-data "{{rg_data}}" --recorded-source ../../server/seed/rg/corpus/source.json --work-directory "{{rg_work}}" --converter-item ../../server/seed/rg/items/tools/convert-rg-source.py {{prepare}}
    uv run --directory server dmw-seed-processes --project {{project}} --email {{email}} --server {{origin}} --seed-directory seed/rg --corpus-documents "{{rg_work / documents}}" {{flags}}

# Add RG's demo examples to the loaded RG project (a demo shortcut, F163): Daniel Motz's three worked vitae as few-shot examples and a Workflow derived from Extraction (new) that always shows them, without the corpus index. It only adds items, no corpus and no history; asks for the password.
seed-rg-demo email project="RG" *flags:
    uv run --directory server dmw-seed-processes --project {{project}} --email {{email}} --server {{origin}} --seed-directory seed/rg/rg-derived/rg-demo-examples {{flags}}

# Move one RG project's ontology modules to the RG seed's (core@c73ab706 and W3C OWL-Time) and nothing else (seed/rg/rg-derived/rg-core-repin): `just seed-rg-core-repin <email> <RG project ID>`. It stops before writing anything if the project holds any of these items at another version than the one RG shipped before; asks for the password.
seed-rg-core-repin email project_id *flags:
    uv run --directory server dmw-seed-processes --project-id {{project_id}} --email {{email}} --server {{origin}} --seed-directory seed/rg/rg-derived/rg-core-repin {{flags}}

# Move one RG project to Daniel Motz's FCO 0.12.1, FCX 0.6.0 and RGO 0.17.1, and the RG items that use their terms, over exactly the versions the RG seed holds, and nothing else (seed/rg/rg-derived/rg-stack-upgrade); a curator acknowledges the term changes in its review: `just seed-rg-stack-upgrade <email> <RG project ID>`; asks for the password.
seed-rg-stack-upgrade email project_id *flags:
    uv run --directory server dmw-seed-processes --project-id {{project_id}} --email {{email}} --server {{origin}} --seed-directory seed/rg/rg-derived/rg-stack-upgrade {{flags}}

# After seed-rg-stack-upgrade: make Daniel Motz's corrected DMW runs RG's worked vitae, retire the earlier ones, and pin his extraction shapes, derivation rules and extraction profile, over exactly the versions a project holds after it (seed/rg/rg-derived/rg-daniel-import): `just seed-rg-daniel-import <email> <RG project ID>`; asks for the password.
seed-rg-daniel-import email project_id *flags:
    uv run --directory server dmw-seed-processes --project-id {{project_id}} --email {{email}} --server {{origin}} --seed-directory seed/rg/rg-derived/rg-daniel-import {{flags}}

# Replace RG's view profile in one RG project, over exactly the version the deployed server holds, and nothing else (seed/rg/view-profile, abox-view.md AB-5): `just seed-rg-view-profile <email> <RG project ID>`; asks for the password.
seed-rg-view-profile email project_id *flags:
    uv run --directory server dmw-seed-processes --project-id {{project_id}} --email {{email}} --server {{origin}} --seed-directory seed/rg/view-profile {{flags}}

# Add RG's skill "rg-extraction-profile" with the full extraction profile as its reference, and the Workflow "Extract a regest's instance data with the extraction profile" with its extract step, and move "rg-worked-vitae" (point 5 keeps every mention) and the demo Extraction and its step that pin it, over exactly the versions live RG holds, and nothing else (seed/rg/rg-derived/rg-extraction-skill): `just seed-rg-extraction-skill <email> <RG project ID>`; asks for the password.
seed-rg-extraction-skill email project_id *flags:
    uv run --directory server dmw-seed-processes --project-id {{project_id}} --email {{email}} --server {{origin}} --seed-directory seed/rg/rg-derived/rg-extraction-skill {{flags}}

# Move RG's two extraction Workflows to the checked draft file (threads.md T-3b): the skill "rg-extraction-profile" (invented example, check before submit), the profile's extract step with its own agent instructions (added), and the demo Extraction and its step, which pin the library's new extract prompt, over exactly the versions live RG holds, and nothing else (seed/rg/rg-derived/rg-extraction-draft). Run after the deploy that brings the library's prompt: `just seed-rg-extraction-draft <email> <RG project ID>`; asks for the password.
seed-rg-extraction-draft email project_id *flags:
    uv run --directory server dmw-seed-processes --project-id {{project_id}} --email {{email}} --server {{origin}} --seed-directory seed/rg/rg-derived/rg-extraction-draft {{flags}}

# Move one RG project's modelling conventions to the RG seed's (seed/rg/rg-derived/rg-conventions-update: F165, a register form that matches a taxonomy concept means reuse, and the mappings AL-3 accepts), and nothing else: `just seed-rg-conventions-update <email> <RG project ID>`. It stops before writing anything if the project holds the conventions at another version than the one it replaces; asks for the password.
seed-rg-conventions-update email project_id *flags:
    uv run --directory server dmw-seed-processes --project-id {{project_id}} --email {{email}} --server {{origin}} --seed-directory seed/rg/rg-derived/rg-conventions-update {{flags}}

# Add RG's own module "RG extension", which declares the rgx: namespace, to one RG project, and nothing else (seed/rg/rg-derived/rg-extension-namespace): `just seed-rg-extension-namespace <email> <RG project ID>`. It stops before writing anything if the project holds the module at another version; asks for the password.
seed-rg-extension-namespace email project_id *flags:
    uv run --directory server dmw-seed-processes --project-id {{project_id}} --email {{email}} --server {{origin}} --seed-directory seed/rg/rg-derived/rg-extension-namespace {{flags}}

# Give one RG project its own copies of the Workflows, steps, tools and prompt in the DMW library that only RG uses, and nothing else (seed/rg/library-move, stage 1 of the library boundary): `just seed-rg-library-move <email> <RG project ID>`. Every item is new; where the project's merge rules keep executable changes from their author, its tool waits in Reviews for a second curator who curates kind tool (reviews.md R-2); run it again after that approval to merge; asks for the password.
seed-rg-library-move email project_id *flags:
    uv run --directory server dmw-seed-processes --project-id {{project_id}} --email {{email}} --server {{origin}} --seed-directory seed/rg/library-move {{flags}}

# Move one RG project's modelling demo onto its own "Propose the model change" prompt, after seed-rg-library-move, and nothing else (seed/rg/rg-derived/rg-library-move-demos): `just seed-rg-library-move-demos <email> <RG project ID>`. It stops before writing anything if the project holds the demo's step or Workflow at another version; asks for the password.
seed-rg-library-move-demos email project_id *flags:
    uv run --directory server dmw-seed-processes --project-id {{project_id}} --email {{email}} --server {{origin}} --seed-directory seed/rg/rg-derived/rg-library-move-demos {{flags}}

# Remove one RG project's "Render the regests" Workflow, step and tool, and nothing else (seed/rg/render-retirement, document-view.md package 4): `just seed-rg-render-retirement <email> <RG project ID>`. The tool's removal waits in Reviews for a second curator (reviews.md R-2); run it again after that approval to merge; asks for the password.
seed-rg-render-retirement email project_id *flags:
    uv run --directory server dmw-seed-processes --project-id {{project_id}} --email {{email}} --server {{origin}} --seed-directory seed/rg/render-retirement {{flags}}

# Walk the app headless on disposable, seeded DMW stacks as fleet jobs: `just sandbox walk <walk.json>...` submits one job per walk file (`--commit REV`, default HEAD; `--dry-run` prints the jobs), waits, and copies each job's shots, logs and summary into .local/sandbox.results (scripts/sandbox_runner/README.md).
[windows]
[positional-arguments]
sandbox *arguments:
    #!python
    # PowerShell would parse the arguments again, so Python forwards each one as given.
    import subprocess, sys
    sys.exit(subprocess.call([sys.executable, "scripts/sandbox.py", *sys.argv[1:]]))

[unix]
[positional-arguments]
sandbox *arguments:
    python scripts/sandbox.py "$@"

# Build the first-party wheels tools pin (scripts/tool_wheels.toml) from Git, with your SSH, into the connector's find_links folder; tool installs get no SSH (security H-2).
tool-wheels *flags:
    {{script}} scripts/tool_wheels.py {{flags}}

# Fetch an embedding model once into the connector's model folder, for tools that run it on this PC without network (README "Vector search"). Default: the embedding package's default model.
embedding-model-fetch model="" revision="main": tool-wheels
    uvx --python {{model_fetch_python}} --find-links "{{local / "wheels"}}" --from "embedding=={{embedding_package_version}}" --with "huggingface-hub=={{huggingface_hub_version}}" embedding model fetch --model-cache "{{local / "connector-data" / "models"}}" --model-revision {{revision}} {{ if model == "" { "" } else { "--model-id " + model } }}

# Build the connector.
connector-build:
    npm --prefix connector run build

# Show the connector's pairings, and each agent and API route: ready, not installed, not logged in or missing its key.
connector-status: connector-build (_connector "status")

# Check an API key with its provider through GTA (free), then store it in the OS keychain, e.g. `just connector-key openai`.
connector-key name: connector-build (_connector "keys set " + name)

# What each agent and API model can do, with the source of every fact.
connector-capabilities: connector-build (_connector "capabilities list")

# Refresh one route by hand: an agent opens one session; an API route lists again, or probes one model (may be billed).
connector-probe route model="": connector-build (_connector "capabilities probe " + route + " " + model)

# Sign an agent in with its own login, in the dedicated profile its turns use, e.g. `just connector-login claude-code`.
connector-login agent: connector-build (_connector "agents login " + agent)

# Pair this PC's connector with the app; approve it in the browser. `just connector-pair --no-browser` only prints the page.
connector-pair *flags: connector-build (_connector "pair " + origin + " --label dmw-local " + flags)

# Run the connector in this terminal so Threads can use your agents (Ctrl+C stops it).
connector-run: connector-build (_connector "run --server " + origin)

# Delete this PC's connector key for the app from the OS keychain.
connector-forget: (_connector "forget --server " + origin)

# Show each tool version that waits to run on this PC for the first time (author, reviewers, dependencies) and approve or decline it.
connector-approve-tool: connector-build (_connector "tools approve --server " + origin)

# ---------------------------------------------------------------- maintain

# Local ResearchSpace on QLever. Opt-in; never part of check. rs-down deletes trial data.
rs-up:
    uv run --directory tools/researchspace-config python -m dmw_researchspace.prepare ../../.local/researchspace
    uv run --directory tools/researchspace-config python -m dmw_researchspace.identity prepare ../../.local/researchspace
    docker compose -f compose.researchspace.yml up --detach hydra
    uv run --directory tools/researchspace-config python -m dmw_researchspace.identity register ../../.local/researchspace
    docker compose -f compose.researchspace.yml up --detach

rs-down:
    docker compose -f compose.researchspace.yml down --volumes --remove-orphans

# Reload generated preferredLabels without restarting QLever, Hydra or the save gateway.
rs-restart:
    docker compose -f compose.researchspace.yml restart researchspace

# Disposable real export targets (not part of check). Down removes their data.
qlever-up:
    docker compose -f compose.exchange.yml up --detach qlever

qlever-down:
    docker compose -f compose.exchange.yml rm --stop --force --volumes qlever
    docker volume rm dmw-exchange_qlever-data

# Build the official NRESE Dockerfile from the upstream OWL-RS repository at the pinned commit, and only there, naming that commit as its revision (`/version`'s `build_revision`, which the server's NRESE child checks) and the CPU level it is built for: x86-64-v3 (AVX2), performance first; NRESE refuses, in its own words, to start on a CPU without it.
nrese-build:
    docker build --build-arg CARGO_BUILD_JOBS={{ if workers == "" { "4" } else { workers } }} --build-arg NRESE_BUILD_REVISION={{nrese_commit}} --build-arg NRESE_TARGET_CPU={{nrese_target_cpu}} --label dmw.nrese-artefact={{nrese_commit}} -t {{nrese_image}} "{{nrese_source}}#{{nrese_commit}}"

nrese-up $DMW_NRESE_IMAGE=nrese_image:
    docker compose -f compose.exchange.yml up --detach nrese

nrese-down:
    docker compose -f compose.exchange.yml rm --stop --force --volumes nrese
    docker volume rm dmw-exchange_nrese-data

# Run every test and check, as CI does.
check: check-leaves

# The static checks: the one list of `just check` checks. Without DMW_TEST_MONGO_URL the server tests skip MongoDB tests. A builder's `just gate` runs them all in its static lane; a full gate leaves the server-test leaf to its server shards; everything else runs them through `just check-leaves`. `check-generated` runs first: the web's and the connector's typechecks read what it generates, so a stale generated file is named first, with its patch, not hidden behind their errors. The leaves in `[group('quick')]` take seconds and need no installed packages: a builder's `just gate` runs them on this PC before it submits anything (scripts/gate_runner/cli.py).
[private]
_static-checks: check-generated check-core-boundary check-tool-sdk check-agents-size check-file-size check-line-length check-typing-escapes check-test-waits check-fleet-scripts check-production-host check-provisional check-scripts-types check-one-owner check-regest-view-pin check-process-model check-json-layout check-model-wording check-distribution check-server-static check-server-tests check-web check-connector check-tools check-code-map

# Each static check once, in its order, without stopping at a failure: each one's exit code, then a table; fails if any failed, or if the tree changed during the run (scripts/check_leaves.py, scripts/tree_guard.py). A check that passed for this exact tree is skipped (scripts/static_passes.py); `just check-leaves --no-reuse` runs them all.
check-leaves *flags:
    python scripts/tree_guard.py run -- python scripts/check_leaves.py {{flags}}

# The static checks' former name, kept for the docs and habits that use it.
alias check-except-server-tests := check-leaves

# DMW: helpers can't run /verify (2026-10-20); this runs its §1–2.
# Verify before a commit: one live Claude Code and one live Codex turn right after the connector build, so a missing configuration or login stops it at once (dedicated logins from `just connector_data=<folder> verify`, default DMW_CONNECTOR_DATA_DIRECTORY, else the shared checkout's, also from a package worktree); every check of `just check` but the database-free server suite, which every gate runs (a builder's in its static lane, a full gate's in its server lane), skipping a leaf that passed for this exact tree (`just verify --no-reuse` or `just verify "<tests>" --no-reuse` reruns the included leaves); the server tests at `tests` (paths under server/, space-separated) against a disposable MongoDB stack of their own, started and removed around them (scripts/mongo_search.py run). It fails if the tree changed during the run (scripts/tree_guard.py).
verify tests="" *flags:
    python scripts/tree_guard.py run -- just {{ if workers == "" { "" } else { "workers=" + quote(workers) } }} {{ if connector_data == "" { "" } else { "connector_data=" + quote(connector_data) } }} _verify {{ if tests == "--no-reuse" { if flags == "" { "no-reuse" } else { error("just verify has one option, --no-reuse") } } else if tests =~ '^-' { error("just verify's one option is --no-reuse, alone or after the test paths") } else if flags == "" { "reuse" } else if flags == "--no-reuse" { "no-reuse" } else { error("just verify has one option, --no-reuse") } }} {{ quote(if tests == "--no-reuse" { "" } else { tests }) }}

# The static checks run through check_leaves.py, not as dependencies, so a leaf that passed for this tree can be skipped; it stops at the first failure, as just does.
[private]
_verify reuse tests="": connector-build _live-turns
    python scripts/check_leaves.py --stop-at-first-failure --without-server-tests {{ if reuse == "no-reuse" { "--no-reuse" } else { "" } }}
    {{ if tests == "" { "" } else { "python scripts/mongo_search.py run --owner verify dmw-verify-" + uuid() + " uv run --directory server pytest " + (if workers == "" { "" } else { "--numprocesses=" + workers + " --dist=loadgroup " }) + tests } }}

# Only the live turns get the variable: the server refuses an unknown DMW_ variable, so the checks must not.
[private]
_live-turns $DMW_CONNECTOR_DATA_DIRECTORY=connector_data:
    node scripts/verify/live_acp_turn.mjs connector claude-code {{quote(connector_config)}}
    node scripts/verify/live_acp_turn.mjs connector codex {{quote(connector_config)}}

# The gate before a push, on clean snapshots of HEAD (it fetches origin/v2 first, and refuses when it can't; a gate whose HEAD lacks origin/v2 checks HEAD merged onto it; `--purpose merge` refuses such a HEAD): one fleet job for each lane, waited for together; it fails if any lane fails (scripts/gate.py; lanes in scripts/gate_runner/plan.py, jobs in fleet.py; CLI from FLEET_CLI or PATH, owned by FLEET_OWNER). Without `--purpose`, a builder's gate: the static lane (every static check, the database-free server tests included, none reused), the server tests the change mirrors against a disposable in-memory MongoDB, and the stages its paths select at the tip (the exchange test, the packaged install, the tray). `--tests PATH ...` runs only those server tests and `--stages LANE ...` only those stage lanes (`STAGE_LANES` in plan.py), each its own fleet job after the quick checks, so a builder can measure one. `--purpose build` (a builder's L3 proof) or `--purpose merge --decides "<batch> at <tip>"` (the integrator's and orchestrator's batch, merge and deploy gates) runs a full gate: the static checks; the server suite as its declared shards (`SHARDS` in plan.py), each its own job against its own disposable databases in parallel workers, and the exchange test against the exchange stack (a host without the pinned NRESE image builds it once, `just nrese-build`), failing if a database or exchange test is skipped (`--workers N`); `just check-visible-ids` (P-I) and `just check-run-follow` in the same lane; and `just test-connector-install-linux` and `just check-tray` when the change touches them. A merge gate's jobs carry the fleet's merge-gate priority class.
# `--dry-run` prints the set. `just gate --plan` starts nothing: it prints HEAD's change level against origin/v2 (L0-L3, `--raise L3 --reason TEXT` raises it), its L3 triggers and what the level asks (scripts/gate_runner/levels.py; path risks in scripts/code_map.toml `[risks]`), then the lanes each gate runs and their deadlines. A test that passed above two thirds of its time limit is named in the summary, a warning (gate_runner/outcomes.py). Each option arrives intact, so a `--decides` text may hold spaces. `--local` runs the lanes here, one after another (never `--purpose merge`); so does a gate whose coordinator can't be reached, never one the fleet holds back.
# The lanes go to the fleet as one set (scripts/gate_runner/fleet_set.py), owned by FLEET_OWNER or the T3 thread: the same commit and options make the same set, so `just gate` again re-attaches to the lanes already queued or reports their end (`--again` asks anew). After a lane failed, `--confirm <failed job>` (once per lane, same commit and options) asks anew with that lane run on another host than the one it failed on, a repair the fleet admits (its spec 12; gate_runner/confirm.py). `--deadline MINUTES` bounds each lane's run, `--start-deadline MINUTES` its wait in the queue; the fleet keeps both, and the waiter cancels nothing, at its own end or on an interrupt (`fleet cancel set:ID` stops a gate). Each lane tracks this worktree's refs/worktree/dmw-gate, which the gate moves to the commit it gates: the fleet marks the worktree's older gates stale, and the gate cancels them, except commits its owner file records as `[[proofs]]` (gate_runner/supersede.py). A merge gate's first failed lane stops the rest.
# A lane whose host's Docker doesn't answer the fleet's check in time (exit 125) runs again on another host, or on its only one, twice at most (gate_runner/declared.py). It is pending meanwhile, not failed, so its set goes on, and the waiter names the job, the host it left and why (moved_jobs.py). `--confirm` of a lane that failed after such a move leaves out only the host it failed on last.
# `just gate --proof PATH ...` is a red proof without a worktree: those tests of HEAD (paths from the repository root under server/tests/, connector/ or frontend/, `::test` allowed; a package's whole list at once) laid on the unchanged code (`--at COMMIT`, default origin/v2) as a commit made with `git commit-tree` under refs/proofs/<checkout>/<commit>, run as one small fleet job (beside a MongoDB stack when it names server tests) and the ref deleted once the job has ended; it passes when each named test ran and failed on its own, and fails on a pass, a skip, a load, collection or setup error, or a test it can't find (scripts/gate_runner/proof.py, proof_run.py). `--at COMMIT` alone gates that commit instead of HEAD.
# `just gate --stages static` runs the existing static checks without database-free server tests. It is a selected check, not a full gate. Named stages take a `--purpose`, so one lane can run as a merge gate or a builder's L3 proof; named `--tests` take none. Default builder and merge gates retain their complete existing plans.
# Each run writes gate-phases.json (each phase's times and process-tree CPU seconds, mongod's memory samples, each container's peak memory and CPU, and Docker's oom and die events) and its JUnit report to its results: the fleet job's, or .local/gate.results here. A MongoDB that dies, or any container killed for memory, stops the server tests at once.
# Gates run side by side: each run has its own ID (dmw-gate-<hex>) naming and labelling its containers, volumes and network, its own ports, and a snapshot slot (.local/gate, then gate-2, ...); it removes only what carries its ID.
[windows]
[positional-arguments]
gate *options:
    #!python
    # PowerShell would parse the options again, so Python forwards each one as given.
    import subprocess, sys
    sys.exit(subprocess.call([sys.executable, "scripts/gate.py", *sys.argv[1:]]))

# The gate on Linux and macOS: the shell forwards each option as given.
[unix]
[positional-arguments]
gate *options:
    python scripts/gate.py "$@"

# List gate runs older than a few hours whose labelled Docker resources outlived them, and remove them after confirmation (--yes to skip it, --older-than HOURS).
gate-clean *options:
    python scripts/gate_clean.py {{options}}

# A package worktree's life (scripts/worktrees.py, BV-11): `just wt new <package> --owner "<who, by thread>" --expires YYYY-MM-DD` makes .local/wt/<package> on wt/<package> from origin/v2 with its owner file and installs nothing, keeping `<package>.scratch` and `<package>.logs` folders made before it; `just wt retire <package>...` lists what would move, one line a tree, and acts only with --yes: Lords takes back its own copies (`lords uninstall --place`) only once the guards pass without them, the guards run again before the move, and a copy Lords keeps, or no answer, refuses the retire; it acts only when nothing in it could be lost (merged into origin/v2 by content, reflogs included; index and tree clean; nothing ignored but build folders; no other repository, link or lock); it moves the tree and what's beside it to .local/wt-retired and keeps the branch; `just wt purge` removes what was retired before the retention (`--days`, its default in the script), after the same guards, dry run unless --yes, and finishes a purge that stopped part way under them (`--finish <package>` for one); `just wt tidy` retires expired, merged packages, beginning none after 20 minutes, and purges one due (a scheduled run calls `just wt tidy`; anyone may also call it; beside a `just wt new` Lords can refuse the retire, TR-334, and the next run takes the tree); `just wt list --stale` names what a checkup should retire.
[windows]
[positional-arguments]
wt *arguments:
    #!python
    # PowerShell would parse the arguments again, so Python forwards each one as given.
    import subprocess, sys
    sys.exit(subprocess.call([sys.executable, "scripts/worktrees.py", *sys.argv[1:]]))

# A package worktree's life on Linux and macOS: the shell forwards each argument as given.
[unix]
[positional-arguments]
wt *arguments:
    python scripts/worktrees.py "$@"

# Start the cloud CI for a branch by hand, only when someone needs it (just check is local).
ci-cloud branch="v2":
    gh workflow run server.yml --ref {{branch}}
    gh workflow run connector.yml --ref {{branch}}
    gh workflow run frontend.yml --ref {{branch}}
    gh workflow run api-schema.yml --ref {{branch}}

# Check that every action the CI workflows use exists on GitHub (needs gh and network).
check-ci:
    python scripts/check_workflow_actions.py

# Check in a browser that every edge of a Workflow graph ends on its ports and stays on the canvas, also loaded while hidden, in a scaled host and in the editor (`?mode=edit`), for a stored Workflow or a fictional one (`fixture:dense-32`; frontend/scripts/check-graph-ports.mjs); needs the app running and DMW_CHECK_EMAIL, DMW_CHECK_PASSWORD of an account with fictional data.
check-graph-ports workflow project="" $DMW_CHECK_ORIGIN=origin:
    node frontend/scripts/check-graph-ports.mjs {{quote(workflow)}} {{project}}

# Write docs/code-map.md: what lives where, what may depend on what, and who owns it (scripts/code_map.py); and the catalogue of shared UI parts in frontend/docs/ui-primitives.md (scripts/ui_catalogue.py).
code-map:
    python scripts/code_map.py

# Fail if a package lacks its purpose statement or docs/code-map.md or the UI parts catalogue is stale (run `just code-map`).
[group('quick')]
check-code-map:
    python scripts/code_map.py --check

# Fail if a tool SDK file changes without a new SDK version, or a version recorded on origin/v2 is changed or removed (server/src/dmw/threads/tool_runs/sdk/tool-sdk.lock.toml; `python scripts/check_tool_sdk.py --record` records a new version).
[group('quick')]
check-tool-sdk:
    python scripts/check_tool_sdk.py

# Fail if the server, connector or web app name a feature-specific library or model, or if one project's genre words gain a use in a folder of DMW's code, tests or tooling (scripts/core_boundary.toml; counts in scripts/core_boundary_baseline.toml, `python scripts/check_core_boundary.py --tighten` records lower ones).
[group('quick')]
check-core-boundary:
    python scripts/check_core_boundary.py

# Fail if a local AGENTS.md (kept outside the repository) passes 200 lines: every agent reads it whole (Johannes, 26 Oct 2026); passes without one.
[group('quick')]
check-agents-size:
    python scripts/check_agents_size.py

# Fail if a hand-written file passes 500 lines (Python anywhere, the web app's and the connector's TypeScript and CSS; the table in scripts/check_file_size.py) or a file over the limit grows (scripts/file_size_baseline.toml lists today's); from 450 lines it names the files this branch changed and asks for a split by job (`python scripts/check_file_size.py --near` lists every one).
[group('quick')]
check-file-size:
    python scripts/check_file_size.py

# Fail if a web app file gains a line longer than Prettier's print width (frontend/.prettierrc.json): a long string or comment it can't wrap (scripts/check_line_length.py; scripts/line_length_baseline.toml lists today's).
[group('quick')]
check-line-length:
    python scripts/check_line_length.py

# Product typing escapes may only shrink (scripts/typing_escapes_baseline.toml).
check-typing-escapes:
    python scripts/check_typing_escapes.py

check-test-waits:
    python scripts/check_test_waits.py

# Fail if a script the fleet runs on a Linux host doesn't parse (`sh -n` on scripts/fleet/*.sh), so a quote slip fails here and not in every Linux fleet job.
[group('quick')]
check-fleet-scripts:
    python scripts/check_fleet_scripts.py

# Fail if a tracked file names the production server outside the one allowlist, scripts/production_host.toml (documentation, project data and the list itself): tests, scripts and walks run against a DMW on this PC, and a deploy recipe takes the server as an argument (F144).
[group('quick')]
check-production-host:
    python scripts/check_production_host.py

# Fail if code marks a decision built before its acceptance in words instead of citing its row in docs/provisional-register.toml, cites an ID that is not open there, or an open row is cited nowhere (scripts/check_provisional.py). Bare Python and Git.
[group('quick')]
check-provisional:
    python scripts/check_provisional.py

# Type-check scripts/ with the server's mypy settings, once as Windows and once as Linux, so each `sys.platform` branch is checked where it runs (BV-13).
check-scripts-types:
    uv run --directory server mypy --platform win32 ../scripts
    uv run --directory server mypy --platform linux ../scripts

# Fail if a rule with one owner is written again: a process ontology IRI or alignment outside dmw-process.ttl and its loaders (V5), a Docker container, volume or network labelled outside docker_labels.py (batch 19), a script's Docker command run outside docker_command.py (M7), a child environment outside the connector's childProcess/, a second SPARQL SERVICE guard, a private split view, layout state or work-starting modal in the web app (WA-13), or, from the workflow design's reuse rules, abbreviation expansion outside the expand tool, slice selection outside content/ontology/slice/, example ranking outside the embedding package's adapter, or check ordering outside the check engine (scripts/one_owner_reuse.py; scripts/one_owner_baseline.toml lists today's).
[group('quick')]
check-one-owner:
    python scripts/check_one_owner.py

# Fail unless frontend/src/vendor/regest-view is exactly the pinned commit of the shared regest view's repository (HisQu/fco-viewer, M4 P7): change the view there, then `just regest-view pin <commit>`. Offline: the folder's Git tree ID against frontend/src/vendor/regest-view.pin.toml (scripts/regest_view_pin.py). Bare Python and Git.
[group('quick')]
check-regest-view-pin:
    python scripts/regest_view_pin.py check

# Move the shared regest view's pin: `just regest-view pin <commit>` vendors HisQu/fco-viewer's dmw-view/src at that commit (`--repository <URL or path>` for another clone, such as a branch to try before it lands) and records it; the commit's diff is the view's change (scripts/regest_view_pin.py).
[windows]
[positional-arguments]
regest-view *arguments:
    #!python
    # PowerShell would parse the arguments again, so Python forwards each one as given.
    import subprocess, sys
    sys.exit(subprocess.call([sys.executable, "scripts/regest_view_pin.py", *sys.argv[1:]]))

# The shared regest view's pin on Linux and macOS: the shell forwards each argument as given.
[unix]
[positional-arguments]
regest-view *arguments:
    python scripts/regest_view_pin.py "$@"

# Fail if DMW's process model and its ontology drift apart: a process concept in code with no dmwp: term, a term with no meaning in code (Johannes, 28 Oct; V22; today's gaps in the test's baseline beside it), or code or a seed naming a dmwp: term the vocabulary doesn't declare (V15). File reads only, no database.
check-process-model:
    uv run --directory server pytest --quiet -p no:cacheprovider tests/content/process/graph/test_process_model_terms.py tests/content/process/graph/test_process_vocabulary.py::test_no_code_or_seed_names_a_term_the_vocabulary_does_not_declare

# Fail if a JSON file Git tracks or would track (on a working tree, a new file before its `git add`) is not in the readable layout (Q-133; exclusions with reasons in scripts/json_layout.toml). `--fix` rewrites them. Bare Python, the layout's writer read from the server's source.
[group('quick')]
check-json-layout *options:
    python scripts/check_json_layout.py {{options}}

# Fail if a text people read says a bare "model" (rule.dmw-say-which-model): the web app's locale texts and help articles, and the seed items' names, descriptions, instructions and input labels (frontend/scripts/check-model-wording.mjs; today's in frontend/scripts/model-wording-baseline.json, which only shrinks). `--list` prints each. Plain Node, no installed packages.
[group('quick')]
check-model-wording *options:
    node frontend/scripts/check-model-wording.mjs {{options}}

# Check that the source release contains platform code and loadable library data only.
[group('quick')]
check-distribution:
    python scripts/package_platform.py --check

# Build the platform source zip without project packages (docs/distribution.md).
package-platform output=".local/dmw/platform.zip":
    python scripts/package_platform.py --output "{{output}}"

# Build a release of the connector for this PC's system into a folder a server offers (docs/connector-release.md RE-2), with no secret: on Windows the tray, which trusts DMW's updater key from tauri.conf.json, and its installer, which Windows warns about at install; on Linux or macOS that system's package and the install script (RE-7). Offered for download only until `just connector-release-sign` signs it; then copy its version folder and `current` into the server's connector-releases/.
connector-release folder=(local / "connector-releases") *flags:
    node connector/packaging/tray/scripts/build-release.mjs {{quote(folder)}} {{flags}}

# Sign a built release's update files with DMW's updater key on the PC that holds it, and write its latest.json once every signature checks against the key the trays trust (docs/connector-release.md RE-2): `just connector-release-sign <folder>/<version>`.
connector-release-sign version_folder *flags:
    node connector/packaging/tray/scripts/sign-release.mjs {{quote(version_folder)}} {{flags}}

# DMW's connector updater key on this PC (docs/connector-release.md RE-1): `generate` once, `public-key`, `backup --to <ssh host>`.
connector-updater-key *arguments:
    node connector/packaging/tray/scripts/updater-key.mjs {{arguments}}

# Lint, format check, types, import rules and tests of the server.
check-server: check-server-static check-server-tests

# Lint, format check, types and import rules of the server.
check-server-static:
    uv run --directory server ruff check
    uv run --directory server ruff format --check
    uv run --directory server mypy
    uv run --directory server lint-imports

# The server tests; the MongoDB tests run only with DMW_TEST_MONGO_URL set.
check-server-tests:
    uv run --directory server pytest {{ if workers == "" { "" } else { "--numprocesses=" + workers + " --dist=loadgroup" } }}

# Type check, lint, format, tests, wording checks and build of the web app: separate leaves, so the gate's static lane runs them side by side (scripts/gate_runner/static_checks.py).
check-web: check-web-types check-web-lint check-web-format check-web-tests check-web-maintainability check-web-build

check-web-types:
    npm --prefix frontend run typecheck

check-web-lint:
    npm --prefix frontend run lint

# Fail unless the web app's code is as Prettier writes it (frontend/.prettierrc.json and .prettierignore); `just format-web` rewrites it so.
check-web-format:
    npm --prefix frontend run format:check

# Rewrite the web app's code as Prettier writes it: the one command behind check-web-format.
format-web:
    npm --prefix frontend run format

check-web-tests:
    npm --prefix frontend run test

check-web-maintainability:
    npm --prefix frontend run check:maintainability
    npm --prefix frontend run i18n:stale -- --summary

check-web-build:
    npm --prefix frontend run build

# Check in a browser that two Threads in two tab groups both stay in view: nothing around a tab's page is scrolled by code (F90, F45, TR-B3-02; frontend/scripts/check-tab-frames.mjs); needs the app running, DMW_CHECK_EMAIL and DMW_CHECK_PASSWORD of an account with fictional data, and DMW_CHECK_CA for an https origin with its own root.
check-tab-frames thread beside project="" $DMW_CHECK_ORIGIN=origin:
    node frontend/scripts/check-tab-frames.mjs {{quote(thread)}} {{quote(beside)}} {{project}}

# Check in a browser that the Run's log follows its end only while the reader is at the end, as T3 Code's chat does (#204, #209 4.2; frontend/scripts/check-run-follow.mjs); needs no app: the real log runs on fictional entries. A full gate runs it in its visible-ids lane.
check-run-follow: check-browser
    node frontend/scripts/check-run-follow.mjs

# The fleet owner installed playwright-core 1.64.1's Chromium system libraries on khaleesi-wsl, and no job runs `install-deps` (it needs root): tell the fleet owner before the pin moves past 1.64.x, since the list may change.
# The headless Chromium the web app's pinned playwright-core installs (`chromium-headless-shell`), once per PC; the browser checks use it, CHECK_CHROMIUM names another.
check-browser:
    npm --prefix frontend exec -- playwright-core install chromium-headless-shell

# P-I (F94), also a phase of `just gate`: the main pages, headless on a fictional world (a disposable MongoDB, the web dev server on free ports), show no raw IDs, hashes or URNs beyond frontend/scripts/visible-ids-baseline.json; `--list` prints each, `--shots <folder>` saves screenshots in English and German.
check-visible-ids *flags: check-browser
    python scripts/mongo_search.py run --owner visible-ids dmw-visible-ids-{{uuid()}} uv run --directory server python -m tests.e2e.visible_text_world {{flags}}

# Type check, lint, tests, provider boundary and build of the connector.
check-connector:
    npm --prefix connector run check

# Tests and lints of the connector's tray (Rust, ADR-0036); a stand-in connector executable takes the real one's place. The release signatures' checks run with Tauri's own signer (docs/connector-release.md RE-5); on Windows, the installer's stop hook runs first (test-tray-installer-hooks).
check-tray $CARGO_TARGET_DIR=cargo_target: test-tray-installer-hooks
    node connector/packaging/tray/scripts/stand-in-connector.mjs
    npm --prefix connector/packaging/tray ci --no-audit --no-fund
    node --test connector/packaging/tray/scripts/release-signatures.test.mjs
    cargo test --manifest-path connector/packaging/tray/src-tauri/Cargo.toml
    cargo clippy --manifest-path connector/packaging/tray/src-tauri/Cargo.toml --all-targets -- -D warnings

# The release signing, end to end: a throwaway key in a temporary folder, deleted on exit, signs a stand-in installer that is checked as the tray's updater checks it (O-5).
test-tray-update-signing:
    bash connector/packaging/tray/scripts/test-update-signing.sh

# The installer's stop hook, end to end (#294): windows/hooks.nsh, compiled by the NSIS the pinned Tauri CLI uses, ends this installation's stand-in tray and connectors at install and uninstall, and no other installation's; a folder with a space or not there yet works. No registry, no shortcut, no window; it stops only what it started.
[windows]
test-tray-installer-hooks:
    powershell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File connector/packaging/tray/scripts/test-installer-hooks.ps1

# The installer exists only on Windows.
[unix]
test-tray-installer-hooks:
    @echo "test-tray-installer-hooks: the installer is Windows-only; nothing to check here."

# The Linux packaged connector end to end (RE-7): build HEAD's release in a limited container (or use `folder`), install and pair on a clean PC, run a real library Python tool through its own runtime, upgrade and remove it. Needs Docker; owned resources go on exit; time and cgroup memory peaks are printed.
test-connector-install-linux folder="":
    bash connector/packaging/unix/test-install-linux.sh {{ if folder == "" { "" } else { quote(folder) } }}

# Build the connector as one executable (connector/dist-sea/); the release job builds the tray and installer around it (docs/connector-release.md).
package-connector:
    npm --prefix connector run package

# Lint, types and tests of the reviewed tools in tools/, one recipe each: the gate runs each as a phase of its own.
# A tool with its own uv.lock syncs its environment first, whatever UV_NO_SYNC says, so a fresh one has its dev tools; none of these environments is one a running server uses.
check-tools: check-tool-researchspace-config check-tool-rg check-tool-annual-reports check-tool-text-corpus check-tool-nrese-check-ab check-tool-ontology-slice-eval

# The server runs this tool from its .venv (scripts/local_setup.py), so its checks sync one of their own, under .local where no source scan looks.
check-tool-researchspace-config $UV_PROJECT_ENVIRONMENT=(justfile_directory() / ".local" / "check-environments" / "researchspace-config"):
    uv sync --directory tools/researchspace-config --locked
    uv run --directory tools/researchspace-config ruff check
    uv run --directory tools/researchspace-config ruff format --check
    uv run --directory tools/researchspace-config mypy
    uv run --directory tools/researchspace-config pytest

check-tool-rg:
    uv run --directory tools/rg --project ../../server ruff check
    uv run --directory tools/rg --project ../../server mypy
    uv run --directory tools/rg --project ../../server lint-imports --no-cache
    uv run --directory tools/rg --project ../../server pytest

check-tool-annual-reports:
    uv sync --directory tools/annual-reports --locked
    uv run --directory tools/annual-reports ruff check
    uv run --directory tools/annual-reports mypy
    uv run --directory tools/annual-reports --project ../../server lint-imports --no-cache
    uv run --directory tools/annual-reports pytest

check-tool-text-corpus:
    uv sync --directory tools/text-corpus --locked
    uv run --directory tools/text-corpus ruff check
    uv run --directory tools/text-corpus ruff format --check
    uv run --directory tools/text-corpus mypy
    uv run --directory tools/text-corpus --project ../../server lint-imports --no-cache
    uv run --directory tools/text-corpus pytest

check-tool-nrese-check-ab:
    uv run --directory tools/nrese-check-ab --project ../../server ruff check
    uv run --directory tools/nrese-check-ab --project ../../server ruff format --check
    uv run --directory tools/nrese-check-ab --project ../../server mypy
    uv run --directory tools/nrese-check-ab --project ../../server lint-imports --no-cache
    uv run --directory tools/nrese-check-ab --project ../../server pytest

check-tool-ontology-slice-eval:
    uv run --directory tools/ontology-slice-eval --project ../../server ruff check
    uv run --directory tools/ontology-slice-eval --project ../../server ruff format --check
    uv run --directory tools/ontology-slice-eval --project ../../server mypy
    uv run --directory tools/ontology-slice-eval --project ../../server lint-imports --no-cache
    uv run --directory tools/ontology-slice-eval --project ../../server pytest

# Run every offline generator into a temp folder and fail if a committed generated file differs (GTA is left out: it needs SSH).
check-generated:
    python scripts/check_generated.py

# Delete the local database and data; keeps configuration, images and caches.
[confirm("Delete DMW's local database, content repositories and connector data? [y/N]")]
reset-local-data:
    uv run --project server python scripts/local_setup.py reset-local-data

# ---------------------------------------------------------------- corpora (tools/)

# Convert v1's RG JSON into a corpus for import (tools/rg/README.md).
rg-convert source_directory output_directory=(justfile_directory() / ".local" / "rg-import"):
    uv run --directory tools/rg --project ../../server python -m dmw_rg.convert --source-directory "{{join(invocation_directory_native(), source_directory)}}" --output-directory "{{join(invocation_directory_native(), output_directory)}}"

# Download the pinned annual reports and convert them into a corpus (tools/annual-reports/README.md).
reports-convert output_directory=(justfile_directory() / ".local" / "annual-reports"):
    uv run --directory tools/annual-reports python -m dmw_ar.fetch --output-directory "{{join(invocation_directory_native(), output_directory)}}/pdf"
    uv run --directory tools/annual-reports python -m dmw_ar.convert --pdf-directory "{{join(invocation_directory_native(), output_directory)}}/pdf" --output-directory "{{join(invocation_directory_native(), output_directory)}}/converted"

# Download a pinned example text corpus (tools/text-corpus/examples/) and convert it with the default or given rules.
text-corpus-convert example output_directory=(justfile_directory() / ".local" / "text-corpus") rules="":
    uv run --directory tools/text-corpus python -m dmw_text_corpus.fetch --example "examples/{{example}}.toml" --output-directory "{{join(invocation_directory_native(), output_directory)}}/{{example}}"
    uv run --directory tools/text-corpus python -m dmw_text_corpus.convert --source "{{join(invocation_directory_native(), output_directory)}}/{{example}}" --output-directory "{{join(invocation_directory_native(), output_directory)}}/{{example}}-converted" {{ if rules == "" { "" } else { "--rules \"" + join(invocation_directory_native(), rules) + "\"" } }}

# ---------------------------------------------------------------- helpers: the variables each program needs

[private]
_server options $DMW_LOCAL_CONFIGURATION_FILE=(local / "dmw.local.toml"):
    uv run {{ if options == "--light" { "--env-file " + quote(light_mode_settings) } else if options == "" { "" } else { error("Unknown option `" + options + "`: the one option is --light.") } }} --directory server dmw-server

[private]
_web $DMW_DEV_SERVER_URL=("http://127.0.0.1:" + server_port):
    cd frontend; npx vite --port {{web_port}}

[private]
_connector command $DMW_CONNECTOR_DATA_DIRECTORY=(local / "connector-data"):
    {{connector}} {{command}} --config "{{connector_config}}"

# Warn about local scratch, labelled Docker resources and old temporary entries; never delete.
check-local:
    python scripts/check_local.py
