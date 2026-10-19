---
key: li2026skillsbench
aliases: ["LIT-698"]
status: skimmed
read: []
relevance: useful
dmw: []
lit_ids: ["LIT-698"]
tags: [agent-skills-process-learning]
---
<!-- meta -->
# SkillsBench: Benchmarking How Well Agent Skills Work Across Diverse Tasks

**Li, Xiangyi, Chen, Wenbo, Liu, Yimin, Zheng, Shenghan, Chen, Xiaokun, He, Yifeng, Li, Yubo, You, Bingran, Shen, Haotian, Sun, Jiankai, Wang, Shuyi, Zeng, Qunhong, Wang, Di, Zhao, Xuandong, Wang, Yuanli, Ben Chaim, Roey, Di, Zonglin, Gao, Yipeng, He, Junwei, He, Yizhuo, Jing, Liqiang, Kong, Luyang, Lan, Xin, Li, Jiachen, Li, Songlin, Li, Yijiang, Lin, Yueqian, Liu, Xinyi, Liu, Xuanqing, Lyu, Haoran, Ma, Ze, Wang, Bowei, Wang, Runhui, Wang, Tianyu, Ye, Wengao, Zhang, Yue, Xing, Hanwen, Xue, Yiqi, Dillmann, Steven, Lee, Han-chung** | arXiv preprint v1 | 2026

**Full citation:** Li, Xiangyi, Chen, Wenbo, Liu, Yimin, Zheng, Shenghan, Chen, Xiaokun, He, Yifeng, Li, Yubo, You, Bingran, Shen, Haotian, Sun, Jiankai, Wang, Shuyi, Zeng, Qunhong, Wang, Di, Zhao, Xuandong, Wang, Yuanli, Ben Chaim, Roey, Di, Zonglin, Gao, Yipeng, He, Junwei, He, Yizhuo, Jing, Liqiang, Kong, Luyang, Lan, Xin, Li, Jiachen, Li, Songlin, Li, Yijiang, Lin, Yueqian, Liu, Xinyi, Liu, Xuanqing, Lyu, Haoran, Ma, Ze, Wang, Bowei, Wang, Runhui, Wang, Tianyu, Ye, Wengao, Zhang, Yue, Xing, Hanwen, Xue, Yiqi, Dillmann, Steven, Lee, Han-chung; SkillsBench: Benchmarking How Well Agent Skills Work Across Diverse Tasks; arXiv preprint v1; 2026; https://arxiv.org/abs/2602.12670

No local open-access PDF recorded; this may be a document or software source. | https://arxiv.org/abs/2602.12670 | https://arxiv.org/html/2602.12670 | https://arxiv.org/html/2602.12670v1 | https://arxiv.org/abs/2602.12670v1

Key: `li2026skillsbench` | Area: `agent-skills-process-learning` | Type: `paper`

LIT IDs: LIT-698

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "status": "skimmed",
  "read": "arXiv:2602.12670v1, §§3–4, Table 1, Appendix E.1–E.2 and F; v4 author/abstract comparison only",
  "evidence_scope": "Exact imported audit scope below; no new primary reading by integration.",
  "summary": "The report matches v1: seven configurations, 86 catalogued/84 evaluated tasks, curated mean +16.2 points, configuration range +13.6 to +23.3, self-generated mean −1.3, Codex/GPT-5.2 −5.6, Opus 4.6 +1.4; 16/84 tasks have negative curated deltas. Self-generated condition is evaluated on five of seven configurations, not all seven. Appendix E reports 1,000-resample bootstrap 95% CIs and a ten-run validation subset after five-run estimates. Hence the report’s uncertainty cell is materially misleading. These are separate skill conditions, not necessarily learned by distilling the same historical trajectories.",
  "claims": [
    {
      "claim_id": "C-R2-L007",
      "report_line": 7,
      "outcome": "qualified",
      "primary_section_and_scope": "P1 §3; P2 §5; P11 §4; P12 §3; P15 v1 §4; P16 §4–5; P17 §5; P18 §4. Bounded improvements and failures coexist. No paper establishes a universal monotonic law; the umbrella conclusion is a synthesis, not itself a measurement."
    },
    {
      "claim_id": "C-R2-L009",
      "report_line": 9,
      "outcome": "supported",
      "primary_section_and_scope": "P15 v1 §4.1.1/§4.1.4; P16 §4.2, §5 and Appendix C; P17 §5.3. Negative self-generated means and task-level regressions, human/generated gaps and frozen-transfer failures are reported; positive exceptions are retained."
    },
    {
      "claim_id": "C-R2-L011",
      "report_line": 11,
      "outcome": "qualified",
      "primary_section_and_scope": "P17 §4.4/§5.3; P18 §3.2/§4. Nonparametric artifact adaptation with bounded benefits is a defensible synthesis. Freezing is a strong transfer-test design, not the only legitimate evaluation of online adaptation."
    },
    {
      "claim_id": "C-R2-L031",
      "report_line": 31,
      "outcome": "qualified",
      "primary_section_and_scope": "P8 §4/Table 1 explicitly uses held-out tests. Therefore training fitness must not imply training-only reporting. P17 §4.4 and P18 §3.2 support separate generation/deployment regimes; the stronger transfer-evidence judgment is methodological inference."
    },
    {
      "claim_id": "C-R2-L045",
      "report_line": 45,
      "outcome": "contradicted",
      "primary_section_and_scope": "P15 v1 §3.3 and Appendix E.1/E.2: self-generated tested on five/seven configurations, bootstrap 95% CIs with 1,000 resamples, five-run estimates and ten-run subset validation. Replace the report’s claim that uncertainty is mainly model/task spread. Deterministic verifier and negative transfer are supported."
    },
    {
      "claim_id": "C-R2-L050",
      "report_line": 50,
      "outcome": "qualified",
      "primary_section_and_scope": "P17 §4.4; P18 §3.2/Appendix A.3; P25 §5. The proposed evaluation chain is methodological synthesis. No cited paper empirically proves that the entire combined checklist is necessary/sufficient for all procedural systems."
    },
    {
      "claim_id": "C-R2-L060",
      "report_line": 60,
      "outcome": "qualified",
      "primary_section_and_scope": "P15 v1 §4.1.1/Table 1 and §4.1.4: +16.2 mean, +13.6–23.3 by configuration, −1.3 self-generated mean, −5.6 Codex/GPT-5.2 and +1.4 Opus 4.6. Self-generated uses only five configurations. Negative tasks are 16/84 evaluated, not 16/86 catalogued. These are v1-only numbers."
    },
    {
      "claim_id": "C-R2-L084",
      "report_line": 84,
      "outcome": "qualified",
      "primary_section_and_scope": "P15 §4; P17 §5; P26 §2; P28 §2; P29 §3.2. Negative transfer justifies validation as a design inference. No cited standard mandates the entire draft/reviewed/approved/deprecated lifecycle or bans automatic replacement in all contexts."
    },
    {
      "claim_id": "C-R2-L100",
      "report_line": 100,
      "outcome": "qualified",
      "primary_section_and_scope": "P1 §2; P2 §4; P9 §3–4; P14 §3 and P17 §4 distinguish adaptation artifacts. The proposed versioned held-out claim template is the report’s recommended reporting form, not a measured requirement common to all source papers."
    },
    {
      "claim_id": "C-R2-L114",
      "report_line": 114,
      "outcome": "qualified",
      "primary_section_and_scope": "P18 Appendix A.3 supplies task bootstrap CIs; P15 v1 Appendix E supplies bootstrap CIs and negative tasks. These do not by themselves validate every proposed hierarchical uncertainty method or measure acquisition-run variability."
    },
    {
      "claim_id": "C-R2-L115",
      "report_line": 115,
      "outcome": "qualified",
      "primary_section_and_scope": "P15 v1 compares curated/self-generated/no-skill; P17 §4–5 adds raw trajectories and curated starts. These controls isolate different questions; recommending all when appropriate is synthesis rather than evidence all controls were present in each paper."
    },
    {
      "claim_id": "C-R2-L118",
      "report_line": 118,
      "outcome": "supported",
      "primary_section_and_scope": "P15 v1 §4.1.4 and Appendix task tables show positive aggregate gains alongside 16/84 negative task deltas. Reporting both is a direct, well-grounded descriptive recommendation."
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
    "bibliography_outcome": "corrected",
    "bibliography_note": "The supplied 40-author list matches v1. Current v4 has an expanded/reordered author list and revised evaluation; preserve the old version explicitly instead of declaring its authors wrong or mixing v4 counts with v1 findings.",
    "claim_support_separate": true
  }
}
```
<!-- /meta -->

## Read record

Imported audit scope (not new reading):

```json
"arXiv:2602.12670v1, §§3–4, Table 1, Appendix E.1–E.2 and F; v4 author/abstract comparison only"
```

## Claims and primary-source checks


## Numbers and setup


## Techniques


## For DMW


## DMW compared with this source


## Open questions


## Report provenance

- [2026-10-20-r1-r2/r2-sources.json row 15](../../../2026-10-20-r1-r2/r2-sources.json) · [authored audit](../../../literature/r2-learning-procedural-knowledge-audit.md); source citations ["P15"]; report citations ["R2:P15"].
