---
key: wang2026promptengineering
aliases: ["LIT-702"]
status: skimmed
read: []
relevance: useful
dmw: []
lit_ids: ["LIT-702"]
tags: [agent-skills-process-learning]
---
<!-- meta -->
# Do Advanced Language Models Eliminate the Need for Prompt Engineering in Software Engineering?

**Wang, Guoqing, Sun, Zeyu, Gong, Zhihao, Ye, Sixiang, Chen, Yizhou, Zhao, Yifan, Liang, Qingyuan, Hao, Dan** | ACM Transactions on Software Engineering and Methodology (2026); inspected arXiv v1 (2024) | 2026

**Full citation:** Wang, Guoqing, Sun, Zeyu, Gong, Zhihao, Ye, Sixiang, Chen, Yizhou, Zhao, Yifan, Liang, Qingyuan, Hao, Dan; Do Advanced Language Models Eliminate the Need for Prompt Engineering in Software Engineering?; ACM Transactions on Software Engineering and Methodology (2026); inspected arXiv v1 (2024); 2026; 10.1145/3771933

No local open-access PDF recorded; this may be a document or software source. | 10.1145/3771933 | https://doi.org/10.1145/3771933 | https://arxiv.org/html/2411.02093 | https://arxiv.org/abs/2411.02093 | https://doi.org/10.1145%2F3771933

Key: `wang2026promptengineering` | Area: `agent-skills-process-learning` | Type: `paper`

LIT IDs: LIT-702

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "status": "skimmed",
  "read": "arXiv:2411.02093v1, §§3–6, Tables 2–4; ACM DOI publisher indexed metadata",
  "evidence_scope": "Exact imported audit scope below; no new primary reading by integration.",
  "summary": "Eleven prompting approaches on GPT-4o/o1-mini and diminishing or negative effects of several methods are supported; §4 repeats each approach three times. CoT’s 94.1 versus 93.9 on o1-mini code generation is not significant (reported p>0.10). Execution feedback can help; some translation methods use original test cases, which limits treating their outcomes as independent verification. This is not evidence that newer models generally need no instructions.",
  "claims": [
    {
      "claim_id": "C-R2-L007",
      "report_line": 7,
      "outcome": "qualified",
      "primary_section_and_scope": "P1 §3; P2 §5; P11 §4; P12 §3; P15 v1 §4; P16 §4–5; P17 §5; P18 §4. Bounded improvements and failures coexist. No paper establishes a universal monotonic law; the umbrella conclusion is a synthesis, not itself a measurement."
    },
    {
      "claim_id": "C-R2-L011",
      "report_line": 11,
      "outcome": "qualified",
      "primary_section_and_scope": "P17 §4.4/§5.3; P18 §3.2/§4. Nonparametric artifact adaptation with bounded benefits is a defensible synthesis. Freezing is a strong transfer-test design, not the only legitimate evaluation of online adaptation."
    },
    {
      "claim_id": "C-R2-L072",
      "report_line": 72,
      "outcome": "qualified",
      "primary_section_and_scope": "P20 §§3–4/Tables 2–4: eleven methods, GPT-4o/o1-mini, three runs. Reduced/negative benefit and positive execution-feedback cases are supported. CoT code-generation difference on o1-mini is not significant (p>0.10). ACM 2026 publication metadata is indexed; inspected experimental body is 2024 arXiv v1."
    },
    {
      "claim_id": "C-R2-L074",
      "report_line": 74,
      "outcome": "qualified",
      "primary_section_and_scope": "P16 §5, Appendix C/Figure 6: model/task-dependent rankings and hardcoding case study support scoped sensitivity, not universal larger-model harm. Version-recording/revalidation is a governance recommendation. Add P11 §4/Table 2 and P1 Appendix B.5 positive portability counterevidence."
    },
    {
      "claim_id": "C-R2-L120",
      "report_line": 120,
      "outcome": "qualified",
      "primary_section_and_scope": "P16 Appendix C; P19 §5; P20 §4 support interaction-specific sensitivity. Documentation/revalidation after a model upgrade is a proposed policy; P1 Appendix B.5 and P11 Table 2 show that upgrades/transfers can also preserve or improve behavior."
    },
    {
      "claim_id": "C-R2-L124",
      "report_line": 124,
      "outcome": "qualified",
      "primary_section_and_scope": "P15–P18 empirical scopes and P22–P29 evaluation/provenance guidance support caution. The full multi-run/frozen/test/baseline/transfer/provenance package is a defensible recommended design, not a theorem or demonstrated necessary-and-sufficient condition for “self-improvement”."
    }
  ],
  "verification": {
    "identity": "verified",
    "bibliography_outcome": "verified",
    "bibliography_note": "Eight authors/title match the preprint. ACM Transactions on Software Engineering and Methodology, 2026, DOI 10.1145/3771933 verified from indexed publisher metadata; publisher fulltext returns 403. Do not label the 2024 arXiv body as the read 2026 version of record.",
    "claim_support_separate": true
  }
}
```
<!-- /meta -->

## Read record

Imported audit scope (not new reading):

```json
"arXiv:2411.02093v1, §§3–6, Tables 2–4; ACM DOI publisher indexed metadata"
```

## Claims and primary-source checks


## Numbers and setup


## Techniques


## For DMW


## DMW compared with this source


## Open questions


## Report provenance

- [2026-10-20-r1-r2/r2-sources.json row 20](../../../2026-10-20-r1-r2/r2-sources.json) · [authored audit](../../../literature/r2-learning-procedural-knowledge-audit.md); source citations ["P20"]; report citations ["R2:P20"].
