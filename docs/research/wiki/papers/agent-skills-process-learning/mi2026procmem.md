---
key: mi2026procmem
aliases: ["LIT-697"]
status: skimmed
read: []
relevance: useful
dmw: []
lit_ids: ["LIT-697"]
tags: [agent-skills-process-learning]
---
<!-- meta -->
# ProcMEM: Learning Reusable Procedural Memory from Experience via Non-Parametric PPO for LLM Agents

**Mi, Qirui, Ma, Zhijian, Yang, Mengyue, Li, Haoxuan, Wang, Yisen, Zhang, Haifeng, Wang, Jun** | arXiv preprint v1 (ProcMEM); renamed v3 (Skill-Pro) | 2026

**Full citation:** Mi, Qirui, Ma, Zhijian, Yang, Mengyue, Li, Haoxuan, Wang, Yisen, Zhang, Haifeng, Wang, Jun; ProcMEM: Learning Reusable Procedural Memory from Experience via Non-Parametric PPO for LLM Agents; arXiv preprint v1 (ProcMEM); renamed v3 (Skill-Pro); 2026; https://arxiv.org/abs/2602.01869

No local open-access PDF recorded; this may be a document or software source. | https://arxiv.org/abs/2602.01869 | https://arxiv.org/html/2602.01869 | https://arxiv.org/html/2602.01869v1 | https://arxiv.org/abs/2602.01869v1

Key: `mi2026procmem` | Area: `agent-skills-process-learning` | Type: `paper`

LIT IDs: LIT-697

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "status": "skimmed",
  "read": "arXiv:2602.01869v1, §§3–5, Tables 1–3 and experimental setup; v3 title/abstract comparison",
  "evidence_scope": "Exact imported audit scope below; no new primary reading by integration.",
  "summary": "Activation/execution/termination units, semantic gradients, PPO-style verification and score maintenance match v1. §5 reports Mastermind-v0/TextArena and ALFWorld, multiple cross-agent backbones and 50 episodes per setting; component ablations support the paper’s bounded positive result. Its non-parametric gate is not a formal guarantee of monotonically improving deployment performance.",
  "claims": [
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
      "claim_id": "C-R2-L031",
      "report_line": 31,
      "outcome": "qualified",
      "primary_section_and_scope": "P8 §4/Table 1 explicitly uses held-out tests. Therefore training fitness must not imply training-only reporting. P17 §4.4 and P18 §3.2 support separate generation/deployment regimes; the stronger transfer-evidence judgment is methodological inference."
    },
    {
      "claim_id": "C-R2-L044",
      "report_line": 44,
      "outcome": "qualified",
      "primary_section_and_scope": "P14 v1 §5.1–5.3: ALFWorld/TextArena, returns/reuse metrics, 50 episodes/setting and ablations. Mechanism and scoped tests supported. Averaging episodes is not repeated independent library optimization. Pin the ProcMEM v1 title."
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
    "bibliography_note": "ProcMEM is the exact valid v1 title (2 February 2026), with the seven reported authors. The unversioned link now resolves to Skill-Pro: Learning Reusable Skills from Experience via Non-Parametric PPO for LLM Agents, v3 (28 May 2026). Correction is to pin v1 or describe the renamed revision, not to call ProcMEM fabricated.",
    "claim_support_separate": true
  }
}
```
<!-- /meta -->

## Read record

Imported audit scope (not new reading):

```json
"arXiv:2602.01869v1, §§3–5, Tables 1–3 and experimental setup; v3 title/abstract comparison"
```

## Claims and primary-source checks


## Numbers and setup


## Techniques


## For DMW


## DMW compared with this source


## Open questions


## Report provenance

- [2026-10-20-r1-r2/r2-sources.json row 14](../../../2026-10-20-r1-r2/r2-sources.json) · [authored audit](../../../literature/r2-learning-procedural-knowledge-audit.md); source citations ["P14"]; report citations ["R2:P14"].
