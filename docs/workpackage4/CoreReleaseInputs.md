# Selected Core baseline and remaining integration inputs

The remote `HisQu/Ontology-Development` `core` head was rechecked on 2026-09-24:
`ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4`, authored by Daniel Motz. Johannes has
confirmed this six-module set as the starting baseline, with development continuing
on Core. No further ontology-selection approval is needed. It is not yet a fully
resolved imported closure. See the detailed
[baseline evidence](../workpackage1/CoreOntologyBaseline.md).
The [activation evidence and configuration draft](CoreActivationDraft.md) records
candidate external byte pins and the exact unresolved ontology identities.

| Input | Current state | Engineering path for an initial exploratory Mode A run |
|---|---|---|
| Six owned modules | Selected by Johannes: `fco`, `fco_extraction`, `rgo_core`, `rgo_bibliography`, `rgo_events`, `rgo_geo` in `src/ontology/` | Selection is settled. Keep this inventory and record exact successor commits as development proceeds. |
| Three undeclared modules | Bibliography, events and geo have no `owl:Ontology` declaration or `owl:imports`; they share a term namespace. | Configure distinct, stable per-file identifiers for this manifest and keep `declaration_present=false`. Include all six as explicit roots. Record that these identifiers are provisional, not official ontology IRIs or new source declarations. |
| FCO identity | `fco_extraction` and `rgo_core` import `https://hisqu.de/fco#`, while FCO declares `https://hisqu.de/fco`. | Configure the resolver's explicit `fco#` to `fco` alias and record it in the closure; do not change source bytes silently. |
| External imports | PROV-O, Web Annotation, HiCO and Viewsari, including Viewsari's transitive imports, do not yet have an immutable configured closure. | DMW researches and pins exact source and converted bytes, maps declared identities and transitive imports, and verifies the resulting closure. Record the chosen HiCO and Viewsari variants as provisional for review. |
| Runtime wiring | The isolated local configuration exposes the six files as a preview but has no `snapshot_catalog`, module ownership or pinned modelling prompt. | DMW implementers configure and verify these against the pinned closure and an explicit provisional writable target. This is technical implementation work, not a request for the user to edit settings. |
| Frontend consumption | Patrick's six-module interface remains separately owned; the current preview is independent of generation. | Expose the resolved manifest and closure identity through the existing backend contract so the viewer and generation can use the same recorded baseline. Preserve the distinction between a preview and a resolved closure. |

On 2026-09-24, the authenticated local API returned 409, `Snapshot catalog is not configured`, for `/api/datamodel/snapshots/current`. `/api/threads/capabilities` reported that intent can be saved and datamodel generation is unavailable because Core snapshot, knowledge ownership and modelling configuration are unset. The separate annotation stage also lacks its pinned prompt. These are current local runtime facts, not evidence that the selected six-module baseline has changed.

An initial Mode A modelling run needs a resolved, pinned TBox import closure, matching module ownership, a writable target, and a commit-pinned modelling prompt. The existing `rg_modelling_v1` prompt starts by proposing CQs from the user's intent. It can prepare with no pinned CQ catalogue, SHACL shapes, expected answers or annotation guidelines. DMW can prepare and test a provisional configuration under the already approved six-file baseline; a paid generation attempt still requires an explicit run action. The current local runtime is not configured or active.

For semantic release and historical acceptance, Johannes can review both operator
and historian perspectives. Review should cover five intent-derived competency
questions with small expected-answer datasets, including deliberately empty answers,
and which data requirements should become SHACL constraints. OWL-to-SHACL suggestions
do not establish mandatory data fields. The optional ODK pilot uses these sources and
fixtures. These reviewed artifacts are not prerequisites for the first Mode A proposal;
see the [intent-led CQ workflow](../IntentCQWorkflow.md).

Before an authoritative Core release, the ontology owner reviews the provisional
identifiers and intended relationships of the three undeclared modules, the FCO
alias or a source correction, and the selected external variants and import pins.
That review may produce a new Core revision and closure. An exploratory closure
records its assumptions and does not claim these choices are official.

Pre-refactor ontology versions, missing old label files and migration of their
generated results are not acceptance gates. Snapshot history starts with new work
under this baseline and remains necessary as Core changes. Existing old records
stay in the preserved original setup; no destructive cleanup is implied.

No upstream ontology was rewritten to bypass these decisions. The server's
`snapshot_catalog` remains unset, so the preview remains distinct from a resolved
closure. WP27 import and WP29 pipeline/editor engineering can continue while the
Core closure and later semantic release evidence are prepared.
