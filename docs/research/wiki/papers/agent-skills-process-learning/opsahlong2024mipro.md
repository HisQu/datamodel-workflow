---
key: opsahlong2024mipro
aliases: ["LIT-692"]
status: skimmed
read: []
relevance: useful
dmw: []
lit_ids: ["LIT-692"]
tags: [agent-skills-process-learning]
---
<!-- meta -->
# Optimizing Instructions and Demonstrations for Multi-Stage Language Model Programs

**Opsahl-Ong, Krista, Ryan, Michael J., Purtell, Josh, Broman, David, Potts, Christopher, Zaharia, Matei, Khattab, Omar** | EMNLP 2024:9340–9366 | 2024

**Full citation:** Opsahl-Ong, Krista, Ryan, Michael J., Purtell, Josh, Broman, David, Potts, Christopher, Zaharia, Matei, Khattab, Omar; Optimizing Instructions and Demonstrations for Multi-Stage Language Model Programs; EMNLP 2024:9340–9366; 2024; 10.18653/v1/2024.emnlp-main.525

No local open-access PDF recorded; this may be a document or software source. | 10.18653/v1/2024.emnlp-main.525 | https://aclanthology.org/2024.emnlp-main.525/ | https://arxiv.org/html/2406.11695 | https://aclanthology.org/2024.emnlp-main.525.pdf | https://arxiv.org/html/2406.11695v2

Key: `opsahlong2024mipro` | Area: `agent-skills-process-learning` | Type: `paper`

LIT IDs: LIT-692

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "status": "skimmed",
  "read": "EMNLP 2024 PDF and arXiv:2406.11695v2, §§3–6, Table 2, Appendix B and result discussion",
  "evidence_scope": "Exact imported audit scope below; no new primary reading by integration.",
  "summary": "MIPRO’s joint instruction/demonstration search is supported. §5 uses 500 train, 500 development and up to 2,000 test examples, with dataset-specific exceptions. §5.2 and Table 2 explicitly report five runs and Wilcoxon signed-rank tests. The abstract says five of seven and up to 13% accuracy; Table 2 supports a rounded 13-point gain for HotPotQA Conditional: 23.3 versus Bootstrap RS 10.4 (12.9 points). Name this comparator rather than universalizing the gain or assuming all seven programs are multi-stage. The Heart Disease and ordinary Iris results are counterexamples to universal dominance.",
  "claims": [
    {
      "claim_id": "C-R2-L007",
      "report_line": 7,
      "outcome": "qualified",
      "primary_section_and_scope": "P1 §3; P2 §5; P11 §4; P12 §3; P15 v1 §4; P16 §4–5; P17 §5; P18 §4. Bounded improvements and failures coexist. No paper establishes a universal monotonic law; the umbrella conclusion is a synthesis, not itself a measurement."
    },
    {
      "claim_id": "C-R2-L025",
      "report_line": 25,
      "outcome": "qualified",
      "primary_section_and_scope": "P9 §5–6/Table 2 supports joint search and reported headline but uses both single- and multi-stage programs, five runs and dataset exceptions; “13 percentage points” is stronger than the abstract’s “13% accuracy” without a named comparator. P10 has a 2025 Nature version, so preprint-only status is contradicted."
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
      "claim_id": "C-R2-L040",
      "report_line": 40,
      "outcome": "contradicted",
      "primary_section_and_scope": "P9 §5.2 and Table 2 explicitly use five runs and Wilcoxon tests; the report’s variance cell omits a central reported design feature. §5.1 has train/dev/test counts and exceptions, and final metrics are task-specific. Generic selection-overfitting is a risk inference."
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
    },
    {
      "claim_id": "C-R2-L111",
      "report_line": 111,
      "outcome": "qualified",
      "primary_section_and_scope": "P17 §4.4 and P18 §3.2 support separating acquisition from frozen/hidden deployment. The additional three-way selection/test protocol is a sensible proposal, explicitly implemented in P11 §4 and P9 §5 rather than demonstrated by every cited benchmark."
    },
    {
      "claim_id": "C-R2-L113",
      "report_line": 113,
      "outcome": "qualified",
      "primary_section_and_scope": "P16 Appendix E/Table 7 repeats solver execution, not full optimization/skill acquisition. Thus its SD cannot be cited as measured optimizer-run variance. P25 supports reporting randomness; P9 §5.2 independently provides a five-optimizer-run example. Keep recommendation but correct its stated empirical basis."
    }
  ],
  "verification": {
    "identity": "verified",
    "bibliography_outcome": "verified",
    "bibliography_note": "Seven authors, title, EMNLP 2024:9340–9366, DOI 10.18653/v1/2024.emnlp-main.525 match. This MIPRO paper is distinct from the DSPy paper and should not replace its identity.",
    "claim_support_separate": true
  }
}
```
<!-- /meta -->

## Read record

Imported audit scope (not new reading):

```json
"EMNLP 2024 PDF and arXiv:2406.11695v2, §§3–6, Table 2, Appendix B and result discussion"
```

## Claims and primary-source checks


## Numbers and setup


## Techniques


## For DMW


## DMW compared with this source


## Open questions


## Report provenance

- [2026-10-20-r1-r2/r2-sources.json row 9](../../../2026-10-20-r1-r2/r2-sources.json) · [authored audit](../../../literature/r2-learning-procedural-knowledge-audit.md); source citations ["P9"]; report citations ["R2:P9"].
- [2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json row 55](../../../2026-10-20-r1-r2/gemini-r2-procedural-learning-sources.json) · [authored audit](../../../literature/gemini/r2-procedural-learning.md); source citations ["P6"]; report citations [55].
