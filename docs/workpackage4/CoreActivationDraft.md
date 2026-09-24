# Core snapshot activation: evidence and configuration draft

This records the exploratory local activation of the six-module Core baseline
already selected by Johannes. It is not a historian-approved semantic release.
The selected source is `HisQu/Ontology-Development` commit
`ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4`; the six exact paths and
SHA-256s are in [CoreOntologyBaseline](../workpackage1/CoreOntologyBaseline.md).
All six are explicit roots if this exact inventory is to be retained: following
`rgo_core` imports alone does not reach bibliography, events or geography.

| Module file | Ontology identity in bytes | Imports in bytes | Configuration consequence |
|---|---|---|---|
| `fco.ttl` | `https://hisqu.de/fco` | PROV-O, Web Annotation | Can use declared IRI. |
| `fco_extraction.ttl` | `https://hisqu.de/fcx` | `https://hisqu.de/fco#`, PROV-O, HiCO | Configure and record an explicit `fco#` to `fco` alias for an exploratory closure; review its official resolution before release. |
| `rgo_core.ttl` | `https://hisqu.de/rgo` | PROV-O, Viewsari, `https://hisqu.de/fco#` | Same FCO alias. |
| `rgo_bibliography.ttl`, `rgo_events.ttl`, `rgo_geo.ttl` | No `owl:Ontology` statement; all use the `https://hisqu.de/ontology#` term namespace | None | Configure distinct, stable per-file manifest identifiers provisionally, with `declaration_present=false`. The term namespace and Turtle `@base` do not establish official module ontology IRIs. |

The resolver parses each Turtle file independently and follows only configured
`owl:imports`; it does not dereference import URLs. The three undeclared modules
have distinct provisional manifest identifiers based on their stable GitHub
`core` file URLs. These identify configured files only; they do not declare
official Core ontology IRIs. The snapshot source itself remains pinned to the
full Git commit. The shared `https://hisqu.de/ontology#` term namespace is
retained for knowledge ownership in all three files.

The [catalog candidate](core-catalog.json) contains all six explicit roots and
nine external modules. The converted HiCO Turtle and provenance JSON are both
pinned to `HisQu/datamodel-workflow` commit
`35454141b422431d34b2064ed60455729eba7243`. The isolated local runtime
resolved this inventory; the other source selectors below are also immutable
Git commits.

| Module | Immutable Git source and exact observed bytes | Identity / imports |
|---|---|---|
| PROV-O | [`w3c/ns@e848935`: `prov-o-20130430.ttl`](https://github.com/w3c/ns/blob/e84893550fcca20593527f41b8ec4e130fd91b39/prov-o-20130430.ttl), 68,795 B, SHA-256 `3d03c8e15753178541fb8cd59fbefecaf1861f9c37ef75190c6e938b85fb0c3d` | Declares both `http://www.w3.org/ns/prov#` and `http://www.w3.org/ns/prov-o#`; both are explicitly allowed. No imports. The dated Viewsari import maps to canonical `prov#`. |
| Web Annotation | [`w3c/ns@e848935`: `oa.ttl`](https://github.com/w3c/ns/blob/e84893550fcca20593527f41b8ec4e130fd91b39/oa.ttl), 21,632 B, SHA-256 `f661e37d33bf29176390101687711734a7e33a716bdecfb66b90c732373d7af5` | Declares `http://www.w3.org/ns/oa#`; no imports. |
| HiCO 2.0 | [Original OWL/XML](https://github.com/marilenadaquino/hico/blob/a8d11ca695ba9552aead3ae45a0cd4f0f1db3b22/current/hico.owl), 18,185 B, SHA-256 `a237d272348069b70833888923bd2631300168428afd7f913bdc5397535c0f4b`; [converted Turtle](../../resources/ontology/external/hico-2020-03-31.ttl), 12,558 B, SHA-256 `d7bf1e2dc307d14dcbdfb3cd8b463b31cca0c28f6d955b8c716ed428f46b1fc3` | Declares `http://purl.org/emmedi/hico`, version IRI dated 2020-03-31; no imports. [Conversion provenance](../../resources/ontology/external/hico-2020-03-31.provenance.json) is a pinned snapshot artifact. |
| Viewsari | [`ISE-FIZKarlsruhe/viewsari@e715c09`: `ontology.ttl`](https://github.com/ISE-FIZKarlsruhe/viewsari/blob/e715c09b659735c1933084aa8a1bd01f3423f8a9/data/ontology/viewsari_ontology_docs/doc/ontology.ttl), 55,077 B, SHA-256 `eb18c53815b7ea4940f2d1eb8293424c4eed889ce7b5755f8204e32d6de0bcfc` | Imports dated DoCO, FaBiO and PROV-O plus Web Annotation. This source variant remains provisional for ontology-owner review. |
| DoCO | [`SPAROntologies/doco@4c4109a`: `docs/2015-07-03/doco.ttl`](https://github.com/SPAROntologies/doco/blob/4c4109a64148c207f80d48a611a79a2d996a44b4/docs/2015-07-03/doco.ttl), 32,151 B, SHA-256 `fb18f50bc724eb20c2c4086cf05ac573bbec2d52241539f2caede212bab74a65` | Dated import maps to declared `http://purl.org/spar/doco`; imports DEO and PO. |
| FaBiO | [`SPAROntologies/fabio@ea5b2cd`: `docs/2019-02-19/fabio.ttl`](https://github.com/SPAROntologies/fabio/blob/ea5b2cd49a7a8f4dc695d633c76bb05608c085db/docs/2019-02-19/fabio.ttl), 139,879 B, SHA-256 `089b7e6baa27b9617351b1fca16162ecfea284df2235fbb35c2c23f93a2057cc` | Dated import maps to declared `http://purl.org/spar/fabio`; imports FRBR. |
| DEO | [`SPAROntologies/deo@dfaa090`: `docs/2015-07-03/deo.ttl`](https://github.com/SPAROntologies/deo/blob/dfaa0904b1b7905cd8293dc2f1b9992c2871d0d4/docs/2015-07-03/deo.ttl), 13,092 B, SHA-256 `48f153ddc48a44bc376f2fe7126ae35455838a0828ce5120df947a1ae1f38073` | Declares `http://purl.org/spar/deo`; no imports. |
| PO | [`SPAROntologies/po@9350e48`: `docs/2013-07-16/po.ttl`](https://github.com/SPAROntologies/po/blob/9350e48de0afee23bd74835757403d67a108d00b/docs/2013-07-16/po.ttl), 31,324 B, SHA-256 `fd2f14ba0a90b8197ccd9ae90c2f06a97f6dd10df80a299007aa9270ec396b17` | Declares `http://purl.org/spar/po`; no imports. |
| FRBR | [`SPAROntologies/frbr@0ac67d4`: `docs/2018-03-29/frbr.ttl`](https://github.com/SPAROntologies/frbr/blob/0ac67d402e9d66e1475ec18fb4f6e05f00ea2e6d/docs/2018-03-29/frbr.ttl), 41,881 B, SHA-256 `433645a930e5e277ce25682cb23cc80a713c7db2b9a5fc222c30f35551931742` | Declares `http://purl.org/spar/frbr`; no imports. |

The `import_map` also records `https://hisqu.de/fco#` → `https://hisqu.de/fco`.
These mappings resolve imports without changing ontology bytes or asserting that
the different IRIs are officially equivalent. The HiCO conversion used ROBOT
1.9.10 only during preparation; runtime loads the pinned Turtle via the same
verified Git reader as every other module. Source attribution and exact tool
hashes are retained in the provenance artifact.

The candidate exploratory configuration is thus six explicit Core roots at exact
commit `ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4`, three recorded provisional
file identifiers, the explicit import mappings, and immutable Git pins for every
external and transitive dependency. The isolated local `SnapshotResolver`
verified the Git pins and replayed the historical manifest using the shared
Mongo cache. Authenticated current and historical snapshot API reads returned
200 for closure `23efb5579913fc4712aeee4cca3574b67bde5a1ce25ea7168c13be7d3c47b7b3`:
15 modules, 15 import edges and 7,805 combined RDF triples. A Mode A request
for real local record `10100081` passed `prepare_modelling_request` without a
provider call. Local thread capabilities report datamodel readiness; annotation
and publication remain unavailable. No paid generation run or semantic
acceptance is claimed.

An authenticated browser check on 2026-09-24 opened the dedicated local
`thread_core_activation_review` datamodel thread with record `10100081` linked.
The old Core-unavailable warning was absent and the model picker loaded from
the real catalog (`/api/models/catalog` returned 200). Opening the generation
panel caused no generation API request or page error; the Start generation
button was not used. The ignored local evidence is in
`.local/core-preparation/browser-acceptance.json` and
`.local/core-preparation/core-activation-thread.png`.
Every later Core change requires a newly recorded commit and closure identity;
a moving branch name is not the run identity. Official ontology identities and
external-source semantics are reviewed before authoritative release.

This source commit contains CQ Markdown under `src/cq/` but no path named for
SHACL shapes, annotation labels, guidelines or a workflow prompt. The first Mode A
modelling run can propose CQs from intent without a reviewed CQ catalogue, shapes,
expected answers or annotation labels. The local runtime now wires a commit-pinned
`rg_modelling_v1` prompt, all six module owners and the provisional `rgo_core`
writable target against the resolved closure. An annotation
stage separately needs pinned guidelines with explicit `#### Label:` sections and
its own prompt. The CQ Markdown is not an approved executable query/expected-answer
catalogue. Do not generate historical gold or mandatory SHACL rules from these gaps;
review them for semantic release under the [intent-led CQ workflow](../IntentCQWorkflow.md).
