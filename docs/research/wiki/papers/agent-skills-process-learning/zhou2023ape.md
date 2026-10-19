---
key: zhou2023ape
aliases: ["LIT-688"]
status: skimmed
read: []
relevance: useful
dmw: []
lit_ids: ["LIT-688"]
tags: [agent-skills-process-learning]
---
<!-- meta -->
# Large Language Models Are Human-Level Prompt Engineers

**Zhou, Yongchao, Muresanu, Andrei Ioan, Han, Ziwen, Paster, Keiran, Pitis, Silviu, Chan, Harris, Ba, Jimmy** | ICLR 2023 | 2023

**Full citation:** Zhou, Yongchao, Muresanu, Andrei Ioan, Han, Ziwen, Paster, Keiran, Pitis, Silviu, Chan, Harris, Ba, Jimmy; Large Language Models Are Human-Level Prompt Engineers; ICLR 2023; 2023; https://arxiv.org/abs/2211.01910

No local open-access PDF recorded; this may be a document or software source. | https://arxiv.org/abs/2211.01910 | https://arxiv.org/html/2211.01910 | https://openreview.net/pdf?id=92gvk82DE-

Key: `zhou2023ape` | Area: `agent-skills-process-learning` | Type: `paper`

LIT IDs: LIT-688

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "status": "skimmed",
  "read": "arXiv:2211.01910v2, abstract and §3; ICLR publisher PDF indexed header",
  "evidence_scope": "Exact imported audit scope below; no new primary reading by integration.",
  "summary": "APE generates candidate natural-language programs and selects them by a score function; the mechanism claim is supported. No claim here treats an abstract match as a full assessment of variance, leakage, or scorer independence.",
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
    "bibliography_note": "Seven authors and title match; initial arXiv year is 2022 and conference year is ICLR 2023. The report correctly uses the conference year.",
    "claim_support_separate": true
  }
}
```
<!-- /meta -->

## Read record

Imported audit scope (not new reading):

```json
"arXiv:2211.01910v2, abstract and §3; ICLR publisher PDF indexed header"
```

## Claims and primary-source checks


## Numbers and setup


## Techniques


## For DMW


## DMW compared with this source


## Open questions


## Report provenance

- [2026-10-20-r1-r2/r2-sources.json row 5](../../../2026-10-20-r1-r2/r2-sources.json) · [authored audit](../../../literature/r2-learning-procedural-knowledge-audit.md); source citations ["P5"]; report citations ["R2:P5"].
