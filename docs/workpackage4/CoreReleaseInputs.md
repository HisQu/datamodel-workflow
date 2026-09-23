# Core release inputs still required

The remote `HisQu/Ontology-Development` `core` head was checked on 2026-09-23:
`ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4`. It is still the candidate used by the
read-only preview, not an approved complete imported closure. See the detailed
[baseline evidence](../workpackage1/CoreOntologyBaseline.md).

| Input | Current state | Decision needed before activation |
|---|---|---|
| Six owned modules | `fco`, `fco_extraction`, `rgo_core`, `rgo_bibliography`, `rgo_events`, `rgo_geo` | Confirm editable source paths and ownership at the chosen commit. |
| Ontology/import declarations | Bibliography, events and geo lack declarations in the candidate set | Ontology owner confirms declarations and intended import relationships. |
| FCO identity | Imported and declared FCO IRIs differ, including a trailing `#` | Confirm an explicit alias or fix the source; do not infer an alias silently. |
| External imports | PROV-O, Web Annotation, HiCO and Viewsari lack approved immutable pins | Supply repository/path/commit or reviewed vendored bytes, exact ontology IRI and redistribution policy. |
| Contract artifacts | Shapes, CQs, expected-answer fixtures, labels and guidelines need an explicit module association | Confirm which reviewed artifacts belong in this first closure. Generated suggestions remain proposals. |
| Frontend consumption | Patrick's six-module workflow is separately owned | Agree which recorded closure/ref the viewer and generation attempt consume. |

Johannes can review both operator and historian acceptance. Domain review should
cover five intent-derived competency questions with small expected-answer datasets,
including deliberately empty answers, and which data requirements should become
SHACL constraints. OWL-to-SHACL suggestions do not establish mandatory data fields.
The optional ODK pilot uses these same sources and fixtures.

No upstream ontology was rewritten to bypass these decisions. The server's
`snapshot_catalog` remains unset, so `/api/datamodel/snapshots/current` returns a
clear 409 rather than claiming the six preview files form a complete closure.
The preview remains available independently.
