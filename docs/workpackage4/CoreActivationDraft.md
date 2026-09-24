# Core snapshot activation: evidence and configuration draft

This is an integration draft for the six-module Core baseline already selected by
Johannes, not an activated `snapshot_catalog` or a historian-approved release.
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

The current resolver accepts one exact configured ontology IRI per module, parses
Turtle independently, and follows only explicit `owl:imports`. It does not
dereference imports. An `import_map` can express the FCO alias, but it cannot
decide whether the three undeclared modules should remain independently
versioned or how their official ontology IRIs should be named. It does allow
explicit provisional per-file identifiers without changing the source bytes.
Record these as manifest configuration choices, not declarations made by Core.

Candidate **external source evidence**, not yet configured import pins:

| Requested import | Candidate source and exact observed bytes | Remaining decision |
|---|---|---|
| `http://www.w3.org/ns/prov#` | [W3C PROV-O Turtle](https://www.w3.org/ns/prov-o.ttl): 68,795 bytes, SHA-256 `7d203989f67b38bca572253942acc5a1bf24ce3ccfece16f072dcb4be2b79a96`; no imports observed. | Pin exact bytes in an immutable, redistributable Git source; distinguish this from the broader `prov.ttl` umbrella. |
| `http://www.w3.org/ns/oa#` | [W3C Web Annotation Turtle](https://www.w3.org/ns/oa.ttl): 21,632 bytes, SHA-256 `f661e37d33bf29176390101687711734a7e33a716bdecfb66b90c732373d7af5`; no imports observed. | Pin exact bytes and map ontology identity precisely. |
| `http://purl.org/emmedi/hico` | [HiCO source](https://github.com/marilenadaquino/hico), Git commit `a8d11ca695ba9552aead3ae45a0cd4f0f1db3b22`, `current/hico.owl`: 18,185 bytes, SHA-256 `a237d272348069b70833888923bd2631300168428afd7f913bdc5397535c0f4b`. | Core comments refer to HiCO 2.0. This file is OWL/XML, while the current snapshot builder accepts Turtle only. Implement a deterministic Turtle transformation with exact input/output hashes and record the chosen source variant for release review. |
| `https://viewsari.ise.fiz-karlsruhe.de/ontology/` | [Viewsari source](https://github.com/ISE-FIZKarlsruhe/viewsari), Git commit `e715c09b659735c1933084aa8a1bd01f3423f8a9`, `data/ontology/viewsari_ontology_docs/doc/ontology.ttl`: 55,077 bytes, SHA-256 `eb18c53815b7ea4940f2d1eb8293424c4eed889ce7b5755f8204e32d6de0bcfc`. | Research and pin its dated DoCO, FaBiO and PROV-O imports plus Web Annotation. Record this source variant for release review. |

The candidate exploratory configuration is thus six explicit Core roots at exact
commit `ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4`, three recorded provisional
file identifiers, the explicit FCO alias, and immutable Git pins for every external
and transitive dependency. DMW can prepare and test that configuration under the
already approved six-file baseline. The local `snapshot_catalog` is currently unset;
do not report an active closure until `SnapshotResolver.resolve` verifies all pins.
Every later Core change requires a newly recorded commit and closure identity;
a moving branch name is not the run identity. Official ontology identities and
external-source semantics are reviewed before authoritative release.

This source commit contains CQ Markdown under `src/cq/` but no path named for
SHACL shapes, annotation labels, guidelines or a workflow prompt. The first Mode A
modelling run can propose CQs from intent without a reviewed CQ catalogue, shapes,
expected answers or annotation labels. DMW must wire a commit-pinned modelling
prompt, module ownership and writable target against the resolved closure; its
bundled `rg_modelling_v1` prompt provides a candidate starting recipe. An annotation
stage separately needs pinned guidelines with explicit `#### Label:` sections and
its own prompt. The CQ Markdown is not an approved executable query/expected-answer
catalogue. Do not generate historical gold or mandatory SHACL rules from these gaps;
review them for semantic release under the [intent-led CQ workflow](../IntentCQWorkflow.md).
