---
key: pryzant2023protegi
aliases: ["LIT-689"]
status: skimmed
read: []
relevance: useful
dmw: []
lit_ids: ["LIT-689"]
tags: [agent-skills-process-learning]
---
<!-- meta -->
# Automatic Prompt Optimization with “Gradient Descent” and Beam Search

**Pryzant, Reid, Iter, Dan, Li, Jerry, Lee, Yin, Zhu, Chenguang, Zeng, Michael** | EMNLP 2023:7957–7968 | 2023

**Full citation:** Pryzant, Reid, Iter, Dan, Li, Jerry, Lee, Yin, Zhu, Chenguang, Zeng, Michael; Automatic Prompt Optimization with “Gradient Descent” and Beam Search; EMNLP 2023:7957–7968; 2023; 10.18653/v1/2023.emnlp-main.494

No local open-access PDF recorded; this may be a document or software source. | 10.18653/v1/2023.emnlp-main.494 | https://aclanthology.org/2023.emnlp-main.494/ | https://aclanthology.org/2023.emnlp-main.494.pdf

Key: `pryzant2023protegi` | Area: `agent-skills-process-learning` | Type: `paper`

LIT IDs: LIT-689

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "status": "skimmed",
  "read": "EMNLP 2023 PDF, §§2–3, especially §3.2, results and Limitations",
  "evidence_scope": "Exact imported audit scope below; no new primary reading by integration.",
  "summary": "Textual criticism, semantically opposed edits, beam search and bandit candidate selection are supported. The up-to-31% statement is the paper’s own improvement claim, not a universal gain. §3.2 uses 50 development and 150 test examples per task, averages three experimental trials and reports binary F1 by max-pooling over the final beam. Thus independent labels do not alone prove selection-independent testing; preserve this selection detail.",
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
      "claim_id": "C-R2-L038",
      "report_line": 38,
      "outcome": "qualified",
      "primary_section_and_scope": "P6 §3.2 reports three experimental trials, 50 dev/150 test and binary F1 max-pooled over final beam. The report underspecifies this protocol; label-based scoring alone is not assurance against final candidate selection on test scores. Overfitting risk remains an inference."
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
    "bibliography_note": "Six authors, EMNLP 2023 pages 7957–7968 and DOI 10.18653/v1/2023.emnlp-main.494 match.",
    "claim_support_separate": true
  }
}
```
<!-- /meta -->

## Read record

Imported audit scope (not new reading):

```json
"EMNLP 2023 PDF, §§2–3, especially §3.2, results and Limitations"
```

## Claims and primary-source checks


## Numbers and setup


## Techniques


## For DMW


## DMW compared with this source


## Open questions


## Report provenance

- [2026-10-20-r1-r2/r2-sources.json row 6](../../../2026-10-20-r1-r2/r2-sources.json) · [authored audit](../../../literature/r2-learning-procedural-knowledge-audit.md); source citations ["P6"]; report citations ["R2:P6"].
