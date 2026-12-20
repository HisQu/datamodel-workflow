# Installing the platform and loading projects

An installation starts empty. Installing or starting DMW creates no research project,
corpus, example Thread or ontology. Loading data is a separate, explicit step.

## What ships

`just package-platform` builds a source zip from `scripts/distribution.toml`. The manifest
lists the server, web app and connector sources and their locked build dependencies,
the server and web Dockerfiles, and the DMW standard library as **loadable data** under
`server/seed/library/`. The library is not loaded at startup. Its history preserves the
versions its generic processes pin, including records of where those processes originated.

DMW owns its extendable `dmwt:` and `dmwp:` vocabularies. A research project extends them
in its own namespaces. The platform neither imports a research ontology by default nor
contains project-specific behavior. Its default annotation mapping uses Web Annotation
and PROV-O, with no project ontology.

The zip excludes research projects, corpora, saved project runs, project converters,
ResearchSpace project configuration, local workspaces, credentials and caches. In this
checkout those live under `server/seed/rg`, `server/seed/annual-reports`,
`server/seed/text-corpus`, `server/seed/processes`, and `tools/`. They are separate inputs.
`just check-distribution` checks the manifest; `just check-core-boundary` rejects project
names in platform source, with an error explaining where to move them.

The server image copies `src/`, installs the server wheel, and carries the DMW library under
`seed/library`, which every start installs (ADR-0037). The web image copies the built web
assets. Neither image carries a project's seed data.

## Mail is an installation setting

The platform sends no mail by default (`accounts.email.sender = "none"`). Resend is
optional and belongs to the installation: it brings its own Resend account, a sender
address on a domain verified there, and its own key. `just mail-setup` writes these into
the installation's git-ignored local configuration (the key is read with hidden input and
never printed); `just mail-test <address>` checks them. No sender address or domain is
built into the platform. Without mail, an administrator approves accounts whose email
cannot be verified (components/accounts.md).

## Bare source-package setup

Install Python 3.13, uv, Node.js 24+, npm, just and MongoDB 9.0. Extract the zip, then run
`just install` and `just build`. The zip's small justfile has no project-specific recipes.
The source checkout also offers the guided setup in the root README; stop before loading
an example to keep that installation empty.

Before `just server`, configure the server through `DMW_LOCAL_CONFIGURATION_FILE`
(a local TOML file), or the documented `DMW_` environment variables. For local use:

```toml
[mongo]
connection_url = "mongodb://127.0.0.1:27017"
[content]
# Light mode: SQLite FTS5 search, no mongot. Leave it out for MongoDB Search, the default.
search_engine = "sqlite_fts5"
[accounts]
first_administrator_setup_token = "replace-with-a-new-random-token"
[accounts.session_cookie]
secure = false
[threads.connector_hub]
public_origin = "http://127.0.0.1:5173"
[data.identifiers]
iri_base = "http://127.0.0.1:5173/id"
```

The example runs in light mode, since a plain MongoDB has no MongoDB Search. The default,
MongoDB Search, needs MongoDB as a replica set with its search process, mongot, beside it
(Java, see the root README's "Search and light mode"); the source checkout's `just db-start`
and `just up` start both. With such a MongoDB, drop the `[content]` table and add
`?directConnection=true` to a URL that reaches a replica-set member through a published port.

Generate the setup token with a password manager. Keep the file private and use an
absolute path for `DMW_LOCAL_CONFIGURATION_FILE`. Start your MongoDB, `just server`,
and `just web` in separate terminals. Open `http://127.0.0.1:5173`, create the first
administrator using that token, and sign in. This is a bare installation: there are no
projects. Production deployments also need authenticated MongoDB, HTTPS, secure cookies,
an appropriate public origin and persistent storage: [deploy.md](deploy.md) sets these up on
a server with Docker.

## What a project package is

A project is its own versioned content: ontology extensions, corpus configuration and
documents, bindings, provenance mapping, and any project-specific processes and tools.
Generic processes come from pinned DMW libraries. The project supplies their inputs by
role, rather than adding a special case to platform code.

For now, keep packages in top-level `projects/<name>/` folders or the existing seed
folders. A package follows the seed layout: `items/`, optional `corpus/`, and `seed.json`
for library dependencies, history and saved runs. Keep tools and large source datasets
with that project package or its separate source checkout. Do not put them under platform
`src/` paths. A future HisQu **DMW-data** repository could hold these packages and backup
mirrors. Johannes still has to approve creating it. This change creates no repository.

## Load a project

The server installs the DMW library itself, at every start, in its project "DMW"
([ADR-0037](adr/0037-the-dmw-library-is-part-of-dmw.md)). The server must be running. Use
the signed-in account's email; the loader asks for its password and writes through the HTTP
API. In the source package:

```sh
just load-project projects/example ada.curator@example.invalid Example
```

The development checkout supports the same operation with the existing HTTP loader:

```sh
uv run --no-sync --directory server dmw-seed-processes --project Example --email ada.curator@example.invalid --server http://127.0.0.1:5173 --seed-directory /absolute/path/to/projects/example
```

The folder argument to `dmw-seed-processes` is relative to `server/` unless absolute.
A project's `seed.json` can name its library dependencies; the loader loads those first,
then the project's items and bindings. It names the DMW library as `{"project": "DMW library"}`
without a folder: the server has loaded it. Existing `seed-example-register`, `seed-annual-reports` and
`seed-text-corpus` recipes remain optional project imports in the development checkout.
They are not installation steps.

## Load RG separately

Use the development checkout or obtain the RG package and its tools separately. Follow
the root README's RG step to prepare `RG_data`, then run
`just seed-rg ada.curator@example.invalid`. It loads the library first, stages RG's tool
inputs, imports its sample corpus and bindings, makes the hosted source of Daniel's regest
viewer from the file the seed carries (no GitHub access needed), and replays the saved example
Threads.
`just seed-rg-full` is the explicit full-corpus alternative. Neither runs on installation.

RG builds on Daniel Motz's draft stack; its FCO mapping lives in
`server/seed/rg/provenance-mapping.toml`. After loading, take the project ID printed by the
loader and add this **project setting** to the server's local configuration before
recording new extraction results or dataset releases, then restart the server:

```toml
[data.knowledge.project_provenance_mapping_files]
"<project-id-from-loader>" = "/absolute/path/to/rg/provenance-mapping.toml"
```

This setting applies only to that project ID. Other projects keep the neutral default.
Do not use the installation-wide `provenance_mapping_file` override for RG on a shared
server. Mapping selection is built provisionally, awaiting acceptance. Existing dataset
versions embed their mapping, including `dmw-provenance@1` and `@2`, and remain readable
with byte-stable exports after the default changes (knowledge-data K-3).

## Remaining distribution work

A packaged connector carries the reviewed wheels of `dmw-annual-reports` and `dmw-text-corpus`
(`scripts/tool_wheels.toml` pins each digest) and downloads its pinned uv when a Python tool
first needs it; `embedding` still reaches a PC only as a `just tool-wheels` wheel. The connector
still reserves the internal wheel names `dmw-annual-reports` and `dmw-text-corpus` alongside
`embedding`. An exact-line boundary exception records this
follow-up: make reservations explicit project configuration while preserving failed
installs when an expected local wheel is missing, including transitive dependencies.
Removing the reservations alone would reopen dependency squatting.

GTA is a generic provider adapter, not research data. Its requirement is configurable.
The server image installs the pinned GTA at build time from the deploy archive
(`just deploy-archive`), so a server needs no SSH access. The connector's default still
installs the pinned `git+ssh` dependency from `HisQu/GTA`; a publicly installable, licensed
release is still needed for a PC without that SSH access. Agent routes work independently of GTA. These are packaging follow-ups, not
reasons to include any research project in the platform release.
