---
key: tsaneva2026restrictions
aliases: ["LIT-940"]
status: skimmed
relevance: core
lit_ids: ["LIT-940"]
tags: [ontology-workflow-evaluation]
---
<!-- meta -->
# Knowledge Engineering With Large Language Models: A Capability Assessment in Evaluating Ontology Property Restrictions

**Stefani Tsaneva, Guntur Budi Herwanto, Majlinda Llugiqi, Marta Sabou** | Semantic Web 17(6), article 22104968261499449 | 2026

**Full citation:** Stefani Tsaneva; Guntur Budi Herwanto; Majlinda Llugiqi; Marta Sabou. 2026. Knowledge Engineering With Large Language Models: A Capability Assessment in Evaluating Ontology Property Restrictions. Semantic Web 17(6), article 22104968261499449. https://doi.org/10.1177/22104968261499449. Checked 2026-10-27.

No local open-access PDF recorded; this may be a document or software source. | 10.1177/22104968261499449 | https://journals.sagepub.com/doi/10.1177/22104968261499449 | https://www.semantic-web-journal.net/system/files/swj4073.pdf | https://api.crossref.org/works/10.1177/22104968261499449 | https://www.semantic-web-journal.net/node/4073

Key: `tsaneva2026restrictions` | Area: `ontology-workflow-evaluation` | Type: `paper`

LIT IDs: LIT-940

Metadata checked: 2026-10-27 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "status": "skimmed",
  "summary": "An expert-annotated benchmark tests detection, classification, explanation and generation/correction of OWL property restrictions against stated modeling intent. Results vary by subtask, and even the strongest tested models make substantial mistakes. The inspected evidence is the publicly hosted journal manuscript, not the blocked SAGE version of record.",
  "claims": [
    {
      "claim_id": "DM-940-C1",
      "claim": "Four distinct property-restriction evaluation tasks are benchmarked against modeling intent.",
      "primary_source_locator": "swj4073 §§3–5, especially §4.2 and Table 2",
      "checked_date": "2026-10-27",
      "outcome": "supported",
      "finding": "A 585-ontology collection yields 31 selected ontologies, 96 intent/axiom pairs, 14 pilot exclusions and 82 evaluation axioms. Classification and explanation use 29 issue cases; detection and generation use 82 axioms."
    },
    {
      "claim_id": "DM-940-C2",
      "claim": "Different tested models lead different tasks; candidate detection is not reliable autonomous review.",
      "primary_source_locator": "swj4073 §6.1 Table 3, §6.2 Table 4, §§6.3–6.4 Figures 7–8, §8",
      "checked_date": "2026-10-27",
      "outcome": "qualified",
      "finding": "DeepSeek V3 detection F1 65.71%; GPT-4o classification weighted F1 68.03%; Claude Sonnet explanation score 91.95% of the custom rubric and generation accuracy 79.27%. These are different endpoints and denominators, not a common accuracy ranking. Table 3 was visually inspected. Final SAGE tables were unavailable."
    },
    {
      "claim_id": "DM-940-C3",
      "claim": "Passing syntax or logical consistency checks does not establish agreement with intended meaning.",
      "primary_source_locator": "swj4073 introduction example, §5.2 syntax-validation procedure and §6.4",
      "checked_date": "2026-10-27",
      "outcome": "supported",
      "finding": "RDFLib parsing and up to three refinement attempts precede expert semantic assessment. Generated axioms can remain over-restrictive or omit intended restrictions. This is not an empirical SHACL evaluation."
    }
  ],
  "date_status": "Crossref: online publication 2026-10-23; print issue November 2026, volume 17 issue 6. The inspected manuscript is an earlier journal-hosted version; final-version equivalence is not claimed.",
  "read": {
    "status": "skimmed",
    "sections": [
      "swj4073 manuscript: abstract, introduction, §§3–6, §8 limitations, Appendix B",
      "Table 2 setup; Tables 3–4; Figures 7–8 and accompanying results prose",
      "Table 3 PDF page 16 visually checked"
    ],
    "limit": "Selected full-text sections of the 32-page journal manuscript swj4073; not a complete read/study, and not a verification of the final SAGE text."
  },
  "evidence_scope": "Selected full-text sections of the 32-page journal manuscript swj4073; not a complete read/study, and not a verification of the final SAGE text."
}
```
<!-- /meta -->

## Read record

Selected full-text sections of the 32-page journal manuscript swj4073; not a complete read/study, and not a verification of the final SAGE text.

Inspected: swj4073 manuscript: abstract, introduction, §§3–6, §8 limitations, Appendix B; Table 2 setup; Tables 3–4; Figures 7–8 and accompanying results prose; Table 3 PDF page 16 visually checked.

Crossref: online publication 2026-10-23; print issue November 2026, volume 17 issue 6. The inspected manuscript is an earlier journal-hosted version; final-version equivalence is not claimed.

## Claims and primary-source checks

- **DM-940-C1 — supported**: Four distinct property-restriction evaluation tasks are benchmarked against modeling intent. A 585-ontology collection yields 31 selected ontologies, 96 intent/axiom pairs, 14 pilot exclusions and 82 evaluation axioms. Classification and explanation use 29 issue cases; detection and generation use 82 axioms. Locator: swj4073 §§3–5, especially §4.2 and Table 2; checked 2026-10-27.
- **DM-940-C2 — qualified**: Different tested models lead different tasks; candidate detection is not reliable autonomous review. DeepSeek V3 detection F1 65.71%; GPT-4o classification weighted F1 68.03%; Claude Sonnet explanation score 91.95% of the custom rubric and generation accuracy 79.27%. These are different endpoints and denominators, not a common accuracy ranking. Table 3 was visually inspected. Final SAGE tables were unavailable. Locator: swj4073 §6.1 Table 3, §6.2 Table 4, §§6.3–6.4 Figures 7–8, §8; checked 2026-10-27.
- **DM-940-C3 — supported**: Passing syntax or logical consistency checks does not establish agreement with intended meaning. RDFLib parsing and up to three refinement attempts precede expert semantic assessment. Generated axioms can remain over-restrictive or omit intended restrictions. This is not an empirical SHACL evaluation. Locator: swj4073 introduction example, §5.2 syntax-validation procedure and §6.4; checked 2026-10-27.

## Numbers and setup

Setup: GPT-4o, Claude Sonnet 3.7, DeepSeek V3 and Llama 3.3 70B; prompt templates in Appendix A. Table 2 has 82 detection/generation inputs and 29 classification/explanation inputs. §5.2 sets temperature 0.7 for detection/classification/generation and 0.2 for explanation. Table 2 labels 29 issue cases, while Table 3 confusion matrices count 26 positives; this intake does not reconcile those scoring categories. Scores above are reported manuscript results, not reproduced; no hardware/runtime benchmark was performed. Most explanation and repair outputs were single-expert assessed after subset agreement checks.

## Techniques

Pair natural-language intent with an axiom; evaluate issue detection, issue type, explanation quality and candidate repair separately. Use parser feedback before expert semantic review.

## For DMW

[Proposal] Offer intent-aware issue candidates, explanations and repair diffs for human review in Threads. Keep RDF syntax checks, SHACL findings, OWL consistency and intent alignment separate. Re-check each proposed repair with formal tools and an authorized reviewer. The study supports task-specific evaluation, not permanent routing to the historical model winners.

## DMW compared with this source

These are research proposals, not design changes or implementation verification. See [IMP-190–IMP-193](../../../implications-for-dmw.md#daniel-motz-2026-10-27) and the [intake/access ledger](../../../literature/daniel-motz-2026-10-27-intake.md).

## Open questions

How well do these subtasks transfer from small student intent/axiom pairs to DMW ontology modules and their requirements? The manuscript does not establish that transfer.
