---
key: yuksekgonul2024textgrad
aliases: ["LIT-693"]
status: skimmed
read: []
relevance: useful
dmw: []
lit_ids: ["LIT-693"]
tags: [agent-skills-process-learning]
---
<!-- meta -->
# TextGrad: Automatic “Differentiation” via Text

**Yuksekgonul, Mert, Bianchi, Federico, Boen, Joseph, Liu, Sheng, Huang, Zhi, Guestrin, Carlos, Zou, James** | arXiv preprint 2024; Nature 639:609–616 (2025) published revision | 2024

**Full citation:** Yuksekgonul, Mert, Bianchi, Federico, Boen, Joseph, Liu, Sheng, Huang, Zhi, Guestrin, Carlos, Zou, James; TextGrad: Automatic “Differentiation” via Text; arXiv preprint 2024; Nature 639:609–616 (2025) published revision; 2024; https://arxiv.org/abs/2406.07496

No local open-access PDF recorded; this may be a document or software source. | https://arxiv.org/abs/2406.07496 | https://arxiv.org/html/2406.07496 | https://www.nature.com/articles/s41586-025-08661-4?error=cookies_not_supported&code=none | https://www.nature.com/articles/s41586-025-08661-4 | https://www.nature.com/articles/s41586-025-08661-4.xml | https://arxiv.org/html/2406.07496v1

Key: `yuksekgonul2024textgrad` | Area: `agent-skills-process-learning` | Type: `paper`

LIT IDs: LIT-693

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "status": "skimmed",
  "read": "arXiv:2406.07496v1, §§2–3 and §5; Nature publisher abstract, author list and publication details via web-readable URL",
  "evidence_scope": "Exact imported audit scope below; no new primary reading by integration.",
  "summary": "Textual feedback backpropagation through computation graphs is supported. The report’s preprint-only treatment is outdated: a published Nature version exists. Feedback/scoring differs by application, and the preprint describes scientific applications as in-silico proof of concept requiring experimental or clinical validation. No Nature fulltext access is claimed.",
  "claims": [
    {
      "claim_id": "C-R2-L007",
      "report_line": 7,
      "outcome": "qualified",
      "primary_section_and_scope": "P1 §3; P2 §5; P11 §4; P12 §3; P15 v1 §4; P16 §4–5; P17 §5; P18 §4. Bounded improvements and failures coexist. No paper establishes a universal monotonic law; the umbrella conclusion is a synthesis, not itself a measurement."
    },
    {
      "claim_id": "C-R2-L025",
      "report_line": 25,
      "outcome": "qualified",
      "primary_section_and_scope": "P9 §5–6/Table 2 supports joint search and reported headline but uses both single- and multi-stage programs, five runs and dataset exceptions; “13 percentage points” is stronger than the abstract’s “13% accuracy” without a named comparator. P10 has a 2025 Nature version, so preprint-only status is contradicted."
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
      "claim_id": "C-R2-L041",
      "report_line": 41,
      "outcome": "qualified",
      "primary_section_and_scope": "P10 v1 §2–3 and §5 supports textual-graph feedback and task-specific evaluation. Preprint-only status is contradicted by the Nature publication. The absence of a universal seed protocol is not evidence of no uncertainty reporting."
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
    "bibliography_outcome": "corrected",
    "bibliography_note": "Keep the seven-author 2024 preprint version. Add its published version: Mert Yuksekgonul; Federico Bianchi; Joseph Boen; Sheng Liu; Pan Lu; Zhi Huang; Carlos Guestrin; James Zou. Optimizing generative AI by backpropagating language model feedback. Nature 639:609–616 (2025), published 19 March, DOI 10.1038/s41586-025-08661-4. Pan Lu is additional to the preprint list.",
    "claim_support_separate": true
  }
}
```
<!-- /meta -->

## Read record

Imported audit scope (not new reading):

```json
"arXiv:2406.07496v1, §§2–3 and §5; Nature publisher abstract, author list and publication details via web-readable URL"
```

## Claims and primary-source checks


## Numbers and setup


## Techniques


## For DMW


## DMW compared with this source


## Open questions


## Report provenance

- [2026-10-20-r1-r2/r2-sources.json row 10](../../../2026-10-20-r1-r2/r2-sources.json) · [authored audit](../../../literature/r2-learning-procedural-knowledge-audit.md); source citations ["P10"]; report citations ["R2:P10"].
- [2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json row 13](../../../2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json) · [authored audit](../../../literature/gemini/r2-procedural-learning.md); source citations ["P7"]; report citations [13].
- [2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json row 27](../../../2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json) · [authored audit](../../../literature/gemini/r2-procedural-learning.md); source citations ["P7"]; report citations [27].
