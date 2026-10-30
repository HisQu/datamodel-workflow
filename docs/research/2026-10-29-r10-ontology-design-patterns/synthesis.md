# R10 synthesis: ontology design patterns for DMW

Research intake checked on **2026-10-29**. This is evidence and proposals for the
ontology-patterns design and later PK-6. It does not accept a design or change an ontology.

[Task](../tasks/2026-10-29-R10-ontology-design-patterns.md) ·
[Unchanged original](original-report.md) ·
[Citation audit and references](../literature/2026-10-29-r10-citation-audit.md) ·
[Source notes and indexes](../wiki/Ontology%20design%20patterns%20R10.md).

The original ends mid-sentence in its uncertain-dates section. Its tool-internal citation
markers contain no URLs. The audit independently resolves 39 named source units: 25
support their bounded claims and 14 support them partly. All exist; none was established
as invented. This is a source-row count, not a claim-level accuracy score. Reading was
limited to the sections recorded in each source note. The missing report text and its
original source revisions have not been recovered.

## What the evidence supports

### CQs can guide reviewed pattern reuse

XD and MOMo give a documented sequence: clarify requirements, choose a small modelling
problem, compare its CQs with candidate patterns, specialise a suitable pattern, then
integrate and check the module. MOMo adds diagrams as a way to discuss structure before
OWL generation. Its selection rule depends on the use case and ontological commitments,
not just matching labels (LIT-1060, LIT-1065).

ArCo is a substantial cultural-heritage application. It links requirements, pattern
specialisations, tests and OPLa annotations (LIT-1061, LIT-1062). Polifonia adds a useful
warning: domain-expert questions can be vague or contain several requirements. Its IDEA
prototypes help compare and refine CQs with sentence embeddings and expert discussion
(LIT-1063, LIT-1064). An independent digital-product-passport application explicitly
follows MOMo from requirements to CQs, patterns and OWL (LIT-1067).

These are credible method and case-study precedents. They do not compare DMW's proposed
workflow with alternatives. CoModIDE's usability evaluation concerns graphical modelling
tasks; its implementation is a Java/Protégé plug-in (LIT-1065, LIT-1066). FrODO is a
different aid: FRED frame semantics turn CQs into ontology drafts. The inspected abstract
reports a user study, but this intake did not check its effect sizes (LIT-1068).

**DMW inference:** a pattern specialisation can be a small, reviewable change set linked
to its motivating CQs, source pattern/version and validation results. The publications
support the modelling sequence. DMW's change-set contract and acceptance rules remain
local design decisions. A pattern match cannot approve its own change.

### A curated registry is more defensible than a bulk import

The portal remains available (LIT-957). The ODPA GitHub contribution rules request a
diagram, formalisation and OPLa-CP metadata. There is no clear repository-wide licence
or systematic SHACL distribution (LIT-1070). Its examples differ markedly: the
ComputationalEnvironment, situation, part-of and participation entries provide CQs;
the person-role and classification entries do not. Classification also has placeholder
description fields (LIT-1071, LIT-1078–LIT-1082). A catalogue entry is a candidate, not
an approved modelling solution.

MODL offers more consistent OWL/OPLa documentation, including a CQ section and useful
role, provenance, naming and temporal structures. Its repository is CC-BY-SA-4.0;
the 2019 paper is CC BY 4.0 (LIT-1072, LIT-1073). CS-MODL contributes 104 simple RDFS
micropatterns generated from common nouns. Both its paper and repository establish
LGPL-2.1 for artefacts; the original report left this unnecessarily unresolved. That
collection is not evidence of semantic correctness or CQ-based pattern retrieval
(LIT-1074, LIT-1075).

DigiKAR is the most direct inspected historical-data precedent. It derives CQs from
user stories and selects or extends patterns to form a CRM/CRMgeo application profile,
using SHACL to constrain allowed combinations. Its catalogue and separate CQ collection
are CC BY 4.0 (LIT-1076, LIT-1077). This is project documentation and an inspectable
artefact, not a comparative experiment demonstrating that SHACL patterns are superior.

**DMW inference:** curate a small registry with source/version, licence, intended CQs,
modelling commitments, accepted OWL fragment and application-profile constraints.
Missing licence or CQ metadata should remain visible. SHACL is a good constraint
mechanism with a direct DigiKAR precedent, but it does not replace OWL semantics or
prove a source assertion true (LIT-016). Check OWL RL compatibility separately: none of
the catalogues guarantees that every imported pattern or dependency belongs to RL
(LIT-251). This intake ran neither reasoners nor validators.

### Documentary assertions and scholarly arguments have different jobs

FPO keeps a source assertion distinct from the person or place it concerns. References
can carry roles and source name forms. Its author describes a core drawn from six KCL
projects, while explicitly warning that the earlier relational projects do not implement
this ontology in full (LIT-1083). Beretta distinguishes source contents from conclusions
reconstructed by historians; the original report incorrectly calls this paper “Bikakis
et al.” (LIT-1084). Beyond 2022 supplies an independent CQ-driven example using CRM,
named graphs and provenance to manage evolving sets of factoids (LIT-1085).

CRMinf 1.2.1 is a checked stable April 2026 release. It models argumentation, beliefs,
propositions, adoption and provenance assessment. Its belief-value system is flexible,
but requires room for TRUE, FALSE and UNKNOWN (LIT-969). A confidence number alone
does not capture the actor, proposition, premises or reason for adopting a belief.

**DMW inference:** make ordinary documentary assertions concise and source-linked;
add argumentation when scholars assess or reconcile them. Keep these responsibilities
distinct while allowing links between them. This is a complexity and semantics judgement,
not a measured comparison of FPO against CRMinf. CRMinf itself relates attribute
assignment to argumentation, so the distinction should not prohibit interoperability.
Named graphs are one published grouping approach, not a new DMW storage requirement.

### Dates need bounds and source expressions

CRM 7.1.3 E52/P81/P82 distinguish a period known to be covered from the wider period
within which something occurred. Official RDF guidance describes four boundary
properties: P82a/P82b for outer limits and P81a/P81b for inner limits (LIT-1086).
Inner bounds may be unknown. Do not manufacture a guaranteed interval from an uncertain
point event or interpret these values as probabilities.

Ogawa, Nagasaki and Ohmukai describe an FPO extension with relative event sequencing
and EntityInContext, demonstrated on *Bellum Gallicum*. Here that claim is checked only
against the institutional abstract; the full experiment remains unreviewed (LIT-1087).

**DMW inference:** retain the documentary date expression, justified normalised bounds
and relative ordering as distinct information. Calendar interpretation, feast-day
conversion, precision and the source of normalisation need explicit choices before an
E52 profile is accepted. The evidence does not supply those choices for papal registers.

Linked Places offers a useful, narrower precedent: names, geometries, types and relations
can carry temporal scope (LIT-1088). This does not solve all personal name variants,
historical place identity or boundary change. FRBRoo/LRMoo are bibliographic models;
their existence does not justify importing them for every office, benefice or assertion
(LIT-1089, LIT-1090). DigiKAR's older use of CRMgeo is not proof that its profile works
unchanged with current CRMgeo releases (LIT-1091).

### LLMs can propose; this report does not establish autonomous selection

Ontogenia supplies the clearest directly named experiment: 14 African Wildlife CQs,
eight patterns selected by ontology experts, GPT-4 Turbo `gpt-4-1106-preview`, and four
prompt conditions with/without patterns and metacognitive prompting. The study uses
OntoMetrics, OOPS! and expert review. Pattern conditions produce larger outputs, but
also use `hasPart` as a class; multiple domain/range declarations and poor property
choices remain. Automatic pattern selection is future work (LIT-1069).

This is a small supplied-pattern experiment. It gives no catalogue retrieval precision,
recall, ranking benchmark or demonstrated historical-domain specialisation quality.
The report's broad claim that newer LLM pipelines improve generation/reuse/validation
has no named studies in the surviving text. IDEA's embeddings and CS-MODL's noun-based
generation answer different questions (LIT-1064, LIT-1074). This intake does not turn
one older experiment into a claim about the capabilities of all October 2026 models.

OPLa can record that a module reuses or specialises a pattern; OPLa-CP adds content/use
metadata (LIT-1092, LIT-1093). They are machine-readable artefacts, not inherently tied
to a Java runtime. IDEA and FrODO provide concrete Python precedents for parts of the
workflow. None is a checked, complete browser-based ODP editor or a production DMW
integration. Tool maturity outside Protégé remains a gap.

## Corrections, disagreements and overreach

The sources are mostly complementary; this is not a direct comparative literature
review with competing systems under the same workload. Their tensions still matter:

- Tudorache's survey and ArCo describe reuse/tooling difficulties despite working
  pattern methods. Successful case studies do not establish routine industry adoption.
- MOMo's contextual pattern choice requires human judgement. Ontogenia supplies
  preselected patterns and still finds errors. More axioms do not mean better answers.
- MODL's uniform documentation contrasts with incomplete ODPA entries. DigiKAR uses
  SHACL centrally; the inspected general libraries are OWL/OPLa or RDFS centred.
- FPO describes documentary assertions; Beretta separates these from reconstruction;
  CRMinf models justification. None mandates a single combined pattern for all three.
- The survey is by **Tania Tudorache**, not Hitzler/Janowicz/Tudorache. The OntoME paper
  is by **Francesco Beretta**, not its editors. Ontogenia's event is ESWC 2024, while its
  published chapter is dated **2025**.
- ODPA's July timestamp is not the latest commit date: the API returns a September tip
  alongside a July `pushed_at`. MODL's “v2.0 forthcoming” is still README text, not a
  released version or evidence of imminent delivery. CS-MODL's artefact licence is
  available. The detailed repository ledger in the audit preserves these distinctions.

## Missing material against the five task items

| Task item | Surviving coverage | Missing or still unknown |
|---|---|---|
| 1. CQ/pattern methods and practice since 2020 | XD, MOMo, ArCo, Polifonia, DPP and FrODO narratives survive. | Comparative costs, null results, adoption prevalence and a systematic 2020–2026 search are absent. Case studies do not establish them. |
| 2. Maintained catalogues: availability, licence, formats, CQs, SHACL | Comparison table survives; this audit independently checks its named resources. | No reproducible coverage/completeness test, pinned original revisions or guarantee of continued maintenance. Empty CQ fields and absent SHACL packaging need per-pattern checks. |
| 3. Historical/prosopographical patterns | Roles and assertions survive; uncertain dates stop at “The last cate”. | Rest of the date discussion, detailed name variants and changing places, worked papal-register examples, and relative-date/calendar rules. FRBRoo/LRMoo are merely named, without demonstrated need or compatibility. |
| 4. LLM selection/matching/specialisation: methods, measured quality, failures | Executive paragraph about Ontogenia survives. This intake independently checks its method and failure discussion. | Dedicated studies section, comparative retrieval/ranking measures, catalogue-scale selection, historical specialisation tests, current-model evaluation and the unnamed newer studies. The original's numerical tables are not supplied. |
| 5. Annotation vocabularies and tools outside Java/Protégé | OPLa is mentioned; CoModIDE's Protégé dependency is stated. This intake independently checks OPLa/core/CP and Python tools. | Dedicated section, alternative annotation comparison, non-Java editor/integration evaluation, maintenance commitments and end-to-end tool tests. |

The report also lacks its full bibliography and direct source links. Independent
resolution repairs citable identities; it cannot restore the missing prose, original
search process or evidence attached to each internal marker. None of these residuals
was silently filled by treating a recommendation as a verified result.

## New DMW implications

These are proposals for the design owner, recorded in
[IMP-210–IMP-216](../implications-for-dmw.md#r10-ontology-design-patterns-2026-10-29):

- **IMP-210:** curate a small internal registry with version, licence and CQ evidence.
- **IMP-211:** link pattern specialisations and their checks to reviewable change sets.
- **IMP-212:** use SHACL application profiles while checking OWL RL compatibility separately.
- **IMP-213:** distinguish documentary assertions from scholarly argumentation and link them.
- **IMP-214:** preserve source date expressions, justified E52 bounds and relative ordering.
- **IMP-215:** evaluate LLM pattern proposals against expert-reviewed CQs and failure cases.
- **IMP-216:** record pattern provenance with OPLa and pin model/tool versions before reuse.
