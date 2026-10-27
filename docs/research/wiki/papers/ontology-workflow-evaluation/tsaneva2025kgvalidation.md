---
key: tsaneva2025kgvalidation
aliases: ["LIT-941"]
status: skimmed
relevance: core
lit_ids: ["LIT-941"]
tags: [ontology-workflow-evaluation]
---
<!-- meta -->
# Knowledge graph validation by integrating LLMs and human-in-the-loop

**Stefani Tsaneva, Danilo Dessì, Francesco Osborne, Marta Sabou** | Information Processing & Management 62(5), 104145 | 2025

**Full citation:** Stefani Tsaneva; Danilo Dessì; Francesco Osborne; Marta Sabou. 2025. Knowledge graph validation by integrating LLMs and human-in-the-loop. Information Processing & Management 62(5), 104145. https://doi.org/10.1016/j.ipm.2025.104145. Checked 2026-10-27.

No local open-access PDF recorded; this may be a document or software source. | 10.1016/j.ipm.2025.104145 | https://doi.org/10.1016/j.ipm.2025.104145 | https://oro.open.ac.uk/103792/1/103792.pdf | https://www.boa.unimib.it/retrieve/b33d79d4-138c-4b90-9445-f2fa655929e5/Tsaneva-2025-Information%20Processing%20and%20Management-VoR.pdf | https://api.crossref.org/works/10.1016/j.ipm.2025.104145

Key: `tsaneva2025kgvalidation` | Area: `ontology-workflow-evaluation` | Type: `paper`

LIT IDs: LIT-941

Metadata checked: 2026-10-27 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "status": "skimmed",
  "summary": "Nine SCICERO validation workflows combine automated validators, LLM judgments and human review for CS-KG triples. Results favor selective human verification as a quality/effort trade-off. Fully manual validation has the highest simulated F1; the hybrid result is not an unconditional best score. The larger experiment reuses gold-standard expert annotations, while a smaller experiment recruits new reviewers.",
  "claims": [
    {
      "claim_id": "DM-941-C1",
      "claim": "Nine workflows are evaluated, including human verification triggered by validator disagreement.",
      "primary_source_locator": "VoR §4 and §5.1–5.3",
      "checked_date": "2026-10-27",
      "outcome": "supported",
      "finding": "Experiment A uses 3600 stratified triples and simulated human judgments sampled from existing expert labels. Experiment B uses a 600-triple subset with 333 triples newly reviewed by four PhD researchers. These samples are not the entire CS-KG."
    },
    {
      "claim_id": "DM-941-C2",
      "claim": "Integrated LLM validation improves precision but can lower recall and F1.",
      "primary_source_locator": "VoR Table 4, workflow 7 GPT-4o versus SCICERO",
      "checked_date": "2026-10-27",
      "outcome": "supported",
      "finding": "Reported precision/recall/F1: SCICERO 75/79/77%; workflow 7 GPT-4o 87/62/72%. Thus the precision gain is 12 percentage points, and F1 falls by 5 points. This is simulated-experiment evidence, not a DMW or whole-KG evaluation."
    },
    {
      "claim_id": "DM-941-C3",
      "claim": "Selective human review gives a useful trade-off, not the highest F1 across all conditions.",
      "primary_source_locator": "VoR Tables 4–5, §§6–7",
      "checked_date": "2026-10-27",
      "outcome": "qualified",
      "finding": "Table 4 workflow 5 Claude Sonnet has 78/86/82% precision/recall/F1 with 444 human annotations, but fully manual workflow 1 reaches 87% F1 with 3600 annotations. In Table 5 workflow 5 Claude Sonnet has 79% F1 with 75 human annotations, versus 75% baseline. Human-review savings count annotations, not measured active review time."
    }
  ],
  "date_status": "Crossref assigns September 2025, volume 62 issue 5. The PDF first page states available online 2025-04-09. Crossref's earlier license-start date is not substituted for that online date.",
  "read": {
    "status": "skimmed",
    "sections": [
      "Version-of-record institutional PDF: title/citation page, abstract, §§4–7",
      "§5 setup and Tables 2, 4–5 inspected through public web PDF extraction"
    ],
    "limit": "Selected full-text methods, results and limitations from the ORO VoR copy; 19 PDF pages including repository cover, 18 article pages. Not a full read/study; binary download was blocked locally."
  },
  "evidence_scope": "Selected full-text methods, results and limitations from the ORO VoR copy; 19 PDF pages including repository cover, 18 article pages. Not a full read/study; binary download was blocked locally."
}
```
<!-- /meta -->

## Read record

Selected full-text methods, results and limitations from the ORO VoR copy; 19 PDF pages including repository cover, 18 article pages. Not a full read/study; binary download was blocked locally.

Inspected: Version-of-record institutional PDF: title/citation page, abstract, §§4–7; §5 setup and Tables 2, 4–5 inspected through public web PDF extraction.

Crossref assigns September 2025, volume 62 issue 5. The PDF first page states available online 2025-04-09. Crossref's earlier license-start date is not substituted for that online date.

## Claims and primary-source checks

- **DM-941-C1 — supported**: Nine workflows are evaluated, including human verification triggered by validator disagreement. Experiment A uses 3600 stratified triples and simulated human judgments sampled from existing expert labels. Experiment B uses a 600-triple subset with 333 triples newly reviewed by four PhD researchers. These samples are not the entire CS-KG. Locator: VoR §4 and §5.1–5.3; checked 2026-10-27.
- **DM-941-C2 — supported**: Integrated LLM validation improves precision but can lower recall and F1. Reported precision/recall/F1: SCICERO 75/79/77%; workflow 7 GPT-4o 87/62/72%. Thus the precision gain is 12 percentage points, and F1 falls by 5 points. This is simulated-experiment evidence, not a DMW or whole-KG evaluation. Locator: VoR Table 4, workflow 7 GPT-4o versus SCICERO; checked 2026-10-27.
- **DM-941-C3 — qualified**: Selective human review gives a useful trade-off, not the highest F1 across all conditions. Table 4 workflow 5 Claude Sonnet has 78/86/82% precision/recall/F1 with 444 human annotations, but fully manual workflow 1 reaches 87% F1 with 3600 annotations. In Table 5 workflow 5 Claude Sonnet has 79% F1 with 75 human annotations, versus 75% baseline. Human-review savings count annotations, not measured active review time. Locator: VoR Tables 4–5, §§6–7; checked 2026-10-27.

## Numbers and setup

§5/Table 2: GPT-4o gpt-4o-2024-05-13, Claude claude-3-5-sonnet-20241022, Llama-3.3-70B-Instruct; default model settings. Batches of 100 context-free triples are queried three times and majority-voted. Human reviewers in Experiment B receive types and source-document identifiers. Hardware and elapsed costs were not checked; annotations are not a runtime or labor-time metric. Gold-standard reuse limits independence in Experiment A.

## Techniques

Keep existing transformer and ontology validators; add LLM judgments and route selected disagreements to human validators. Compare quality and annotation effort per workflow.

## For DMW

[Proposal] Test disagreement routing to human review in Threads, preserving the source, automated findings, candidate version and reviewer decision. Measure precision, recall, review counts and active time independently. Agreement between validators is not proof of correctness and does not waive DMW consistency or review rules.

## DMW compared with this source

These are research proposals, not design changes or implementation verification. See [IMP-190–IMP-193](../../../implications-for-dmw.md#daniel-motz-2026-10-27) and the [intake/access ledger](../../../literature/daniel-motz-2026-10-27-intake.md).

## Open questions

Does disagreement routing retain quality on DMW data and less experienced reviewers? How much active review time does it save? Neither is measured by this paper.
