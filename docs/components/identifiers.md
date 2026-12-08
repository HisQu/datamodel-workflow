# Identifiers: one w3id.org root, sub-namespaces and named graphs

Status: layout decided 2026-10-20, partly built (see [Status](#status)) · Owners: module D
(instance IRIs and the resolver, [knowledge-data.md K-4](knowledge-data.md#k-4--identifiers-proposal-for-q-34)),
the kernel (`InstanceIris`, the forms B and D share), each vocabulary's module (its namespace
constant) · Decides: [Q-77](../open-questions.md#q-77--the-namespace-of-dmws-own-terms-in-exported-data) ·
Builds on [ADR-0012](../adr/0012-iris-under-one-configured-base.md), ADR-0013, ADR-0014, ADR-0021.

Johannes (Q-77, [2026-10-20](../sources/johannes-intent-2026-10-20.md#decisions-on-the-audit-and-the-docket-same-day-verbatim)):
"Yes we can do that! and we can still transfer/move later. We should tho make sure we can
still modualrize within the namespace with more snamespaces and named graphs where
applicable!"

## ID-1 · One root, sub-namespaces with one owner each

The root is `https://w3id.org/hisqu/`. The name was free on 2026-10-20: there was no
`ids/hisqu/` in `perma-id/w3id.org` and no pull request naming it. Each sub-namespace has
exactly one owner. Only its owner decides what is minted in it and where it redirects.

| Sub-namespace | Owner | Holds | Status |
|---|---|---|---|
| `…/hisqu/` (bare) | HisQu | the project's home page | redirect prepared |
| `…/hisqu/dmw/` | the DMW repository (`HisQu/datamodel-workflow`) | DMW's vocabularies, one per `…/dmw/<vocabulary>`; the namespace is `…/dmw/<vocabulary>#` | `process` prepared, `terms` held (ID-6) |
| `…/hisqu/data/` | the operators of the hosted DMW server | instance data that server issues: the value of its `data.identifiers.iri_base` | reserved until the server runs |
| `…/hisqu/ontology/` | `HisQu/Ontology-Development` | the core ontology modules, if that team moves them from `https://hisqu.de/ontology` | reserved; their decision |
| `…/hisqu/rg/` | the RG data maintainers (`RG_data`) | the RG corpus, if it is published as linked data | reserved; their decision |

Rules:

1. A new sub-namespace is a new row here and in `ids/hisqu/README.md`, plus a pull request
   to `ids/hisqu/.htaccess`. It is lowercase and is never reused for another meaning.
2. Every further DMW installation that publishes gets its own sub-namespace, such as
   `…/hisqu/<installation>/`. Development and test installations never use w3id.org: their
   IRIs would redirect to a server that does not know them.
3. Within a sub-namespace, a vocabulary is modular by vocabulary, and instance data by
   kind and by named graph (ID-3). Whether a research project gets its own data base is
   [Q-100](../open-questions.md#q-100--a-data-namespace-per-research-project).

## ID-2 · Every IRI pattern

`{base}` is `data.identifiers.iri_base`, without a final slash: `https://w3id.org/hisqu/data`
on the hosted server, `http://127.0.0.1:8000/id` in development and
`http://127.0.0.1:8080/id` under `compose.yaml`. `{n}` is a release or version number.

**Vocabularies** (fixed, the same for every installation):

| What | IRI | Prefix |
|---|---|---|
| DMW process ontology (ADR-0021, PG-1, V18): ontology · release · term | `https://w3id.org/hisqu/dmw/process` · `…/process/{release}` (`owl:versionIRI`, a semantic version from the first release on: `…/process/1.0.0`) · `…/process#{Name}` | `dmwp:` |
| Provenance terms (roles, activity types, recorded values; K-3) | `https://w3id.org/hisqu/dmw/terms` · `…/terms/{n}` · `…/terms#{name}`. Built with W-13 (ID-6); `{base}/terms#{name}` from before still resolves | `dmwt:` |

**Instances** (under `{base}`):

| What | IRI | Versioned? |
|---|---|---|
| Project | `{base}/projects/{project}` | no |
| Item across its versions (PG-2) | `{base}/items/{item}` | no (names the item) |
| Item version · segment · label | `{base}/items/{item}/versions/{blob}` · `…/segments/{path}` · `…/labels/{key}` | yes |
| Step use · port · binding (PG-2) | `…/versions/{blob}/steps/{key}` · `…/inputs/{name}`, `…/outputs/{name}`, `…/exports/{name}` · `…/bindings/{name}` | yes |
| Role (PG-5) | `{base}/projects/{library}/roles/{name}` | no |
| Collection version | `{base}/collections/{collection}/versions/{commit}` | yes |
| Extraction result (its assertion graph) | `{base}/extractions/{thread}/{entry}` | yes (immutable) |
| Its provenance graph · review · annotation *k* · target · selectors | `…/provenance` · `…/review` · `…/annotations/{k}` · `…/annotations/{k}/target` · `…/target/position`, `…/target/quote` | yes |
| Dataset · dataset version (its metadata graph) | `{base}/datasets/{dataset}` · `…/versions/{n}` | no · yes |
| Curation decision | `{base}/curation-decisions/{decision}` | yes |
| Qualified association of an activity | `{activity}/associations/{role}/{agent's last path segment}` | as its activity |
| Thread · entry · turn | `{base}/threads/{thread}` · `…/entries/{n}` · `…/turns/{turn}` | entries and turns yes |
| User · connector | `{base}/users/{user}` · `{base}/connectors/{connector}` | no |
| Software agent | `{base}/software-agents/{route kind}/{route name}/{model or default}` | no |

IDs are global UUIDv7s, so no IRI repeats the project (ADR-0012). Path segments that are not
DMW IDs are percent-encoded. Vocabularies use `#` terms, because each is small and is
published as one file. Instances use `/` paths, because each one resolves on its own.

## ID-3 · Named graphs

A graph is named by the IRI of the thing it describes. It never changes after it is
written. It is a pure function of recorded facts, mapping, vocabulary version and base
(ADR-0013). A Graph Store `PUT` replaces exactly that graph (ADR-0014).

| Graph | Name | Built by | Written |
|---|---|---|---|
| Assertion graph of one extraction result | `{base}/extractions/{thread}/{entry}` | D (K-3) | once, when the result is recorded |
| Its provenance graph | `…/provenance` | D (K-3) | with the assertion graph |
| Metadata graph of one dataset version: members, curation decisions, licence | `{base}/datasets/{dataset}/versions/{n}` | D (K-5) | once, when the version is created |
| An ontology module, as one item version (a model graph, K-10) | `{base}/items/{item}/versions/{blob}`; blank nodes below it as `…/blank-nodes/{label}` | B (read by D) | with every dataset version whose members used it (M3-5) |
| A document, as one item version (a source graph, K-10): full text and parts | `{base}/items/{doc}/versions/{blob}`; segments `…/segments/{path}` | B (read by D) | with every dataset version whose members cite it (M3-5) |
| An individual of instance data (K-9) | `{base}/extractions/{thread}/{entry}/entities/{local}`, under the lineage's first result; its statements `…/statements/{k}`, triples `…/statements/{k}/triples/{j}`, evidence `…/statements/{k}/targets/{n}` | D | in the assertion graph |
| The process graph of one content version | none: derived, read per content version through the API (PG-2) | B | never stored |

Curation decisions live only in the dataset version's graph, so extraction graphs stay
immutable (K-3). A dataset version is the unit of release. Its package holds its
members' graph pairs plus its metadata graph, so a target can keep releases apart by graph.

## ID-4 · Versioned and unversioned IRIs, and content negotiation

- **Vocabularies:** the bare IRI (`…/dmw/process`) is the latest release. The version IRI
  (`…/dmw/process/{n}`) is that release, and its file never changes. Terms are not
  versioned: a change of meaning is a new term, and the old one is deprecated.
- **Instances:** content is versioned by construction (an item version's blob, a collection's
  commit, a dataset version's number). An unversioned IRI (`items/{item}`, `datasets/{d}`)
  names the thing across its versions. `GET` describes it, and it is the target of
  `dcterms:isVersionOf`. It never returns RDF content, because that would change over time.
- **Negotiation:** w3id.org only redirects (303 for vocabularies and data). The
  vocabulary host serves each release as Turtle, JSON-LD, RDF/XML and an HTML page
  (`ontology-releases.md` OR-2), for w3id's rules to redirect to by the `Accept` header. The DMW server negotiates instance IRIs itself: JSON by default, and
  `application/n-quads` or `application/trig` for extraction results and dataset versions.

## ID-5 · One setting, one place per namespace

- **Instance IRIs** come only from `InstanceIris` (kernel) and `KnowledgeIris` (D), from
  `data.identifiers.iri_base`. The setting is the IRIs' public name and nothing else.
- **The resolver** is always at `/id` (`IRI_RESOLVER_PATH`, `dmw.api.paths`). A path below
  `/id` is the IRI's path below `{base}`. On the server's own host, the base is
  `{origin}/id`. Behind w3id.org, a redirect sends `{base}/{path}` to `{host}/id/{path}`.
  Before 2026-10-20 the route followed the base's path, which would have put the resolver
  at `/hisqu/data` behind w3id.org.
- **Vocabulary namespaces** are constants in one module each, next to the Turtle file that
  declares their terms: `dmwp:` in `dmw.content.process.graph.vocabulary`
  (`dmw-process.ttl`), `dmwt:` in `dmw.data.knowledge.graphs.dmw_terms` (`dmw-terms.ttl`,
  ID-6), and the standard ones in `dmw.kernel.rdf_vocabularies`. They are never derived
  from the base.

IRIs built outside those places (review of 2026-10-20):

| Where | What | Status |
|---|---|---|
| `dmw.api.application` | the resolver route taken from the base's path | fixed: `/id`, tested in `tests/api/test_health.py` |
| `graphs/provenance.py` `associate`, `graphs/packages.py` curation decisions | association IRIs joined in place | fixed: `KnowledgeIris.association(activity, role, agent)`, with resolver cases in `test_identifiers.py`; the graphs keep their bytes |
| `api/routes/data/identifiers.py` | the resolved IRI as `f"{base}/{path}"` | fixed: `KnowledgeIris.at(path)`; `base_path` removed |
| `KnowledgeIris.term` | `{base}/terms#…` | fixed with W-13 (ID-6): the kernel's `dmwt:` constants; the resolver keeps the old path |

## ID-6 · Moving `dmwt:` to `…/dmw/terms#`

The move changes the bytes of every provenance and metadata graph. Dataset versions that
already exist would no longer match their package digest (`stored_data_invalid`). It is
therefore held until after the MVP sign-off on 2026-10-21, and lands together with fresh
demo databases. No export has left the team, which is the point Q-77's proposal set.

The change: `dmw_terms.py` with the `DMWT` constant for `https://w3id.org/hisqu/dmw/terms#`,
every `iris.term(...)` replaced by it, `KnowledgeIris.term`, `TermsIri` and the `terms`
resolver case removed, and `dmw-terms.ttl`, which declares the 18 terms (activity types,
roles, recorded values). A test checks that the graphs write exactly the declared terms,
the same under every base.

As built (W-13, 29 Oct; built provisionally, awaiting acceptance): the kernel's `dmw_terms.py`
holds a constant for each term and `ProvenanceRole` for the seven roles (the software agent's
is `agent`, not `model`; D15, D21), and dmw-terms 1.1.0-dev declares them with the released
documents' classes and properties, 24 terms in all. `KnowledgeIris.term` is gone; `TermsIri`
and the `terms` resolver case stay, so IRIs issued before still resolve. A run's activities
moved to the kernel's `InstanceIris` with it (a step's run, a turn, a person's answer), and
the provenance names the workflow step and the LLM route (DR-B-03). A dataset version
released before W-13 no longer matches its package digest; no installation holds one that
must stay servable (V21), so no upgrade is built.

## ID-7 · Where the redirects point

| IRI | Now | Later |
|---|---|---|
| `…/hisqu/` | `https://www.hisqu.de/` (302) | unchanged |
| `…/hisqu/dmw/process`, `…/process/{n}` | the Turtle file of the latest or that release, on GitHub Pages (303): the public `HisQu/hisqu.github.io` (`https://www.hisqu.de/dmw/process.ttl`, `…/dmw/process/{n}.ttl`), chosen by Johannes 2026-10-20 over Pages of the private DMW repository | the same, or the DMW server, if it ever serves its vocabularies |
| `…/hisqu/dmw/terms…` | none until ID-6 | as `process` |
| `…/hisqu/data/{path}` | none: the hosted server is not running yet | `https://{DMW host}/id/{path}` (303) |

A redirect is changed by a pull request to `ids/hisqu/.htaccess`, and the IRIs stay the
same. That is how "we can still transfer/move later" holds: changing hosts, moving from
Pages to the server, or handing a sub-namespace to its owner touches the redirect only.
Never use 301: caches keep it forever.

## Status

- Built: the resolver at `/id` whatever the base; association and resolved IRIs from
  `KnowledgeIris`; the `dmwp:` namespace and `dmw-process` 1.0.0 (ADR-0021, GW-1; 28 Oct,
  VR-8, V15, V21).
- Prepared, not opened: the w3id.org registration (`ids/hisqu/.htaccess` and `README.md`
  on a fork, checked with w3id's checker and its local Apache), and a branch of a fork of
  `HisQu/hisqu.github.io` that publishes `dmw-process@1` under `public/dmw/`. Nothing is
  published yet. 1.0.0 is the first release (V21), and only Johannes releases the process
  ontology; there is no release from the app for now (V14). The host is
  chosen (ID-7); Johannes is the w3id maintainer (fork commit `b8411c1`).
  Next: the website PR; once it is live and serves `.ttl` as Turtle, the w3id PR.
- Built: ID-6, with W-13 (29 Oct).
