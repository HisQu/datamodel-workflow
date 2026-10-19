---
key: zhao2024expel
aliases: ["LIT-685"]
status: skimmed
read: []
relevance: useful
dmw: []
lit_ids: ["LIT-685"]
tags: [agent-skills-process-learning]
---
<!-- meta -->
# ExpeL: LLM Agents Are Experiential Learners

**Zhao, Andrew, Huang, Daniel, Xu, Quentin, Lin, Matthieu, Liu, Yong-Jin, Huang, Gao** | AAAI 38(17):19632–19642 | 2024

**Full citation:** Zhao, Andrew, Huang, Daniel, Xu, Quentin, Lin, Matthieu, Liu, Yong-Jin, Huang, Gao; ExpeL: LLM Agents Are Experiential Learners; AAAI 38(17):19632–19642; 2024; 10.1609/aaai.v38i17.29936

No local open-access PDF recorded; this may be a document or software source. | 10.1609/aaai.v38i17.29936 | https://doi.org/10.1609/aaai.v38i17.29936 | https://arxiv.org/html/2308.10144 | https://ojs.aaai.org/index.php/AAAI/article/view/29936 | https://ojs.aaai.org/index.php/AAAI/citationstylelanguage/get/turabian-fullnote-bibliography?publicationId=28220&submissionId=29936 | https://arxiv.org/abs/2308.10144

Key: `zhao2024expel` | Area: `agent-skills-process-learning` | Type: `paper`

LIT IDs: LIT-685

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "status": "skimmed",
  "read": "arXiv:2308.10144v3, §§4–6 and §5.1; AAAI publisher citation export indexed metadata",
  "evidence_scope": "Exact imported audit scope below; no new primary reading by integration.",
  "summary": "Training experience collection, insight extraction and one-attempt unseen-task evaluation are supported by §4. Section 5.1 explicitly reports four-fold validation, mean and standard error over folds. These are fold estimates, not four independent optimizer seeds. Outcomes use benchmark exact match/environment success. The report’s vague variance cell should be replaced with the actual protocol.",
  "claims": [
    {
      "claim_id": "C-R2-L007",
      "report_line": 7,
      "outcome": "qualified",
      "primary_section_and_scope": "P1 §3; P2 §5; P11 §4; P12 §3; P15 v1 §4; P16 §4–5; P17 §5; P18 §4. Bounded improvements and failures coexist. No paper establishes a universal monotonic law; the umbrella conclusion is a synthesis, not itself a measurement."
    },
    {
      "claim_id": "C-R2-L017",
      "report_line": 17,
      "outcome": "supported",
      "primary_section_and_scope": "P2 §4; P3 §3; P4 §2. Distinguish cross-task insight retrieval, same-task retry reflection, and within-output refinement. The shared-organization distinction is the report’s inference."
    },
    {
      "claim_id": "C-R2-L027",
      "report_line": 27,
      "outcome": "qualified",
      "primary_section_and_scope": "P1 §2; P2 §4; P3 §3; P9 §3–4; P13 §2; P14 §3. Artifact-location taxonomy is useful synthesis. P1–P14 do not all learn weights; GRPO is a comparator, so the weights category should be labeled contextual."
    },
    {
      "claim_id": "C-R2-L036",
      "report_line": 36,
      "outcome": "contradicted",
      "primary_section_and_scope": "P2 §5.1 explicitly gives four-fold validation with means and standard errors; replace the report’s noncommittal variance cell. §4 supports train/test separation and §5.1 supports benchmark outcomes. Four folds are not four independent acquisition runs."
    },
    {
      "claim_id": "C-R2-L100",
      "report_line": 100,
      "outcome": "qualified",
      "primary_section_and_scope": "P1 §2; P2 §4; P9 §3–4; P14 §3 and P17 §4 distinguish adaptation artifacts. The proposed versioned held-out claim template is the report’s recommended reporting form, not a measured requirement common to all source papers."
    },
    {
      "claim_id": "C-R2-L110",
      "report_line": 110,
      "outcome": "qualified",
      "primary_section_and_scope": "P1 §2; P2 §4; P9 §3–4; P13 §2; P14 §3 support naming the modified artifact. The recommendation is inferential, not a proven reporting intervention."
    }
  ],
  "verification": {
    "identity": "verified",
    "bibliography_outcome": "verified",
    "bibliography_note": "Authors, title, AAAI 38(17):19632–19642 (2024), DOI 10.1609/aaai.v38i17.29936 match. DOI route returned a browser challenge rather than publisher content; the primary citation export was available through indexed publisher text.",
    "claim_support_separate": true
  }
}
```
<!-- /meta -->

## Read record

Imported audit scope (not new reading):

```json
"arXiv:2308.10144v3, §§4–6 and §5.1; AAAI publisher citation export indexed metadata"
```

## Claims and primary-source checks


## Numbers and setup


## Techniques


## For DMW


## DMW compared with this source


## Open questions


## Report provenance

- [2026-10-20-r1-r2/r2-sources.json row 2](../../../2026-10-20-r1-r2/r2-sources.json) · [authored audit](../../../literature/r2-learning-procedural-knowledge-audit.md); source citations ["P2"]; report citations ["R2:P2"].
- [2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json row 36](../../../2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json) · [authored audit](../../../literature/gemini/r2-procedural-learning.md); source citations ["P3"]; report citations [36].
