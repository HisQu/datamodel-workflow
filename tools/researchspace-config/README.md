# Local ResearchSpace configuration (M3-6, M3-13)

The reviewed Python package generates pages and resource configurations from explicitly
named model graphs in a release (`.nq` or TriG). It generates forms only for
`editable_types` in the TOML configuration. Class and property pages have no forms.
Datatype properties with the class as `rdfs:domain` become fields. Label paths come from
the configuration and model properties declared below `rdfs:label`.

The shipped `reviewed-tool.py` is a `dmw-tool/1` connector entrypoint. Import it as a
reviewed tool item when wiring a Workflow; no library seed is changed here. Build the
package with `uv build --wheel` into the connector's configured `find_links` directory.
Inputs are the local release, a TOML file (both `workspace_file`) and newline-separated
model graph IRIs. Output is host derived data (`researchspace_config/1`), identified by
the manifest digest; generated files and release data stay on the PC. It makes no network
requests. Deployment remains a separate local action.

From `v2`, for the fictional example (replace these inputs with the reviewed release and
type list for a real project):

```sh
uv run --directory tools/researchspace-config dmw-researchspace-config \
  --release tests/fixtures/model.trig --config tests/fixtures/types.toml \
  --model-graph http://127.0.0.1:8000/id/fictional/model \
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

## Search and indexing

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
The opt-in acceptance owns the compose stack and always removes containers and volumes:

```sh
DMW_TEST_MONGO_URL=mongodb://127.0.0.1:27101 DMW_TEST_RESEARCHSPACE=1 \
  uv run --directory server pytest tests/data/knowledge/test_real_researchspace.py -s
```

Use a disposable MongoDB and free ports 10216/10217. It pushes through the production
exporter, checks rendered class/individual templates and ResearchSpace label resolution,
queries text search through ResearchSpace, checks restart persistence, and checks teardown.
The two editable fixture types and the edit graph are provisional (Q-129); this does not
implement the R5 correction adapter or a decision about real RG edit types.

## Sign-in through DMW (M3-8, ADR-0024)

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
tests/api/test_companion_sign_in_live.py`.
