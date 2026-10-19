---
key: agrawal2026gepa
aliases: ["LIT-694"]
status: skimmed
read: []
relevance: useful
dmw: []
lit_ids: ["LIT-694"]
tags: [agent-skills-process-learning]
---
<!-- meta -->
# GEPA: Reflective Prompt Evolution Can Outperform Reinforcement Learning

**Agrawal, Lakshya A., Tan, Shangyin, Soylu, Dilara, Ziems, Noah, Khare, Rishi, Opsahl-Ong, Krista, Singhvi, Arnav, Shandilya, Herumb, Ryan, Michael J., Jiang, Meng, Potts, Christopher, Sen, Koushik, Dimakis, Alexandros G., Stoica, Ion, Klein, Dan, Zaharia, Matei, Khattab, Omar** | ICLR 2026 (acceptance stated in arXiv Comments) | 2026

**Full citation:** Agrawal, Lakshya A., Tan, Shangyin, Soylu, Dilara, Ziems, Noah, Khare, Rishi, Opsahl-Ong, Krista, Singhvi, Arnav, Shandilya, Herumb, Ryan, Michael J., Jiang, Meng, Potts, Christopher, Sen, Koushik, Dimakis, Alexandros G., Stoica, Ion, Klein, Dan, Zaharia, Matei, Khattab, Omar; GEPA: Reflective Prompt Evolution Can Outperform Reinforcement Learning; ICLR 2026 (acceptance stated in arXiv Comments); 2026; https://arxiv.org/abs/2507.19457

No local open-access PDF recorded; this may be a document or software source. | https://arxiv.org/abs/2507.19457 | https://arxiv.org/html/2507.19457

Key: `agrawal2026gepa` | Area: `agent-skills-process-learning` | Type: `paper`

LIT IDs: LIT-694

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "status": "skimmed",
  "read": "arXiv:2507.19457v2, §§2–4, Tables 1–2 and evaluation split paragraph; arXiv acceptance comment",
  "evidence_scope": "Exact imported audit scope below; no new primary reading by integration.",
  "summary": "Reflective mutation and Pareto selection are supported. Table 1: Qwen3-8B aggregate GEPA 54.85 versus GRPO 48.91; AIME is a counterexample (32 versus 38). Table 2: GPT-4.1 Mini GEPA 65.22 versus MIPROv2 58.67. Train/validation/test separation is explicit. Preserve the positive cross-model result: Qwen-optimized prompts reach 62.03 on GPT-4.1 Mini versus 53.03 baseline (+9 points), without target-model optimization. No repeated-optimizer-run uncertainty was established in the inspected tables.",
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
      "claim_id": "C-R2-L042",
      "report_line": 42,
      "outcome": "qualified",
      "primary_section_and_scope": "P11 §4 explicitly separates train/validation/test; Tables 1–2 compare optimizers and budgets. Scorers are task-specific; no independent-optimizer-run CI was established in the inspected main tables. OOD limitation is reasonable but must retain the positive cross-model experiment."
    },
    {
      "claim_id": "C-R2-L058",
      "report_line": 58,
      "outcome": "qualified",
      "primary_section_and_scope": "P6 §2; P8 §3–4; P21 §3. Adaptive search and response-noise dominance/heterogeneous-data dilution are supported. The general overfitting statement is a risk inference; P16 §5.2 supplies contrary local evidence (no worse seed-to-held-out performance) and should be added."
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
      "claim_id": "C-R2-L111",
      "report_line": 111,
      "outcome": "qualified",
      "primary_section_and_scope": "P17 §4.4 and P18 §3.2 support separating acquisition from frozen/hidden deployment. The additional three-way selection/test protocol is a sensible proposal, explicitly implemented in P11 §4 and P9 §5 rather than demonstrated by every cited benchmark."
    },
    {
      "claim_id": "C-R2-L116",
      "report_line": 116,
      "outcome": "qualified",
      "primary_section_and_scope": "P11 §2/§4 and Tables 1–2 treat rollout budgets explicitly. Matching or reporting token/tool/cost budgets is reasonable; equal rollouts do not guarantee equal dollar/token cost, and the report’s full budget checklist is an extension."
    },
    {
      "claim_id": "C-R2-L119",
      "report_line": 119,
      "outcome": "qualified",
      "primary_section_and_scope": "P12 §3; P17 §5; P19 §5 provide distinct task/domain/model comparisons. Report scope separately and add P11 §4/Table 2 positive cross-model portability. Benchmark shift evidence should not be called actual longitudinal environment drift."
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
    "bibliography_outcome": "verified",
    "bibliography_note": "Seventeen authors and title match. First posted 2025; arXiv Comments says accepted ICLR 2026 Oral. Conference year 2026 is supported.",
    "claim_support_separate": true
  }
}
```
<!-- /meta -->

## Read record

Imported audit scope (not new reading):

```json
"arXiv:2507.19457v2, §§2–4, Tables 1–2 and evaluation split paragraph; arXiv acceptance comment"
```

## Claims and primary-source checks


## Numbers and setup


## Techniques


## For DMW


## DMW compared with this source


## Open questions


## Report provenance

- [2026-10-20-r1-r2/r2-sources.json row 11](../../../2026-10-20-r1-r2/r2-sources.json) · [authored audit](../../../literature/r2-learning-procedural-knowledge-audit.md); source citations ["P11"]; report citations ["R2:P11"].
