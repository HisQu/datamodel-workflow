---
key: shinn2023reflexion
aliases: ["LIT-686"]
status: skimmed
read: []
relevance: useful
dmw: []
lit_ids: ["LIT-686"]
tags: [agent-skills-process-learning]
---
<!-- meta -->
# Reflexion: Language Agents with Verbal Reinforcement Learning

**Shinn, Noah, Cassano, Federico, Gopinath, Ashwin, Narasimhan, Karthik, Yao, Shunyu** | NeurIPS 36:8634–8652 | 2023

**Full citation:** Shinn, Noah, Cassano, Federico, Gopinath, Ashwin, Narasimhan, Karthik, Yao, Shunyu; Reflexion: Language Agents with Verbal Reinforcement Learning; NeurIPS 36:8634–8652; 2023; 10.52202/075280-0377

No local open-access PDF recorded; this may be a document or software source. | 10.52202/075280-0377 | https://arxiv.org/abs/2303.11366 | https://arxiv.org/html/2303.11366 | https://proceedings.neurips.cc/paper_files/paper/2023/hash/1b44b878bb782e6954cd888628510e90-Abstract-Conference.html | https://arxiv.org/pdf/2303.11366

Key: `shinn2023reflexion` | Area: `agent-skills-process-learning` | Type: `paper`

LIT IDs: LIT-686

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "status": "skimmed",
  "read": "arXiv:2303.11366v4, §§3–5; NeurIPS 2023 landing-page citation metadata",
  "evidence_scope": "Exact imported audit scope below; no new primary reading by integration.",
  "summary": "Verbal reflection stored in episodic memory without weight updates is supported. §4 uses repeated trials on the same task, environment feedback and code tests; feedback can also be internally simulated. This is not itself evidence of deployment on a fresh distribution or of universally calibrated self-criticism.",
  "claims": [
    {
      "claim_id": "C-R2-L007",
      "report_line": 7,
      "outcome": "qualified",
      "primary_section_and_scope": "P1 §3; P2 §5; P11 §4; P12 §3; P15 v1 §4; P16 §4–5; P17 §5; P18 §4. Bounded improvements and failures coexist. No paper establishes a universal monotonic law; the umbrella conclusion is a synthesis, not itself a measurement."
    },
    {
      "claim_id": "C-R2-L017",
      "report_line": 17,
      "outcome": "supported",
      "primary_section_and_scope": "P2 §4; P3 §3; P4 §2. Distinguish cross-task insight retrieval, same-task retry reflection, and within-output refinement. The shared-organization distinction is the report’s inference."
    },
    {
      "claim_id": "C-R2-L027",
      "report_line": 27,
      "outcome": "qualified",
      "primary_section_and_scope": "P1 §2; P2 §4; P3 §3; P9 §3–4; P13 §2; P14 §3. Artifact-location taxonomy is useful synthesis. P1–P14 do not all learn weights; GRPO is a comparator, so the weights category should be labeled contextual."
    },
    {
      "claim_id": "C-R2-L037",
      "report_line": 37,
      "outcome": "qualified",
      "primary_section_and_scope": "P3 §3–4 supports episodic reflection, retry evaluation and mixed internal/external feedback. The “humane signals” wording describes framework flexibility; this audit did not establish human feedback as a measured condition for each experiment. No uniform repeated-optimizer-seed protocol was established."
    },
    {
      "claim_id": "C-R2-L064",
      "report_line": 64,
      "outcome": "qualified",
      "primary_section_and_scope": "P3 §4; P4 §3; P24 §2–3 support bounded self-feedback gains and recognition/preference association. Independent final verification is an inference from bias evidence, not a universal effect of same-family models. P16 §5.4 provides directly relevant self-feedback drift evidence in one task/model setting."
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
    "bibliography_note": "The five-author NeurIPS publication matches the report. The arXiv record also lists Edward Berman, who is absent from the five-author proceedings record. Preserve version-specific authors rather than silently replacing the published list with arXiv metadata. Publisher DOI is 10.52202/075280-0377.",
    "claim_support_separate": true
  }
}
```
<!-- /meta -->

## Read record

Imported audit scope (not new reading):

```json
"arXiv:2303.11366v4, §§3–5; NeurIPS 2023 landing-page citation metadata"
```

## Claims and primary-source checks


## Numbers and setup


## Techniques


## For DMW


## DMW compared with this source


## Open questions


## Report provenance

- [2026-10-20-r1-r2/r2-sources.json row 3](../../../2026-10-20-r1-r2/r2-sources.json) · [authored audit](../../../literature/r2-learning-procedural-knowledge-audit.md); source citations ["P3"]; report citations ["R2:P3"].
- [2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json row 50](../../../2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json) · [authored audit](../../../literature/gemini/r2-procedural-learning.md); source citations ["P2"]; report citations [50].
- [2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json row 7](../../../2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json) · [authored audit](../../../literature/gemini/r2-procedural-learning.md); source citations ["P1", "P11", "P2", "P3", "P4", "P5", "P7", "P8"]; report citations [1, 2, 3, 4, 5, 7, 12, 13, 14, 15, 50].
