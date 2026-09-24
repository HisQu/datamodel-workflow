# Selected Core baseline and remaining integration inputs

## Current local review candidate (2026-09-24)

The local catalogue/preview now pins `coreApplied` commit
`0147610afa1aa88aba2f2d1293f38295a796650a`, based on Daniel's unchanged `core`
commit `ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4`. It changes exactly one domain
reference: `rgo:attachedToInstitution` now refers to the existing
`https://hisqu.de/ontology#Benefice` declaration. Johannes approved the one-line correction for [Core PR #68](https://github.com/HisQu/Ontology-Development/pull/68); merge remains with the ontology owner. [Review the branch diff](https://github.com/HisQu/Ontology-Development/compare/core...coreApplied).

The corrected resolver fetched external schema definitions without a vocabulary
allowlist. The local schema-2 snapshot is
`e5f4af4f4d211724b559f05056da995bb5afed7c6fe02cddb1bf39c52cbf56ae`:
15 Git modules plus 8 read-only Linked Data documents. Current/historical HTTP
reads, offline replay, and preparation for record `10100081` passed without a
provider call. The original schema-1 snapshot below remains readable.

SKOS, DCMI, BIBO and OWL-Time terms were resolved; they were not invalid Core
terms. The selected Core reference `doap:repository` still has an unavailable
public RDF endpoint (TLS verification failure). This is recorded as a dependency
retrieval diagnostic, not corrected by changing Core or disabling TLS. Other
unused dependency metadata diagnostics remain visible in the manifest. Vocabulary
checking scopes project references separately from read-only dependency definitions;
see [WP10](../Workpackage10.md). This is an exploratory baseline, not release acceptance.

## Original activation record

The remote `HisQu/Ontology-Development` `core` head was rechecked on 2026-09-24:
`ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4`, authored by Daniel Motz. Johannes has
confirmed this six-module set as the starting baseline, with development continuing
on Core. No further ontology-selection approval is needed. The isolated local
runtime now has a verified exploratory import closure. See the detailed
[baseline evidence](../workpackage1/CoreOntologyBaseline.md).
The [activation record](CoreActivationDraft.md) records immutable external byte
pins and the provisional ontology identities.

**Subsequent real-run evidence:** the [WP11 proposal and correction](../workpackage11/RealCoreReview.md)
now exercise this exact closure with KISSKI. The shared vocabulary check exposes
23 unresolved references already in the unchanged baseline, separately from 12
new unsupported terms in that draft. These are semantic release/check-policy
issues; successful snapshot resolution alone does not establish a valid model.

| Input | Current state | Engineering path for an initial exploratory Mode A run |
|---|---|---|
| Six owned modules | Selected by Johannes: `fco`, `fco_extraction`, `rgo_core`, `rgo_bibliography`, `rgo_events`, `rgo_geo` in `src/ontology/` | Selection is settled. Keep this inventory and record exact successor commits as development proceeds. |
| Three undeclared modules | Bibliography, events and geo have no `owl:Ontology` declaration or `owl:imports`; they share a term namespace. | Distinct, stable per-file identifiers are configured with `declaration_present=false`; all six modules are explicit roots. These identifiers remain provisional, not official ontology IRIs or new source declarations. |
| FCO identity | `fco_extraction` and `rgo_core` import `https://hisqu.de/fco#`, while FCO declares `https://hisqu.de/fco`. | The resolver's explicit `fco#` to `fco` alias is recorded in the closure; source bytes are unchanged. |
| External imports | Exact Git source pins and hashes are recorded for PROV-O, Web Annotation, Viewsari, DoCO, FaBiO, DEO, PO and FRBR. The HiCO 2.0 Turtle conversion and provenance artifact are pinned to DMW commit `35454141b422431d34b2064ed60455729eba7243`. | The [catalog candidate](core-catalog.json) resolved through the existing Git reader locally. Keep the selected HiCO and Viewsari variants provisional for release review. |
| Runtime wiring | The isolated local configuration now has the pinned `snapshot_catalog`, all six knowledge owners, `rgo_core` as provisional writable target and a commit-pinned modelling prompt. | Keep these pins and the closure hash attached to attempts; replace them deliberately when Core advances. This is technical local activation, not semantic release approval. |
| Frontend consumption | Patrick's six-module interface remains separately owned; the current preview is independent of generation. | Expose the resolved manifest and closure identity through the existing backend contract so the viewer and generation can use the same recorded baseline. Preserve the distinction between a preview and a resolved closure. |

On 2026-09-24, after the DMW HiCO asset commit
`35454141b422431d34b2064ed60455729eba7243`, the isolated local
`SnapshotResolver` verified all Git source pins using the shared Mongo cache and
replayed the historical manifest. Authenticated current and historical snapshot
API reads returned 200 for closure
`23efb5579913fc4712aeee4cca3574b67bde5a1ce25ea7168c13be7d3c47b7b3`:
15 modules, 15 import edges and 7,805 RDF triples. A real local record
(`10100081`) passed `prepare_modelling_request` without a provider call. Thread
capabilities now report datamodel generation ready; annotation and publication
remain unavailable because their separate inputs are unset. These checks show
technical readiness of this local configuration, not a paid generation run or
semantic acceptance.

The authenticated local browser also opened
`/app?view=threads&thread=thread_core_activation_review` for a datamodel
intent linked to `10100081`. The Core-unavailable warning was absent; the
model picker loaded and no generation request was sent. See the ignored local
browser evidence named in the [activation record](CoreActivationDraft.md).

The local Mode A preparation path now has a resolved, pinned TBox import closure,
matching module ownership, `rgo_core` as provisional writable target and a
commit-pinned `rg_modelling_v1` prompt. That prompt starts by proposing CQs from
the user's intent and can prepare without a reviewed CQ catalogue, SHACL shapes,
expected answers or annotation guidelines. A paid generation attempt still
requires an explicit run action.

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

No upstream ontology was rewritten to bypass these decisions. The local
`snapshot_catalog` is active with a verified closure; the six-file viewer preview
is still a distinct read path. The [activation record](CoreActivationDraft.md)
lists every external pin, import mapping and HiCO transformation. WP27 import
and WP29 pipeline/editor engineering can continue while semantic release
evidence is prepared.

For a local technical recheck, start the backend and worker with the approved
nonsecret local project configuration, then request authenticated
`GET /api/datamodel/snapshots/current` and
`GET /api/datamodel/snapshots/{closure_sha256}`. The historical endpoint can replay the original closure above. Current reads
return the local review candidate recorded at the top of this document. Request
`GET /api/threads/capabilities` and confirm datamodel readiness. Finally,
prepare a datamodel request for a permitted record such as `10100081` and stop
before the generation action. This exercises source, ownership and prompt pins
without a provider call.
