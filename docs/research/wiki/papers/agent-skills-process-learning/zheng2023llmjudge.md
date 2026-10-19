---
key: zheng2023llmjudge
aliases: ["LIT-704"]
status: skimmed
read: []
relevance: useful
dmw: []
lit_ids: ["LIT-704"]
tags: [agent-skills-process-learning]
---
<!-- meta -->
# Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena

**Zheng, Lianmin, Chiang, Wei-Lin, Sheng, Ying, Zhuang, Siyuan, Wu, Zhanghao, Zhuang, Yonghao, Lin, Zi, Li, Zhuohan, Li, Dacheng, Xing, Eric P., Zhang, Hao, Gonzalez, Joseph E., Stoica, Ion** | NeurIPS 36, Datasets and Benchmarks | 2023

**Full citation:** Zheng, Lianmin, Chiang, Wei-Lin, Sheng, Ying, Zhuang, Siyuan, Wu, Zhanghao, Zhuang, Yonghao, Lin, Zi, Li, Zhuohan, Li, Dacheng, Xing, Eric P., Zhang, Hao, Gonzalez, Joseph E., Stoica, Ion; Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena; NeurIPS 36, Datasets and Benchmarks; 2023; 10.52202/075280-2020

No local open-access PDF recorded; this may be a document or software source. | 10.52202/075280-2020 | https://proceedings.neurips.cc/paper_files/paper/2023/hash/91f18a1287b398d378ef22505bf41832-Abstract-Datasets_and_Benchmarks.html | https://proceedings.neurips.cc/paper_files/paper/2023/file/91f18a1287b398d378ef22505bf41832-Paper-Datasets_and_Benchmarks.pdf

Key: `zheng2023llmjudge` | Area: `agent-skills-process-learning` | Type: `paper`

LIT IDs: LIT-704

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "status": "skimmed",
  "read": "NeurIPS 2023 PDF, §3 biases and §4.2/Table 4 agreement; landing-page metadata",
  "evidence_scope": "Exact imported audit scope below; no new primary reading by integration.",
  "summary": "GPT-4 agreement above 80% with human preferences in the studied setting and position/verbosity/self-enhancement biases are supported together. Agreement is scoped to these comparisons; it is not universal judge calibration or accuracy on scientific claims.",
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
    "bibliography_note": "Thirteen authors, NeurIPS 36 (2023), title and DOI 10.52202/075280-2020 match publisher metadata.",
    "claim_support_separate": true
  }
}
```
<!-- /meta -->

## Read record

Imported audit scope (not new reading):

```json
"NeurIPS 2023 PDF, §3 biases and §4.2/Table 4 agreement; landing-page metadata"
```

## Claims and primary-source checks


## Numbers and setup


## Techniques


## For DMW


## DMW compared with this source


## Open questions


## Report provenance

- [2026-10-20-r1-r2/r2-sources.json row 22](../../../2026-10-20-r1-r2/r2-sources.json) · [authored audit](../../../literature/r2-learning-procedural-knowledge-audit.md); source citations ["P22"]; report citations ["R2:P22"].
