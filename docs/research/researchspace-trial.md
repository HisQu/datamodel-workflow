# ResearchSpace feasibility trial (MVP 3)

Status: done, 2026-10-20. This trial scopes MVP 3: DMW exports finished data to
ResearchSpace, people view and edit it there, and the changes come back to DMW as
reviewed proposals (FR-DATA-4, FR-DATA-5, [K-7, K-8](../components/knowledge-data.md#k-7--forward-export-one-exporter-port-two-adapters),
[ADR-0014](../adr/0014-exchange-through-graph-store-and-files.md)).

Only fictional data, the documented default trial accounts (`admin`/`admin`) and the
public RG seed ontology were used. All containers were disposable, bound to loopback and
named `dmw-rs-*` (compose project `dmw-rs-trial`). DMW code was not changed. DMW's
exporter ran unchanged from a snapshot of `v2` at `f0d7ee70`.

**In short:** ResearchSpace v4.1.0 runs and shows DMW's export well on both Blazegraph and
QLever. The forward path works today. The backward path does not work the way K-8
assumes. ResearchSpace forms write edits into one shared graph,
`http://www.researchspace.org/resource/g/data`, not into DMW's graphs. On Blazegraph an
edit also deletes the old triples from DMW's graph. On QLever it leaves them in place, so
the page keeps showing the old value. The recommendation is in
[Recommendation](#recommendation-for-mvp-3).

## What was run

| Step | Command or file |
|---|---|
| Option A: ResearchSpace + Blazegraph (official setup) | [researchspace-trial/compose.blazegraph.yml](researchspace-trial/compose.blazegraph.yml) |
| Option B: ResearchSpace on QLever only | [researchspace-trial/compose.qlever.yml](researchspace-trial/compose.qlever.yml), [qlever-config/](researchspace-trial/qlever-config/) |
| DMW release push (production `GraphStoreExporter`) | [researchspace-trial/test_rs_trial_export.py](researchspace-trial/test_rs_trial_export.py), copied into a snapshot's `server/tests/data/knowledge/` |
| Evidence (triples before and after edits, receipts) | [researchspace-trial/evidence/](researchspace-trial/evidence/) |

Reproduce (PowerShell or Git Bash, from a scratch folder holding the compose files):

```bash
docker compose -f compose.blazegraph.yml up -d          # option A; first start ≈ 76 s
# or: docker compose -f compose.qlever.yml up -d        # option B; first start ≈ 65 s
# Lower the heaps: RS_HEAP="-Xms256m -Xmx1g" (A) or RS_Q_HEAP="-Xms256m -Xmx1g" (B).

# DMW snapshot and a disposable MongoDB
git -C v2 archive HEAD | tar -x -C .local/rs-trial/v2 && (cd .local/rs-trial/v2/server && uv sync)
docker run -d --name dmw-rs-mongo -p 127.0.0.1:27093:27017 mongo:8.0
cp docs/research/researchspace-trial/test_rs_trial_export.py .local/rs-trial/v2/server/tests/data/knowledge/

# Push the fictional release from test_real_exchange through ResearchSpace's Graph Store
DMW_TEST_MONGO_URL=mongodb://127.0.0.1:27093 \
RS_TRIAL_GSP_URL=http://127.0.0.1:10214/rdf-graph-store RS_TRIAL_BASIC=admin:admin \
RS_TRIAL_OUT=../../export uv run --no-sync pytest tests/data/knowledge/test_rs_trial_export.py
# Option B, straight into QLever with the exporter's own Bearer token:
#   RS_TRIAL_GSP_URL=http://127.0.0.1:10216 RS_TRIAL_BEARER=fictional-rs-trial-token

# RG ontology modules, one named graph each
for f in server/seed/rg/rg-derived/items/ontology-modules/*.ttl server/seed/rg/items/ontology-modules/*.ttl; do
  curl -u admin:admin -X PUT -H 'Content-Type: text/turtle' --data-binary @$f \
    "http://127.0.0.1:10214/rdf-graph-store?graph=urn:dmw-rs-trial:ontology:$(basename $f .ttl)"
done
```

The edit test put [a fictional CIDOC person](researchspace-trial/evidence/dmw-graph-person.nt)
into a DMW-style graph `http://127.0.0.1:8000/id/extractions/trial-thread/1`, changed its
name in the ResearchSpace form, and read the graph back with
`GET /rdf-graph-store?graph=…`.

## RS-1 · Release and deployment

- **Latest release: v4.1.0**, 2025-05-21, commit `6150c87be1b0a02c7d4c879f807464a7761348f5`
  ([release](https://github.com/researchspace/researchspace/releases/tag/v4.1.0)). Earlier:
  v4.0.0 (2025-01-13), v3.4.0-preview (2020-02-20). `master` was last pushed on
  2026-08-25 (Reactodia knowledge map replaces Ontodia, Playwright e2e). Branch images
  are pushed almost daily.
- **Images.** `researchspace/platform-ci` on Docker Hub has no `4.1.0` tag. The build
  of the release commit is tag `2025-05-21_6150c87be1b0a02c7d4c879f807464a7761348f5`,
  digest `sha256:ebf5a6498014f37d89d16e3d358182661ba61f7a3c1bd7a3743e4c7e680d8448`. The
  `latest` tag (`sha256:cfae6b6a…`, 2026-08-25) is `master`, not the release.
- **Store image.** `researchspace/blazegraph:latest` = `2.2.0-20160908`, last pushed
  2020-06-23, digest `sha256:6561a9970259d41d990535d24dec70282405aa0e5eb7687ab41c3ff58b9fd316`.
  It is built from a 2016 Blazegraph snapshot WAR (`dist/docker/blazegraph/Dockerfile`).
  Blazegraph itself is no longer developed.
- **Official compose.** [researchspace-docker-desktop](https://github.com/researchspace/researchspace-docker-desktop)
  @`047fcb2` (2025-06-23) runs platform, Blazegraph and digilib (IIIF images), each with
  a 4 GB limit and a 3276 MB heap. The older
  [researchspace-docker-compose](https://github.com/researchspace/researchspace-docker-compose)
  was last pushed 2021-04-27. The trial left digilib out, because no images were used.
- The platform is Jetty 9.4.54 on Java 11 (`dist/docker/platform/Dockerfile`).
- v4 needs `loadDefaultConfig=1` ([release notes](https://github.com/researchspace/researchspace/blob/v4.1.0/release-notes.md)).
  On first start this loaded **73,365 triples in 1,421 named graphs** into the store:
  CIDOC CRM family ontologies, vocabularies, forms and system knowledge patterns.

## RS-2 · The store: can ResearchSpace use QLever?

**Yes, with a workaround; but two important features break.** Evidence:

- ResearchSpace (a metaphactory fork) uses RDF4J repositories. The types are a generic
  SPARQL endpoint, Basic, Digest and Bearer-token variants, Virtuoso, a deprecated
  `researchspace:QLeverRepository`, and RDF4J memory and native stores
  (`src/main/java/org/researchspace/repository/`). Its templates point at the public
  Freiburg QLever endpoints, read-only.
- **It needs SPARQL Update on the same store.** All platform repositories (`assets`,
  `configurations`, `system`, `ontologies`, `authorities`) are proxies of `default`
  (`apps/default/config/repositories/*.ttl`). ResearchSpace's own configuration,
  ontologies, forms data and sets live in the same store as DMW's data.
- **Token problem.** QLever needs its access token for updates (HTTP 403 without it). The
  `SPARQLBearerTokenAuthRepository` sends it, but its factory ignores `mph:writable`.
  ResearchSpace then logged "Skipping loading of LDP assets … because it is not writable"
  and loaded nothing. A token in the URL fails too, because RDF4J posts form-encoded
  updates and QLever answers "URL-encoded POST requests must not contain query parameters
  in the URL" (HTTP 400). The trial used a 15 MiB nginx proxy that adds
  `Authorization: Bearer` ([nginx.conf](researchspace-trial/qlever-config/nginx.conf)).
  A one-line upstream fix (`result.setWritable(…)` in
  `SPARQLBearerTokenAuthRepositoryFactory`) would remove the proxy. Not yet proposed upstream.
- **With the proxy it works.** The default config loaded the same 73,365 triples and
  1,421 graphs into QLever through SPARQL Update. DMW's release could be pushed both
  through ResearchSpace and straight into QLever with DMW's unchanged Bearer exporter.
  Entity pages, the statements view, the knowledge graph view and the ontology pages
  work. Data survived a QLever restart (74,162 triples; the delta is persisted in
  `rs.update-triples`).
- **What breaks on QLever:**
  1. **Keyword search and the Finder.** 38 template queries use Blazegraph's full-text
     `bds:search`. On QLever the same query returns zero rows and no error. On Blazegraph
     it found the DMW dataset title and the edited names.
  2. **Edits** (RS-4): QLever applies a `DELETE` without `GRAPH` to the default graph only,
     so form edits leave the old value in DMW's graph.
  3. **Operations.** On QLever everything ResearchSpace writes sits in the update delta on
     top of the index. QLever's [update docs](https://docs.qlever.dev/update/) describe
     updates as an in-memory delta, persisted with `PERSIST_UPDATES`. How a large,
     long-lived delta behaves, and how to rebuild the index from it, was not measured.
- **Blazegraph and DMW's exporter.** Blazegraph does not implement the Graph Store
  Protocol: `PUT /blazegraph/sparql?graph=` gives HTTP 400 (it has its own REST API, which
  only adds). ResearchSpace's own `/rdf-graph-store` does implement it
  (`RDFGraphStoreEndpoint.java`): `PUT ?graph=` clears and refills the graph in one
  transaction (201), `GET ?graph=` reads it back, `DELETE` removes it. It wants Basic auth
  or a session; a Bearer header gets a 302 to the login page. DMW's exporter only sends
  Bearer, so the trial added the Basic header with a urllib handler. The exporter code
  ran unchanged. All 3 graphs (124 quads) arrived, and a second push gave identical
  receipts.
- **Q-79's open point is answered:** ResearchSpace queries without `GRAPH` clauses and
  finds DMW's triples on both stores, because both treat the default graph as the union
  of the named graphs. No union-graph setting is needed.

## RS-3 · DMW data in ResearchSpace

- **Release.** The fictional release from `test_real_exchange.py` (assertion graph,
  provenance graph, dataset version metadata graph) loads and renders.
- **Entity pages.** An annotation shows types "Annotation, Assertion", and `rg:hasSource`
  appears with its RGO label "has source"
  ([screenshot](researchspace-trial/entity-page-annotation.png)). Its title is the IRI's
  last segment ("1"), because DMW's annotations carry no `rdfs:label`. ResearchSpace's
  `preferredLabels` (`ui.prop`) looks for CIDOC appellations, `rdfs:label` and
  `skos:prefLabel`.
- **Named graphs.** The statements view lists the named graph of each statement
  ([screenshot](researchspace-trial/statements-named-graphs.png)).
- **Provenance.** The assertion graph's page shows it as a `prov:Entity`, with
  `wasGeneratedBy`, `used`, `wasDerivedFrom`, `has_provenance`, `source`, `hasPart`
  and `isPartOf` links. The PROV graph is browsable as ordinary data.
- **Ontology.** The six RG modules from `server/seed/rg` (`rgo-core`, `rgo-assertions`,
  `rgo-bibliography`, `rgo-geo`, `rgo-persons`, `rgo-provenance`) show under
  "Ontologies › Repertorium Germanicum Core Ontology". A class page shows its
  subclasses, for example Assertion → Factoid, Interpretation
  ([screenshot](researchspace-trial/rg-class-page.png)). The seed has no separate FCO
  module.
- **Search and creation.** These are driven by ResearchSpace "resource configurations",
  which v4 ships for CIDOC classes. DMW's types (`oa:Annotation`, `rg:Assertion`) have
  none. They can be opened by IRI and through links, but they do not appear in the Finder
  or in "New resource", and they have no edit form. To make them searchable and editable,
  someone has to write resource configurations and forms for the RG/DMW types.

## RS-4 · How an edit is stored (key input for K-8)

What a form does, from the source:

- 78 default entity forms use `persistence='{"type": "sparql", "targetInsertGraphIri":
  "http://www.researchspace.org/resource/g/data", …}'`.
- `RawSparqlPersistence.createFormUpdateQueries` inserts into `targetInsertGraphIri`.
  Deletes have **no `GRAPH` clause**, because no `targetGraphIri` is set.
- `FormPersistenceSparqlEndpoint` runs the updates one by one, without a transaction (see
  its TODO on rdf4j#972). It writes no provenance itself.

What happened in the trial (evidence files in [evidence/](researchspace-trial/evidence/)):

- **Creating** a person in the form put all triples into `g/data`. That includes an
  "entity form record" (`crmdig:D1_Digital_Object`), produced by a creation event
  (`crmdig:D7_Digital_Machine_Event`) with `crm:P14_carried_out_by
  <http://www.researchspace.org/resource/user/admin>` and a timestamp.
- **Editing** a person that DMW had put into its own graph:
  - On **Blazegraph**, the 4 triples of the name node were **deleted from DMW's graph**.
    The new name, the re-created name node and the form record went into `g/data`. The
    form record had a creation event (although DMW created the person) and two
    modification events; one had user and time, one had neither. A
    `GET ?graph=<DMW graph>` diff shows only the 4 deletions, not the new value.
  - On **QLever**, **DMW's graph was unchanged**. The new name went into `g/data`, so the
    person had two names, and the page still showed the old one
    ([screenshot](researchspace-trial/qlever-edit-shows-old-name.png)). The diff is empty.
- **Re-export after an edit** (Blazegraph): a `PUT` of DMW's graph put the old name back.
  The edit stayed in `g/data`, so the person again had two names
  ([evidence](researchspace-trial/evidence/blazegraph-names-after-reexport.csv)).
- **Identity.** The user appears as `…/resource/user/<username>`. With SSO this is the
  token's `preferred_username` (RS-5).
- **Versioning.** There is none for data. Previous values are overwritten. Only the form
  record says who changed a resource, and when; it does not say what changed.

Consequences for K-8:

1. `GET {endpoint}?graph=<IRI>` for the graphs in an export receipt **does not see
   ResearchSpace edits**. The new values are in `g/data`, mixed with everything else
   created in ResearchSpace.
2. An importer has to read **by resource**, across graphs: for each subject DMW exported,
   collect its triples from DMW's graph and from `g/data`, then diff against the exported
   version. Form records give who and when per resource, not per triple.
3. Re-exporting before importing creates conflicting values. MVP 3 needs a rule: import
   first, or refuse an export while edits are pending.
4. An alternative that keeps K-8's graph diff: forms for DMW's types write with
   `targetGraphIri` set to a graph DMW owns for edits, so both deletes and inserts stay
   in that graph. This is a form template setting. The trial did not test it.

## RS-5 · Login

From the source (not run against a real identity provider):

- **Local users** in `shiro.ini` (default `admin`, `guest`, `anonymous`). The Docker image
  can generate a first admin password from an instance ID.
- **LDAP** if a `shiro-ldap.ini` exists (`ShiroGuiceModule`).
- **SSO through pac4j 5.7.7:** `config.environment.sso = oidc` (any OpenID Connect
  provider through its discovery URL) or `keycloak`. Settings: `RS_SSO_OIDC_DISCOVERY_URI`,
  `RS_SSO_CLIENT_ID`, `RS_SSO_CLIENT_SECRET`, `RS_SSO_OIDC_ROLE_JSON_PATHS`
  (`security/sso/shiro-sso-oidc-default.ini`). Roles come from token claims, the user name
  from `preferred_username`. `enableLocalUsers` keeps local accounts alongside, and
  `enableLocalLogin=false` hides the login form. A SAML2 template exists, but the code
  says only "keycloak" and "oidc" are supported.
- **One login for DMW and ResearchSpace is possible** when both trust the same OIDC
  provider (Keycloak, Authentik or Zitadel, Q-9). Assumption A-6 holds at source level.
  Roles stay in each app: ResearchSpace maps claims to its own roles, and DMW keeps its
  own permissions.
- *Not verified:* a real login round trip. That needs an identity provider container
  with a test realm, `sso=oidc` in ResearchSpace, and DMW's OIDC client, which is not
  built yet.

## RS-6 · Licence, maintenance and use at HisQu

- **Licence:** AGPL-3.0 or later ([LICENSE](https://github.com/researchspace/researchspace/blob/master/LICENSE)).
  Running it unmodified as a separate service imposes nothing on DMW. A modified
  ResearchSpace offered to users over a network must offer its source.
- **Activity:** 2 releases in the last two years (4.0.0, 4.1.0). In the year to
  2026-10-20: 28 commits on `master`, by 4 people (mostly two maintainers). 11
  contributors over the repository's life, 143 stars, 112 open issues. Pull requests were
  updated on 2026-10-20 ("Resource Configurations Extensions"), 2026-10-15 and
  2026-10-08. Maintainer: Kartography CIC (README). The community chat is on Gitter.
- **HisQu (read-only check):** two private repositories, both created 2026-10-20:
  `HisQu/researchspace-test` (a copy of the official desktop setup) and
  `HisQu/researchspace-test-markur` ("Standalone ResearchSpace trial with rootless
  Podman"). The second runs the official Blazegraph + digilib stack pinned to
  `platform-ci@sha256:cfae6b6a…` (the 2026-08-25 `latest`, not the release), with 4 GB
  limits and 3276 MB heaps. Neither connects to DMW or QLever.
- **v1:** `legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/export/researchspace.py`
  only built links from DMW to a ResearchSpace entity page (`{base_url}?uri=<entity>`) for
  accepted export graphs, after checking that the entity existed. It had no edits and no
  backward path.

## RS-7 · Memory, disk and start-up

Measured with `docker stats` on Docker Desktop (Windows, containerd image store).
"Browsing" means login, entity pages, the knowledge graph, the ontology page and the edit
form, with fictional data.

| Setup | Heaps | Platform | Store | Total |
|---|---|---|---|---|
| A, after first start | `-Xms1g -Xmx3g` | 1.66 GiB | Blazegraph 1.53 GiB | 3.2 GiB |
| A, after browsing and edits | `-Xms1g -Xmx3g` | 1.77 GiB | Blazegraph 1.73 GiB | 3.5 GiB |
| A, after browsing | `-Xms256m -Xmx1g` | 1.21 GiB | Blazegraph 0.61 GiB | **1.8 GiB** |
| B, after browsing and edits | `-Xms1g -Xmx3g` | 1.55 GiB | QLever 156 MiB + proxy 15 MiB | 1.7 GiB |
| B, after browsing | `-Xms256m -Xmx1g` | 1.15 GiB | QLever 163 MiB + proxy 15 MiB | **1.3 GiB** |

- The official setup sets fixed 3276 MB heaps for both JVMs and reserves 8.5 GB. That
  was not measured; it would sit near the 4 GB limits.
- No out-of-memory errors at 1 GB heaps. This is a small dataset (about 74,000 triples,
  almost all ResearchSpace's own). Larger data needs its own measurement.
- Disk: images `platform-ci` 646 MB, `blazegraph` 558 MB, `qlever` 759 MB (shared with
  the Q-79 setup), `nginx:1.27-alpine` 74 MB (sizes from `docker image ls`). Data:
  Blazegraph journal 200 MB allocated, 32 MB used. QLever 24 MB, of which 5.3 MB was the
  update delta. ResearchSpace `runtime-data` 80 KB, plus 179 MB unpacked WAR in the
  container.
- Start-up: first start 76 s (A) and 65 s (B), mostly loading the default config.
  Restarts take 12–16 s.

## Options for MVP 3

**Option 1 · ResearchSpace on its own Blazegraph, fed by DMW's Graph Store exporter
through ResearchSpace's `/rdf-graph-store`.** QLever stays DMW's query and NRESE target.
- Works: everything in ResearchSpace, including search and consistent edit semantics.
  DMW's exporter needs only a Basic-auth option, or a token or session that
  ResearchSpace accepts.
- Costs: a second store (Blazegraph, unmaintained since 2016) and about 1.8 GiB at
  1 GB heaps. It matches what the HisQu colleague already runs.
- Backward path: resource-wise reading across DMW's graphs and `g/data` (RS-4 point 2),
  or point 4.

**Option 2 · ResearchSpace on QLever as its only store.** This is the lightest setup
(about 1.3 GiB). DMW pushes into QLever once, and ResearchSpace reads the same data.
- Needs: the token proxy, or the one-line upstream fix.
- Breaks: keyword search and Finder (`bds:search` would have to be replaced with QLever's
  text search in about 38 templates), and edits to DMW data (old values stay). This
  only works if form persistence is reconfigured (point 4) and search is rewritten.
- Unknown: QLever with a large, long-lived update delta.

**Option 3 · Hybrid.** ResearchSpace on Blazegraph for viewing and editing, and DMW's
QLever for public SPARQL. This is Option 1 with QLever's role made explicit. It costs
the same as Option 1.

## Recommendation for MVP 3

1. **Option 1 (= 3) for MVP 3.** Use the official ResearchSpace v4.1.0 stack, pinned by
   digest, with 1 GB heaps. DMW pushes to ResearchSpace's `/rdf-graph-store` through the
   existing `graph_store` adapter, plus a Basic-auth setting for a dedicated
   ResearchSpace service account. DMW keeps pushing to QLever and NRESE as today. Option 2
   is attractive for memory, but it needs search rewritten and edits reconfigured. Do it
   later, upstream, if ever.
2. **Change K-8 before building the importer.** ResearchSpace edits do not stay in DMW's
   graphs. Build the importer around one of these (Q-RS-2):
   - resource-wise reading across DMW's graphs and `g/data`;
   - DMW-owned edit graphs set as `targetGraphIri` in forms for DMW's types. Spike this
     first; it needs those forms anyway (RS-3).
3. **Give DMW's types a place in ResearchSpace.** Write resource configurations and forms
   for the RG/DMW types that people should edit (assertions, persons, places). Add
   `rdfs:label`s, or a `preferredLabels` rule, so pages get readable titles. This is
   ResearchSpace configuration, kept as files with DMW.
4. **One rule for exchange order:** an export refuses, or warns, while ResearchSpace
   holds unimported edits for its resources (RS-4 point 3).
5. **Login:** local accounts for MVP 3. OIDC with one shared provider comes when DMW
   builds Q-9's OIDC client.

## Not verified

- An OIDC login round trip (RS-5).
- Forms writing into a DMW-owned graph through `targetGraphIri` (RS-4 point 4).
- QLever with a large or long-lived update delta, and index rebuilds from it.
- Memory with realistic data volumes. The trial data was about 74,000 triples.
- The 3276 MB-heap official defaults (not measured; the trial used 1 GB and 3 GB heaps).
- Digilib and IIIF images (left out).
- Concurrent editing by several users.

## Questions for Johannes

- **Q-RS-1 · Which store does ResearchSpace use in MVP 3?**
  - (a) Its own Blazegraph; DMW also pushes to QLever and NRESE (Option 1).
  - (b) QLever only (Option 2): needs a proxy or upstream fix, a search rewrite and
    reconfigured edits.
  - **Recommendation: (a)** for MVP 3. Revisit (b) if ResearchSpace adopts QLever upstream.
- **Q-RS-2 · How does DMW read edits back (changes K-8)?**
  - (a) Resource-wise: for each exported subject, read DMW's graph and `g/data`, then diff.
  - (b) DMW-owned edit graphs: forms for DMW's types write only there (`targetGraphIri`),
    so K-8's graph diff works.
  - (c) Both: (b) for DMW's types, (a) as a safety net for edits made with ResearchSpace's
    default forms.
  - **Recommendation: (c)**, after a one-day spike that confirms (b).
- **Q-RS-3 · Which DMW types should people edit in ResearchSpace in MVP 3?**
  - (a) Only CIDOC-shaped entities that DMW maps to (persons, places), using
    ResearchSpace's existing forms.
  - (b) RG assertions and their targets, with new forms.
  - (c) Viewing only in MVP 3; edits later.
  - **Recommendation: (b)**, limited to two or three types. This tests the loop the MVP
    is about. Johannes's call, because it shapes MVP 3's size.
- **Q-RS-4 · Which image does MVP 3 pin?**
  - (a) The v4.1.0 release build (`ebf5a649…`).
  - (b) `latest`/`master` (`cfae6b6a…`), as the HisQu trial uses.
  - **Recommendation: (a)** for reproducibility, unless something needed is only on `master`.
- **Q-RS-5 · How does DMW's exporter authenticate to ResearchSpace?**
  - (a) Add Basic auth as a second option to `graph_store` targets, using a dedicated
    ResearchSpace service account.
  - (b) Keep Bearer only, and put a small proxy in front of ResearchSpace.
  - **Recommendation: (a).** It is a small, typed settings change; the secret stays in
    configuration.
