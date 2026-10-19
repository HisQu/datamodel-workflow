---
key: fernando2024promptbreeder
aliases: ["LIT-691"]
status: skimmed
read: []
relevance: useful
dmw: []
lit_ids: ["LIT-691"]
tags: [agent-skills-process-learning]
---
<!-- meta -->
# Promptbreeder: Self-Referential Self-Improvement via Prompt Evolution

**Fernando, Chrisantha, Banarse, Dylan Sunil, Michalewski, Henryk, Osindero, Simon, Rocktäschel, Tim** | ICML 2024, PMLR 235:13481–13544 | 2024

**Full citation:** Fernando, Chrisantha, Banarse, Dylan Sunil, Michalewski, Henryk, Osindero, Simon, Rocktäschel, Tim; Promptbreeder: Self-Referential Self-Improvement via Prompt Evolution; ICML 2024, PMLR 235:13481–13544; 2024; https://proceedings.mlr.press/v235/fernando24a.html

No local open-access PDF recorded; this may be a document or software source. | https://proceedings.mlr.press/v235/fernando24a.html | https://arxiv.org/html/2309.16797 | https://arxiv.org/abs/2309.16797

Key: `fernando2024promptbreeder` | Area: `agent-skills-process-learning` | Type: `paper`

LIT IDs: LIT-691

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "status": "skimmed",
  "read": "arXiv:2309.16797v1, §§3–5, Table 1 caption and Appendix I; ICML 2024 PMLR landing metadata",
  "evidence_scope": "Exact imported audit scope below; no new primary reading by integration.",
  "summary": "Task prompts and mutation prompts evolve using training fitness. The report omits an important qualification: the paper reports held-out tests, and datasets without provided splits were divided equally before experiments. It must not be used as an example of training-score-only evaluation. Arithmetic/commonsense and hate-speech results are benchmark-scoped.",
  "claims": [
    {
      "claim_id": "C-R2-L007",
      "report_line": 7,
      "outcome": "qualified",
      "primary_section_and_scope": "P1 §3; P2 §5; P11 §4; P12 §3; P15 v1 §4; P16 §4–5; P17 §5; P18 §4. Bounded improvements and failures coexist. No paper establishes a universal monotonic law; the umbrella conclusion is a synthesis, not itself a measurement."
    },
    {
      "claim_id": "C-R2-L023",
      "report_line": 23,
      "outcome": "qualified",
      "primary_section_and_scope": "P8 §3–5 and PMLR abstract; P11 §3–4/Tables 1–2. Mechanisms and aggregate gains are supported, with GRPO winning AIME in Table 1 and cross-model transfer succeeding in Table 2. Preserve these exceptions."
    },
    {
      "claim_id": "C-R2-L027",
      "report_line": 27,
      "outcome": "qualified",
      "primary_section_and_scope": "P1 §2; P2 §4; P3 §3; P9 §3–4; P13 §2; P14 §3. Artifact-location taxonomy is useful synthesis. P1–P14 do not all learn weights; GRPO is a comparator, so the weights category should be labeled contextual."
    },
    {
      "claim_id": "C-R2-L031",
      "report_line": 31,
      "outcome": "qualified",
      "primary_section_and_scope": "P8 §4/Table 1 explicitly uses held-out tests. Therefore training fitness must not imply training-only reporting. P17 §4.4 and P18 §3.2 support separate generation/deployment regimes; the stronger transfer-evidence judgment is methodological inference."
    },
    {
      "claim_id": "C-R2-L039",
      "report_line": 39,
      "outcome": "qualified",
      "primary_section_and_scope": "P8 §§3–4/Table 1 and Appendix I support train fitness plus held-out evaluation, including pre-created half splits. The vague uncertainty claim was not established as a paper-wide absence. Label-based arithmetic outcomes do not generalize to all human evaluation conditions."
    },
    {
      "claim_id": "C-R2-L058",
      "report_line": 58,
      "outcome": "qualified",
      "primary_section_and_scope": "P6 §2; P8 §3–4; P21 §3. Adaptive search and response-noise dominance/heterogeneous-data dilution are supported. The general overfitting statement is a risk inference; P16 §5.2 supplies contrary local evidence (no worse seed-to-held-out performance) and should be added."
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
    "bibliography_note": "Five authors, ICML 2024 PMLR 235:13481–13544 and title match. The inspected arXiv body is the 2023 v1, not a claim to have read every page of the 2024 proceedings version.",
    "claim_support_separate": true
  }
}
```
<!-- /meta -->

## Read record

Imported audit scope (not new reading):

```json
"arXiv:2309.16797v1, §§3–5, Table 1 caption and Appendix I; ICML 2024 PMLR landing metadata"
```

## Claims and primary-source checks


## Numbers and setup


## Techniques


## For DMW


## DMW compared with this source


## Open questions


## Report provenance

- [2026-10-20-r1-r2/r2-sources.json row 8](../../../2026-10-20-r1-r2/r2-sources.json) · [authored audit](../../../literature/r2-learning-procedural-knowledge-audit.md); source citations ["P8"]; report citations ["R2:P8"].
- [2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json row 37](../../../2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json) · [authored audit](../../../literature/gemini/r2-procedural-learning.md); source citations ["P9"]; report citations [37].
- [2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json row 11](../../../2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json) · [authored audit](../../../literature/gemini/r2-procedural-learning.md); source citations ["P1", "P11", "P12", "P13", "P14", "P23", "P27", "P29", "P3", "P4", "P5", "P6", "P7", "P8", "P9"]; report citations [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 14, 15, 16, 17, 19, 22, 23, 24, 26, 27, 30, 31, 32, 33, 34, 37, 51, 55, 58, 87, 88, 89, 90, 91, 92, 93].
