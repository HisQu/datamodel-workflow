# Local ResearchSpace configuration (M3-6, M3-13)

The reviewed package `dmw_researchspace` generates ResearchSpace pages, forms and search from
a release's model graphs and shapes, and sets up the local stack's DMW sign-in. `stack/` holds
the QLever store and the ResearchSpace gateway that `compose.researchspace.yml` mounts.

## Generated pages and forms

The reviewed Python package generates pages, resource configurations and Finder entries
for every class in explicitly named model graphs in a release (`.nq` or TriG). Model
term pages stay read-only and link to their containing model graph with "Propose a data
model change in DMW". The TOML configuration contains `label_predicates` and, optionally,
`ui_languages` (BCP 47 tags, most preferred first; default `["en"]`, ResearchSpace's own
default). The generator also discovers model properties declared below `rdfs:label`.
There is no editable type list.

Forms come only from reviewed `sh:NodeShape` targets in repeatable `--shapes-graph`
inputs. Direct predicate paths with `sh:datatype` become text fields; `sh:class` or
`sh:nodeKind sh:IRI` become links to existing resources; `sh:in` becomes choices.
Cardinality, labels and help come from the shapes, with ontology labels/comments as
presentation fallbacks. Constraints such as `sh:pattern` remain server-validated and
editable. Complex paths, `sh:node`, `sh:qualifiedValueShape`, logical constraints and
`sh:sparql` are read-only with reasons. Ambiguous multiple shapes for one class are
refused rather than selecting one silently. New pattern nodes are not created.

Custom literal datatypes such as EDTF use a text control over their lexical value.
Both deletion and insertion reconstruct the literal with SPARQL `STRDT`, retaining
the reviewed datatype. Lexical constraints remain server-validated. `rdf:langString`
is read-only because this control cannot preserve language tags; literal `xsd:anyURI`
is read-only because ResearchSpace treats it as an IRI. Custom typed choice fields
are read-only with an explanation rather than passing an unknown XSD datatype to
ResearchSpace's validator.

Every form requires `--publication`, the dataset version IRI, and persists exactly
`{"type": "sparql", "targetGraphIri": "<publication IRI>"}`. This is the gateway's
publication marker (CP-1/CP-2), not a direct write destination. Classes without reviewed
shapes have no form and show "Correct in DMW" linking to the subject's `/id` IRI.
Optional `--dmw-origin` replaces that link's HTTP(S) origin while keeping its path.

Q-137 (a), M3-9-G1/C15: `--publication` also selects the immutable release to read.
Its named metadata graph must list its members with `dcterms:hasPart`. Every generated
page, form read and resource suggestion, label path and Finder query reads only those
named graphs: each joins `GRAPH <publication> { <publication> dcterms:hasPart ?g }` with
`GRAPH ?g { … }`, so the store's copy of the release metadata selects the graphs and the
query size does not grow with the release. Generation checks the same list.
Ontology model graphs must be listed too; missing membership fails
generation rather than falling back to QLever's union default graph. Ontology module
graphs remain available for labels. Form saves still use the same publication marker.
`rs-gateway` turns every form save into a DMW capture and never forwards it to the store,
and the store refuses app writes to DMW's `/id/` graphs. So a reopened form shows the
release's values; an accepted proposal appears once DMW publishes a new release and its
configuration is generated and installed.
To read an older release, generate and install its configuration with that release's
`--publication`; DMW and the target retain the full history. One installed configuration
selects one release; generation does not delete or rewrite any published data graph.

Shapes are generator configuration and may be supplied separately while K-10 releases
carry no shapes (M3-9-G2). Name each with its item-version IRI, or a clearly labelled
fixture IRI such as `urn:dmw:m39:FIXTURE:shapes`. Both `manifest.json` and `coverage.json`
record the unlisted IRIs in `separately_supplied_shapes_graphs`; listed shapes need no
exception and leave that list empty. Supplying shapes never adds their graph to value,
label or Finder reads. Shape field labels and help still configure the generated form.

Generated pages (`pages.py`) show the resource's label as the title, its IRI as a
secondary line, and buttons for "Open in DMW" and the form or "Correct in DMW". Each
predicate shows once, under one label; each value shows once. Linked resources show
their label and link to their ResearchSpace page, with the IRI in brackets. Labels and
language-tagged values follow `ui_languages` (a tag also matches its subtags), then
untagged, then any other language; unlabelled IRIs show their local name, as
ResearchSpace does. The generated `ui.prop` sets `preferredLanguages` from the same list,
so ResearchSpace's own labels agree; it is read at startup. Pages follow that list, not
the per-browser language switch, which appears only when the list has several entries.

Individual pages show a short PROV-O line: who (the agent's release label, otherwise
"a DMW user" for a `prov:Person`, linked to its IRI), a "Thread result" link and the
recorded generation time as a readable date. The assertion
and provenance graph must both be members of the selected release. The exporter already
lists both for each result (`server/src/dmw/data/knowledge/graphs/packages.py`).
`manifest.json` records `release_graphs` and `missing_provenance_graphs`; check the latter
when an input contains a result's `prov:has_provenance` link but omits that graph from the
release. The generator never changes the exporter or reads unlisted provenance to display
it. An input without provenance records cannot supply who, which result or when.

`coverage.json` records the installed package version, publication and, per class,
the shape/graph, editable paths (kind, datatype/class/choices, min/max, label), read-only
paths/reasons and route (`dmw-companion-proposal/1` or `dmw`). Unbounded maxima are
`null`; choice values use RDF term notation to retain IRIs, datatypes and languages.
Output is sorted and byte-stable. `manifest.json` tracks generated templates and removes
stale forms when a shape disappears. No ResearchSpace templates or code are vendored.

The shipped `reviewed-tool.py` is a `dmw-tool/1` connector entrypoint. Import it as a
reviewed tool item when wiring a Workflow; no library seed is changed here. Build the
package with `uv build --wheel` into the connector's configured `find_links` directory.
Its existing inputs are the local release, a TOML file (both `workspace_file`) and
newline-separated model graph IRIs. The wrapper still needs publication and optional
shapes-graph/origin inputs before it can call the new generator; it currently fails with
"A publication IRI is required". Output is host derived data (`researchspace_config/1`),
identified by the manifest digest; generated files and release data stay on the PC.
It makes no network requests. Deployment remains a separate local action.

From `v2`, for the fictional read-only example (replace these inputs with the reviewed
release for a real project; add one `--shapes-graph <IRI>` per reviewed shapes graph):

```sh
uv run --directory tools/researchspace-config dmw-researchspace-config \
  --release tests/fixtures/model.trig --config tests/fixtures/types.toml \
  --model-graph http://127.0.0.1:8000/id/fictional/model \
  --publication http://127.0.0.1:8000/id/fictional/publication/v1 \
  --output ../../.local/researchspace
just rs-up
# After ResearchSpace finishes its first start (login at http://127.0.0.1:10217):
uv run --directory tools/researchspace-config python -m dmw_researchspace.install ../../.local/researchspace
```

Push the release through DMW's existing `graph_store` target. Its endpoint is
`http://127.0.0.1:10216`, with the fictional local Bearer token
`fictional-rs-trial-token`. ResearchSpace, from DMW's fork (`docs/research/researchspace-fork.md`),
reads the same QLever through its bearer-token repository with the app token
`fictional-rs-app-token`, which cannot write DMW's published graphs (CP-7 in
`docs/components/companion-proposals.md`). Sign-in is through DMW (below); there is no local
account. Browsers reach it through `rs-gateway` on port 10217. `just rs-down` removes the
volumes. These commands are outside `just check`.

Build the web app with
`VITE_DMW_RESEARCHSPACE_URL_PATTERN=http://127.0.0.1:10217/resource/?uri={iri}` to show
“Open in ResearchSpace” on dataset and extraction pages. The IRI is URL encoded. Generated
ResearchSpace instance pages link to their DMW `/id` IRI; model term pages link to the
containing release model graph (the DMW item version), including for external ontology
namespaces.

## Several projects in one ResearchSpace (K-13)

DMW runs one ResearchSpace per installation; each project that publishes to it gets its own
pages (F5, `docs/components/knowledge-data.md` K-13). `--project-key <key>` puts the search
page, forms and resource configurations under `dmw/projects/<key>/`, so several projects'
folders do not collide. `--shapes-file <graph IRI> <path>` supplies a shapes graph from a
Turtle or TriG file for releases that carry none (M3-9-G2); it is recorded like
`--shapes-graph`.

`python -m dmw_researchspace.compose --output <mounted folder> <project folder>…` writes the
installed app: every project's templates, their configurations and one `ui.prop` (the label
predicates and UI languages of all projects, in order). Templates it wrote before and no
longer has are removed; other files in the folder are left alone. Two projects that would
install different pages for the same resource (a class or term both models name) are
refused with exit code 3 and the resources and projects as JSON, and nothing is written.
It also writes `install/graphs.json` with one N-Triples file per configuration graph
(the composed configurations and the search overrides under `ldp/`) and the graphs to
delete. DMW's server runs `generate` and `compose` itself when a release is published, then
sends `install/` through the store's configured endpoint and token (K-13); this tool names
neither. `install` and the commands below remain for a manual, single-project stack.

## Search and indexing

Generated resource pages and correction forms have a **Search resources** link to
`http://www.researchspace.org/resource/dmw/Finder`. It searches all configured
`label_predicates` and model predicates declared below `rdfs:label`, including mention
surface forms, through QLever's text index. Results link to the resource and show its
matching model label. Enter a word or word prefix; ResearchSpace adds the prefix match.
Both the search's label join and its result table use only the selected release's members
(Q-137 (a), M3-9-G1/C15 resolved).

Generate before `just rs-up` when starting a fresh stack. After generating a changed
`preferredLabels` list while the stack is running, run **`just rs-restart`**, then wait
for ResearchSpace to finish starting. It restarts only the `researchspace` service;
QLever, Hydra and the save gateway keep running. Install the generated configuration
graphs with `dmw_researchspace.install` as above. Templates are read from the mounted
folder; label preferences are read at ResearchSpace startup (M3-9-G3).

Known gap (Q-137 (a)): `preferredLabels` feeds ResearchSpace's own label service, which
reads all graphs in the store, not only the selected release. It labels what the
generated templates do not: breadcrumbs, the browser title, the selected value shown in
a form's link field, and any `semantic-link` without its own text. Generated page bodies,
form reads, suggestions and the Finder pick their labels themselves inside the release.
A release-scoped label service would need a change in DMW's ResearchSpace fork.

`dmw_researchspace/search/manifest.json` inventories every `bds:search` in the pinned
v4.1.0 WAR: **30 occurrences in 22 files** (26 in HTML, four in LDP configurations).
The trial's 38 is not the count in that release artifact. These overrides replace
Blazegraph SERVICE calls with QLever `contains-word` and `contains-entity`, retaining
prefix and all-word matching. Scores are provisionally constant, so Blazegraph's fuzzy
relevance cutoff/ranking is not reproduced. Tutorial snippets are rewritten too.

The repository stores only rewrite rules and raw upstream SHA-256 digests.
`just rs-up` runs `dmw_researchspace.prepare`: it reads the ResearchSpace image digest
from compose, creates a stopped extraction container, copies its WAR to temporary
storage, and verifies all 22 original entries against the manifest before rewriting.
Changed bytes or unmatched search patterns fail preparation. Overrides are generated
under `.local/researchspace`, where the stack mounts them; the container and temporary
WAR are removed even on failure. No ResearchSpace templates are copied into this repo.
The runtime overrides come from pinned ResearchSpace v4.1.0 (AGPL-3.0-or-later,
commit `6150c87be1b0a02c7d4c879f807464a7761348f5`); its licence remains in the image/WAR.
The offline reviewed generator emits only DMW's model configuration, pages and forms.

SPARQL Update and Graph Store writes do **not** update QLever's text index. The local
gateway waits five seconds after writes settle, serializes requests with a lock, exports
**all named graphs**, stops only its own QLever child, rebuilds RDF and text indexes with
`-W`, then resumes requests. It preserves ResearchSpace's configuration and update delta
on a failed build. No Docker socket is mounted. All pushes must use port 10216; the actual
QLever port 7002 is private inside its container. During indexing, requests wait; allow
300 seconds for exports. This is a local, small-data implementation; large exports and
concurrent editors require another measurement. Named graphs are the exchange contract.

## Verification

`just check-tools` includes lint, format, strict types and fictional generator tests.
The offline release-scope tests execute generated SPARQL against a union-enabled RDF
dataset containing two releases: superseded dates and labels disappear from current
reads, older configurations still read them, ontology labels remain visible, Finder and
form suggestions stay scoped, and form persistence keeps its publication target.
They also check listed and unlisted provenance, and separately supplied shapes without
leaking those graphs' data into value reads. They do not start the stack or exercise
QLever's text index; the rehearsal verifies rendering and the live text search after merge.
The opt-in acceptance runs on the stack `just rs-up` started; it never starts or stops
Docker:

```sh
just rs-up
DMW_TEST_MONGO_URL=<disposable MongoDB> DMW_TEST_RESEARCHSPACE=1 \
  uv run --directory server pytest tests/data/knowledge/test_real_researchspace.py -s
```

Port 8086 must be free for the test's DMW server. A fictional historian signs in through
DMW (Hydra) and reads ResearchSpace through rs-gateway, as a browser does. The test pushes
through the production exporter, then checks rendered class and individual templates,
label resolution and text search through ResearchSpace, and that a raw update is refused.
It removes the graphs it pushed. `DMW_TEST_RESEARCHSPACE_RESTART=1` also restarts the
stack's QLever and checks that the configuration persists. The MVP 3 round trip
(`server/tests/mvp3/`) covers forms, saves and corrections. `just rs-down` removes the
stack and its volumes.

## Sign-in through DMW (M3-8, ADR-0024)

The gateway retains a requested `/resource/` page, including its query parameters,
through the first OIDC sign-in. A ten-minute, HttpOnly, SameSite=Lax cookie scoped to
the callback and keyed by OIDC state keeps simultaneous sign-ins separate. A successful
callback restores only a local resource path and clears the cookie. Errors retain the
upstream redirect; external or malformed return targets are ignored (M3-9-C11).

`just rs-up` also starts Ory Hydra (v2.3.0, with PostgreSQL 17) and signs ResearchSpace in
through DMW's accounts. `python -m dmw_researchspace.identity prepare <output>` writes
`environment.prop` (single sign-on, no local login, a five-minute session), a `shiro.ini`
with an empty `[users]` and one UI role, and `identity.env` with the client settings the
fork reads from its environment. `... register <output>` registers the client in Hydra's
private admin API. The client secret is in `<output>/config/client-secret` and the save
gateway's token in `<output>/config/service-token`; `prepare` prints the token's SHA-256
for DMW's `service_token_sha256` (fictional, local, not committed).

Start a DMW server whose `[accounts.companion_identity]` names `http://127.0.0.1:10219` as
`engine_admin_url`, `http://host.docker.internal:10218` as `issuer` and the app
`researchspace` with client `dmw-researchspace`, scopes `openid`/`profile` and role
`dmw-editor`. Hydra sends browsers to `DMW_ORIGIN` (default `http://localhost:8086`)
`/api/accounts/companion/...`. Opt-in test against the real Hydra:
`DMW_TEST_HYDRA=1 DMW_TEST_MONGO_URL=... uv run --directory server pytest
tests/api/routes/test_companion_sign_in_live.py`.
