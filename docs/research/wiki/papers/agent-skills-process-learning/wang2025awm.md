---
key: wang2025awm
aliases: ["LIT-695"]
status: skimmed
read: []
relevance: useful
dmw: []
lit_ids: ["LIT-695"]
tags: [agent-skills-process-learning]
---
<!-- meta -->
# Agent Workflow Memory

**Wang, Zora Zhiruo, Mao, Jiayuan, Fried, Daniel, Neubig, Graham** | ICML 2025, PMLR 267:63897–63911 | 2025

**Full citation:** Wang, Zora Zhiruo, Mao, Jiayuan, Fried, Daniel, Neubig, Graham; Agent Workflow Memory; ICML 2025, PMLR 267:63897–63911; 2025; https://proceedings.mlr.press/v267/wang25bx.html

No local open-access PDF recorded; this may be a document or software source. | https://proceedings.mlr.press/v267/wang25bx.html | https://arxiv.org/html/2409.07429 | https://arxiv.org/abs/2409.07429

Key: `wang2025awm` | Area: `agent-skills-process-learning` | Type: `paper`

LIT IDs: LIT-695

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "status": "skimmed",
  "read": "arXiv:2409.07429v1, §§2–3, Tables 1–2 and Mind2Web results; ICML 2025 PMLR landing abstract/metadata",
  "evidence_scope": "Exact imported audit scope below; no new primary reading by integration.",
  "summary": "Offline versus online workflow induction is supported. Published abstract reports 24.6% and 51.1% relative gains and 8.9–14 absolute points in cross-task/site/domain settings. In WebArena §3.1, 35.5 versus BrowserGym 23.5 gives 51.1% relative; representation-controlled ax-tree baseline is 15.0, a different comparison. WebArena uses online induction because no training examples exist. These experiments are benchmark shifts, not a measured longitudinal study of changing production websites.",
  "claims": [
    {
      "claim_id": "C-R2-L007",
      "report_line": 7,
      "outcome": "qualified",
      "primary_section_and_scope": "P1 §3; P2 §5; P11 §4; P12 §3; P15 v1 §4; P16 §4–5; P17 §5; P18 §4. Bounded improvements and failures coexist. No paper establishes a universal monotonic law; the umbrella conclusion is a synthesis, not itself a measurement."
    },
    {
      "claim_id": "C-R2-L019",
      "report_line": 19,
      "outcome": "qualified",
      "primary_section_and_scope": "P12 §§2–3 plus published abstract; P13 §2. AWM’s relative gains and generalization tests are supported, but baseline representation and online WebArena acquisition must be explicit; graph optimization mechanism is supported."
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
      "claim_id": "C-R2-L043",
      "report_line": 43,
      "outcome": "qualified",
      "primary_section_and_scope": "P12 §2 and §3 distinguish offline/online and benchmark shifts; WebArena only uses online induction. Functional final checks do not make acquisition feedback independent or prove order invariance. “No central variance” is not a verified paper-wide absence."
    },
    {
      "claim_id": "C-R2-L068",
      "report_line": 68,
      "outcome": "qualified",
      "primary_section_and_scope": "P12 published abstract/§3; P17 §4–5. AWM’s 8.9–14 absolute-point improvements and SkillEvolBench failures are benchmark-specific transfer evidence. Neither is a longitudinal measurement of production environment drift."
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
      "claim_id": "C-R2-L112",
      "report_line": 112,
      "outcome": "qualified",
      "primary_section_and_scope": "P12 §2 online/offline and P17 §4.4 support freeze-before-transfer-evaluation. Online memory updating is still a valid adaptation target if order and feedback are reported; freezing should not be mislabeled universal."
    },
    {
      "claim_id": "C-R2-L119",
      "report_line": 119,
      "outcome": "qualified",
      "primary_section_and_scope": "P12 §3; P17 §5; P19 §5 provide distinct task/domain/model comparisons. Report scope separately and add P11 §4/Table 2 positive cross-model portability. Benchmark shift evidence should not be called actual longitudinal environment drift."
    }
  ],
  "verification": {
    "identity": "verified",
    "bibliography_outcome": "verified",
    "bibliography_note": "Zora Zhiruo Wang; Jiayuan Mao; Daniel Fried; Graham Neubig; ICML 2025, PMLR 267:63897–63911. Preprint first posted 2024. The report’s publication identity is correct.",
    "claim_support_separate": true
  }
}
```
<!-- /meta -->

## Read record

Imported audit scope (not new reading):

```json
"arXiv:2409.07429v1, §§2–3, Tables 1–2 and Mind2Web results; ICML 2025 PMLR landing abstract/metadata"
```

## Claims and primary-source checks


## Numbers and setup


## Techniques


## For DMW


## DMW compared with this source


## Open questions


## Report provenance

- [2026-10-20-r1-r2/r2-sources.json row 12](../../../2026-10-20-r1-r2/r2-sources.json) · [authored audit](../../../literature/r2-learning-procedural-knowledge-audit.md); source citations ["P12"]; report citations ["R2:P12"].
- [2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json row 54](../../../2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json) · [authored audit](../../../literature/gemini/r2-procedural-learning.md); source citations ["P4"]; report citations [54].
- [2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json row 12](../../../2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json) · [authored audit](../../../literature/gemini/r2-procedural-learning.md); source citations ["P1", "P11", "P12", "P13", "P14", "P15", "P17", "P18", "P19", "P2", "P20", "P23", "P24", "P3", "P4", "P5", "P6", "P7", "P8", "P9"]; report citations [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 19, 22, 23, 24, 28, 31, 32, 34, 40, 48, 65, 69, 87, 88, 89, 90, 91, 92, 100, 102].
