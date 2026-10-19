---
key: yang2024opro
aliases: ["LIT-690"]
status: skimmed
read: []
relevance: useful
dmw: []
lit_ids: ["LIT-690"]
tags: [agent-skills-process-learning]
---
<!-- meta -->
# Large Language Models as Optimizers

**Yang, Chengrun, Wang, Xuezhi, Lu, Yifeng, Liu, Hanxiao, Le, Quoc V., Zhou, Denny, Chen, Xinyun** | ICLR 2024 | 2024

**Full citation:** Yang, Chengrun, Wang, Xuezhi, Lu, Yifeng, Liu, Hanxiao, Le, Quoc V., Zhou, Denny, Chen, Xinyun; Large Language Models as Optimizers; ICLR 2024; 2024; https://arxiv.org/abs/2309.03409

No local open-access PDF recorded; this may be a document or software source. | https://arxiv.org/abs/2309.03409 | https://arxiv.org/html/2309.03409 | https://arxiv.org/html/2309.03409v3

Key: `yang2024opro` | Area: `agent-skills-process-learning` | Type: `paper`

LIT IDs: LIT-690

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "status": "skimmed",
  "read": "arXiv:2309.03409v3, abstract and §§2,4–5; arXiv Comments field",
  "evidence_scope": "Exact imported audit scope below; no new primary reading by integration.",
  "summary": "OPRO feeds prior candidates and values into an LM optimizer, then evaluates new solutions. This supports the mechanism, not a guarantee that every optimized prompt transfers.",
  "claims": [
    {
      "claim_id": "C-R2-L007",
      "report_line": 7,
      "outcome": "qualified",
      "primary_section_and_scope": "P1 §3; P2 §5; P11 §4; P12 §3; P15 v1 §4; P16 §4–5; P17 §5; P18 §4. Bounded improvements and failures coexist. No paper establishes a universal monotonic law; the umbrella conclusion is a synthesis, not itself a measurement."
    },
    {
      "claim_id": "C-R2-L021",
      "report_line": 21,
      "outcome": "supported",
      "primary_section_and_scope": "P5 §3; P6 §2 and §3.2/results; P7 §2/§4. Candidate scoring, textual edits/search and score-history optimization are supported. Up to 31% is a paper-specific headline, not a percentage-point guarantee."
    },
    {
      "claim_id": "C-R2-L027",
      "report_line": 27,
      "outcome": "qualified",
      "primary_section_and_scope": "P1 §2; P2 §4; P3 §3; P9 §3–4; P13 §2; P14 §3. Artifact-location taxonomy is useful synthesis. P1–P14 do not all learn weights; GRPO is a comparator, so the weights category should be labeled contextual."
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
    "bibliography_note": "Seven authors and title match. Comments explicitly identify ICLR 2024; arXiv first submission is 2023.",
    "claim_support_separate": true
  }
}
```
<!-- /meta -->

## Read record

Imported audit scope (not new reading):

```json
"arXiv:2309.03409v3, abstract and §§2,4–5; arXiv Comments field"
```

## Claims and primary-source checks


## Numbers and setup


## Techniques


## For DMW


## DMW compared with this source


## Open questions


## Report provenance

- [2026-10-20-r1-r2/r2-sources.json row 7](../../../2026-10-20-r1-r2/r2-sources.json) · [authored audit](../../../literature/r2-learning-procedural-knowledge-audit.md); source citations ["P7"]; report citations ["R2:P7"].
- [2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json row 16](../../../2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json) · [authored audit](../../../literature/gemini/r2-procedural-learning.md); source citations ["P10", "P28", "P5", "P6"]; report citations [3, 23, 24, 25].
- [2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json row 22](../../../2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json) · [authored audit](../../../literature/gemini/r2-procedural-learning.md); source citations ["P10", "P28", "P5", "P6"]; report citations [3, 23, 24, 25].
