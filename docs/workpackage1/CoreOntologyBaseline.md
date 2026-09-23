# Selected Core Ontology starting baseline

Selected by Johannes: the six-module set on `Ontology-Development/core`. Verified against the remote branch on 2026-09-22 using Git, without changing the ontology working tree. Starting revision: `ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4` (commit subject: `reuse: add Frank`). This pins the observed source, not a completed release or approved gold dataset.

Confirmed by Johannes on 2026-09-23: this is Daniel's intended starting set and all
development proceeds from Core. GitHub identifies the unchanged head's author as
Friedrich Answin Daniel Motz. The six-module selection is approved as a development
baseline; it does not certify unresolved imports or synthetic/real evaluation
answers. Later Core revisions are adopted with an exact recorded pin for each run.
Pre-refactor ontology compatibility is outside the new contract.

Johannes represents both workflow-owner and historian review perspectives. Actual fixture/rubric approval remains pending. Patrick independently owns the ongoing frontend integration reported by Johannes; no frontend delivery or matching frontend revision was verified here.

Follow-up on 2026-09-23: [the baseline review](../workpackage2/BaselineReview-2026-09-23.md)
verifies Patrick's available viewer/processor work and the remaining integration
gap. The `core` revision above is unchanged; a read-only preview was authorized
without claiming a complete import closure or changing historical result versions.

## Verified files

Each file was parsed separately with RDFLib as Turtle, without resolving remote imports. All six parsed successfully. Triple counts describe parsing, not semantic validation. The hashes below cover exact Git blob bytes.

| File | Triples | Declared ontology IRI | SHA-256 |
|---|---|---|---|
| [fco.ttl](https://github.com/HisQu/Ontology-Development/blob/ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4/src/ontology/fco.ttl) | 502 | `https://hisqu.de/fco` | `1a63745503381486a03e69aaee0fa4b804ce5862a5cba3b070086ce97a39f7f2` |
| [fco_extraction.ttl](https://github.com/HisQu/Ontology-Development/blob/ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4/src/ontology/fco_extraction.ttl) | 213 | `https://hisqu.de/fcx` | `b19037137c3eeb53c6d728fd2027ff93503107f34a71f22397fae9c12cf45355` |
| [rgo_core.ttl](https://github.com/HisQu/Ontology-Development/blob/ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4/src/ontology/rgo_core.ttl) | 123 | `https://hisqu.de/rgo` | `f7c16e8989d42fa5ec3aaf36f7ff00cc7a99d49af2d405aa8bed04efd6630162` |
| [rgo_bibliography.ttl](https://github.com/HisQu/Ontology-Development/blob/ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4/src/ontology/rgo_bibliography.ttl) | 89 | None | `1f9415006c90b7236eb8b607cb363187def57d9e30e0b2c7ba6775634ab04a74` |
| [rgo_events.ttl](https://github.com/HisQu/Ontology-Development/blob/ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4/src/ontology/rgo_events.ttl) | 127 | None | `df93ab83149531b13471f63042901ae77fa7b81b9f9de99613c82bd0a284b663` |
| [rgo_geo.ttl](https://github.com/HisQu/Ontology-Development/blob/ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4/src/ontology/rgo_geo.ttl) | 9 | None | `ce37a6f2c2260f19b0574a5fd189d21df565fb459d1b97d27aa889ecffd8fb8e` |

## Observed imports

| Importing file | Imported IRI |
|---|---|
| `fco.ttl` | `http://www.w3.org/ns/prov#` |
| `fco.ttl` | `http://www.w3.org/ns/oa#` |
| `fco_extraction.ttl` | `https://hisqu.de/fco#` |
| `fco_extraction.ttl` | `http://www.w3.org/ns/prov#` |
| `fco_extraction.ttl` | `http://purl.org/emmedi/hico` |
| `rgo_core.ttl` | `http://www.w3.org/ns/prov#` |
| `rgo_core.ttl` | `https://viewsari.ise.fiz-karlsruhe.de/ontology/` |
| `rgo_core.ttl` | `https://hisqu.de/fco#` |

## Integration points to resolve

1. There are exactly six top-level ontology Turtle files, but not yet a complete six-module OWL import closure. `rgo_bibliography`, `rgo_events` and `rgo_geo` have no `owl:Ontology` declaration or `owl:imports`. They share vocabulary references, which do not automatically load those files.
2. `fco_extraction` and `rgo_core` import `https://hisqu.de/fco#`, while FCO declares its ontology as `https://hisqu.de/fco`. Exact IRI matching needs an explicit resolution policy or an upstream correction; do not silently assume these identifiers are equivalent.
3. External imports include PROV-O, Web Annotation, HiCO and Viewsari. Their immutable versions and local resolution mappings are not pinned by these six files. Decide the intended closure before reproducible reasoning/validation. No remote import was fetched by this check.
4. The pinned mockup README refers to `rgo_provenance.ttl`, which is absent from this branch. Treat that README as partly stale. The mockup is illustrative data, not a selected real-document evaluation corpus.

## Implementation handoff

The [candidate manifest](../../tests/fixtures/evaluation/manifest.json) explicitly lists all six files at this commit. Snapshot work in [Workpackage4](../Workpackage4.md) must load and identify that explicit set, then resolve imports through a reviewed mapping; following only `rgo_core` imports would omit part of the selected set. Do not rewrite the upstream ontology or invent dependency versions in this baseline package.

Use the selected inventory and coordinate import resolution and the snapshot
identity consumed by Patrick's frontend. Do not reopen the ontology-selection
decision. A later core-branch commit should replace this pin intentionally, with
the same checks repeated; the moving branch name is not a reproducible run identity.

Still needed: real source-document selection, source revisions/segments, prompt and CQ catalogue pins, agreed grading rubric and expected results, followed by Johannes approving both review perspectives.
