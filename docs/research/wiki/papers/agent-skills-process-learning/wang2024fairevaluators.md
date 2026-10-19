---
key: wang2024fairevaluators
aliases: ["LIT-705"]
status: skimmed
read: []
relevance: useful
dmw: []
lit_ids: ["LIT-705"]
tags: [agent-skills-process-learning]
---
<!-- meta -->
# Large Language Models are not Fair Evaluators

**Wang, Peiyi, Li, Lei, Chen, Liang, Cai, Zefan, Zhu, Dawei, Lin, Binghuai, Cao, Yunbo, Kong, Lingpeng, Liu, Qi, Liu, Tianyu, Sui, Zhifang** | ACL 2024:9440–9450 | 2024

**Full citation:** Wang, Peiyi, Li, Lei, Chen, Liang, Cai, Zefan, Zhu, Dawei, Lin, Binghuai, Cao, Yunbo, Kong, Lingpeng, Liu, Qi, Liu, Tianyu, Sui, Zhifang; Large Language Models are not Fair Evaluators; ACL 2024:9440–9450; 2024; 10.18653/v1/2024.acl-long.511

No local open-access PDF recorded; this may be a document or software source. | 10.18653/v1/2024.acl-long.511 | https://aclanthology.org/2024.acl-long.511/ | https://aclanthology.org/2024.acl-long.511.pdf

Key: `wang2024fairevaluators` | Area: `agent-skills-process-learning` | Type: `paper`

LIT IDs: LIT-705

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "status": "skimmed",
  "read": "ACL 2024 PDF, abstract, §2/Table 2 and calibration methods/results",
  "evidence_scope": "Exact imported audit scope below; no new primary reading by integration.",
  "summary": "Order reversal changes pairwise outcomes. Table 2 gives ChatGPT-as-evaluator, Vicuna-13B versus ChatGPT, 2.5% versus 82.5% depending on position, 66/80 conflicting cases. The abstract also describes beating ChatGPT on 66/80. Distinguish that selected-order demonstration from an order-balanced estimate of model quality.",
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
      "claim_id": "C-R2-L052",
      "report_line": 52,
      "outcome": "qualified",
      "primary_section_and_scope": "P22 §3; P23 §2; P24 §2–3; P25 §3–5. Judge biases/reporting gaps support caution. Best-of-many-run selection correction and hierarchical uncertainty are reasonable recommendations, but were not independently validated as a complete statistical protocol by this citation bundle."
    },
    {
      "claim_id": "C-R2-L064",
      "report_line": 64,
      "outcome": "qualified",
      "primary_section_and_scope": "P3 §4; P4 §3; P24 §2–3 support bounded self-feedback gains and recognition/preference association. Independent final verification is an inference from bias evidence, not a universal effect of same-family models. P16 §5.4 provides directly relevant self-feedback drift evidence in one task/model setting."
    },
    {
      "claim_id": "C-R2-L066",
      "report_line": 66,
      "outcome": "supported",
      "primary_section_and_scope": "P22 §3 and §4.2/Table 4: >80% agreement coexists with documented biases. P23 §2/Table 2: 66/80 order-conflicting queries and position-selected wins in the illustrative ChatGPT/Vicuna setting. Balanced quality rankings must not be equated with that adversarial placement result."
    },
    {
      "claim_id": "C-R2-L104",
      "report_line": 104,
      "outcome": "qualified",
      "primary_section_and_scope": "P22 §3; P23 calibration methods; P24 §2–3; P25 §5 support reporting judge/version/prompt/settings and order calibration. The complete minimum checklist is synthesis; independence and human calibration remain task-specific."
    },
    {
      "claim_id": "C-R2-L117",
      "report_line": 117,
      "outcome": "qualified",
      "primary_section_and_scope": "P22 §3/§4; P23 §2/calibration; P24 §2–3 document biases. Independent final scoring and calibration are sensible recommendations, not a guarantee that a different model family removes bias."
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
    "bibliography_note": "Eleven authors, title, ACL 2024 pages 9440–9450 and DOI 10.18653/v1/2024.acl-long.511 match.",
    "claim_support_separate": true
  }
}
```
<!-- /meta -->

## Read record

Imported audit scope (not new reading):

```json
"ACL 2024 PDF, abstract, §2/Table 2 and calibration methods/results"
```

## Claims and primary-source checks


## Numbers and setup


## Techniques


## For DMW


## DMW compared with this source


## Open questions


## Report provenance

- [2026-10-20-r1-r2/r2-sources.json row 23](../../../2026-10-20-r1-r2/r2-sources.json) · [authored audit](../../../literature/r2-learning-procedural-knowledge-audit.md); source citations ["P23"]; report citations ["R2:P23"].
- [2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json row 11](../../../2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json) · [authored audit](../../../literature/gemini/r2-procedural-learning.md); source citations ["P13"]; report citations [11].
- [2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json row 47](../../../2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json) · [authored audit](../../../literature/gemini/r2-procedural-learning.md); source citations ["P13"]; report citations [47].
