---
key: wang2023voyager
aliases: ["LIT-684"]
status: skimmed
read: []
relevance: useful
dmw: []
lit_ids: ["LIT-684"]
tags: [agent-skills-process-learning]
---
<!-- meta -->
# Voyager: An Open-Ended Embodied Agent with Large Language Models

**Wang, Guanzhi, Xie, Yuqi, Jiang, Yunfan, Mandlekar, Ajay, Xiao, Chaowei, Zhu, Yuke, Fan, Linxi, Anandkumar, Anima** | Transactions on Machine Learning Research (March 2024); arXiv preprint 2023 | 2024

**Full citation:** Wang, Guanzhi, Xie, Yuqi, Jiang, Yunfan, Mandlekar, Ajay, Xiao, Chaowei, Zhu, Yuke, Fan, Linxi, Anandkumar, Anima; Voyager: An Open-Ended Embodied Agent with Large Language Models; Transactions on Machine Learning Research (March 2024); arXiv preprint 2023; 2024; https://arxiv.org/abs/2305.16291

No local open-access PDF recorded; this may be a document or software source. | https://arxiv.org/abs/2305.16291 | https://arxiv.org/html/2305.16291 | https://openreview.net/forum?id=ehfRiF0R3a | https://openreview.net/challenge?redirect=%2Fforum%3Fid%3DehfRiF0R3a | https://openreview.net/pdf?id=ehfRiF0R3a | https://arxiv.org/pdf/2305.16291

Key: `wang2023voyager` | Area: `agent-skills-process-learning` | Type: `paper`

LIT IDs: LIT-684

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "status": "skimmed",
  "read": "arXiv:2305.16291v2, §§2–4, Tables 1–2, Appendix B.4 and B.5; TMLR publisher PDF indexed title/header only",
  "evidence_scope": "Exact imported audit scope below; no new primary reading by integration.",
  "summary": "Minecraft exploration and new-world skill transfer are supported. Table 1 explicitly averages three trials and gives ± values; Table 2 also reports three trials. The report understates uncertainty reporting. GPT-4 self-verification participates in acquisition, so environmental item/distance metrics are more independent than the entire learning loop. Appendix B.5 reports similar performance for GPT-4-0314 and GPT-4-0613: retain this positive model-version result.",
  "claims": [
    {
      "claim_id": "C-R2-L007",
      "report_line": 7,
      "outcome": "qualified",
      "primary_section_and_scope": "P1 §3; P2 §5; P11 §4; P12 §3; P15 v1 §4; P16 §4–5; P17 §5; P18 §4. Bounded improvements and failures coexist. No paper establishes a universal monotonic law; the umbrella conclusion is a synthesis, not itself a measurement."
    },
    {
      "claim_id": "C-R2-L015",
      "report_line": 15,
      "outcome": "supported",
      "primary_section_and_scope": "P1 §§2–3 and Table 2; P14 v1 §§3–5/Tables 1–3. Mechanisms, cross-task/agent tests and ablations match. ProcMEM must be version-pinned; its acceptance gate is empirical rather than a deployment guarantee."
    },
    {
      "claim_id": "C-R2-L027",
      "report_line": 27,
      "outcome": "qualified",
      "primary_section_and_scope": "P1 §2; P2 §4; P3 §3; P9 §3–4; P13 §2; P14 §3. Artifact-location taxonomy is useful synthesis. P1–P14 do not all learn weights; GRPO is a comparator, so the weights category should be labeled contextual."
    },
    {
      "claim_id": "C-R2-L035",
      "report_line": 35,
      "outcome": "qualified",
      "primary_section_and_scope": "P1 §3.1–3.3, Tables 1–2 and Appendix B.4. Three trials and ± values are present. Environmental item/distance metrics are distinct from GPT-4 self-verification in acquisition. Minecraft scope and new-world transfer are supported."
    },
    {
      "claim_id": "C-R2-L074",
      "report_line": 74,
      "outcome": "qualified",
      "primary_section_and_scope": "P16 §5, Appendix C/Figure 6: model/task-dependent rankings and hardcoding case study support scoped sensitivity, not universal larger-model harm. Version-recording/revalidation is a governance recommendation. Add P11 §4/Table 2 and P1 Appendix B.5 positive portability counterevidence."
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
    },
    {
      "claim_id": "C-R2-L120",
      "report_line": 120,
      "outcome": "qualified",
      "primary_section_and_scope": "P16 Appendix C; P19 §5; P20 §4 support interaction-specific sensitivity. Documentation/revalidation after a model upgrade is a proposed policy; P1 Appendix B.5 and P11 Table 2 show that upgrades/transfers can also preserve or improve behavior."
    }
  ],
  "verification": {
    "identity": "verified",
    "bibliography_outcome": "corrected",
    "bibliography_note": "The 2023 arXiv citation exists, but the late-2026 review should acknowledge Transactions on Machine Learning Research, March 2024. Retain the original arXiv identity; do not mint a second Voyager source.",
    "claim_support_separate": true
  }
}
```
<!-- /meta -->

## Read record

Imported audit scope (not new reading):

```json
"arXiv:2305.16291v2, §§2–4, Tables 1–2, Appendix B.4 and B.5; TMLR publisher PDF indexed title/header only"
```

## Claims and primary-source checks


## Numbers and setup


## Techniques


## For DMW


## DMW compared with this source


## Open questions


## Report provenance

- [2026-10-20-r1-r2/r2-sources.json row 1](../../../2026-10-20-r1-r2/r2-sources.json) · [authored audit](../../../literature/r2-learning-procedural-knowledge-audit.md); source citations ["P1"]; report citations ["R2:P1"].
- [2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json row 35](../../../2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json) · [authored audit](../../../literature/gemini/r2-procedural-learning.md); source citations ["P1"]; report citations [35].
- [2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json row 1](../../../2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json) · [authored audit](../../../literature/gemini/r2-procedural-learning.md); source citations ["P1", "P11", "P12", "P13", "P14", "P15", "P17", "P18", "P19", "P2", "P20", "P21", "P23", "P24", "P29", "P3", "P4", "P5", "P6", "P7", "P8", "P9"]; report citations [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 23, 24, 28, 31, 34, 35, 40, 45, 48, 51, 55, 69, 71, 87, 88, 89, 90, 91, 92, 93, 96, 100].
