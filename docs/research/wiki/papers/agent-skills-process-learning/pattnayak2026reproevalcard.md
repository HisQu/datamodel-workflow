---
key: pattnayak2026reproevalcard
aliases: ["LIT-707"]
status: skimmed
read: []
relevance: useful
dmw: []
lit_ids: ["LIT-707"]
tags: [agent-skills-process-learning]
---
<!-- meta -->
# ReproEvalCard: A Reporting Standard for Reproducible Evaluation of LLM Pipelines

**Pattnayak, Priyaranjan, Bhatia, Apoorv** | ACL 2026, Volume 2: Short Papers:238–249 | 2026

**Full citation:** Pattnayak, Priyaranjan, Bhatia, Apoorv; ReproEvalCard: A Reporting Standard for Reproducible Evaluation of LLM Pipelines; ACL 2026, Volume 2: Short Papers:238–249; 2026; 10.18653/v1/2026.acl-short.22

No local open-access PDF recorded; this may be a document or software source. | 10.18653/v1/2026.acl-short.22 | https://aclanthology.org/2026.acl-short.22/ | https://aclanthology.org/2026.acl-short.22.pdf

Key: `pattnayak2026reproevalcard` | Area: `agent-skills-process-learning` | Type: `paper`

LIT IDs: LIT-707

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "status": "skimmed",
  "read": "ACL 2026 PDF, §§3–5, Appendix A coding rubric and corpus lists/tables",
  "evidence_scope": "Exact imported audit scope below; no new primary reading by integration.",
  "summary": "The paper reports an audit of 55 pipeline papers (2022–2025), missing randomness controls 75% and intermediate traces 61%; these are availability/reporting rates under its rubric, not rerun failure rates or a random census of all LLM papers. §5 proposes a reporting card for prompts, judge configuration, retrieval snapshots, execution details and intermediate artifacts. Treat it as a published proposal, not a mandatory or universally adopted standard.",
  "claims": [
    {
      "claim_id": "C-R2-L011",
      "report_line": 11,
      "outcome": "qualified",
      "primary_section_and_scope": "P17 §4.4/§5.3; P18 §3.2/§4. Nonparametric artifact adaptation with bounded benefits is a defensible synthesis. Freezing is a strong transfer-test design, not the only legitimate evaluation of online adaptation."
    },
    {
      "claim_id": "C-R2-L050",
      "report_line": 50,
      "outcome": "qualified",
      "primary_section_and_scope": "P17 §4.4; P18 §3.2/Appendix A.3; P25 §5. The proposed evaluation chain is methodological synthesis. No cited paper empirically proves that the entire combined checklist is necessary/sufficient for all procedural systems."
    },
    {
      "claim_id": "C-R2-L052",
      "report_line": 52,
      "outcome": "qualified",
      "primary_section_and_scope": "P22 §3; P23 §2; P24 §2–3; P25 §3–5. Judge biases/reporting gaps support caution. Best-of-many-run selection correction and hierarchical uncertainty are reasonable recommendations, but were not independently validated as a complete statistical protocol by this citation bundle."
    },
    {
      "claim_id": "C-R2-L054",
      "report_line": 54,
      "outcome": "supported",
      "primary_section_and_scope": "P25 abstract, §3 selection/coding and §4.1: 55 papers from 2022–2025, reported missing randomness controls 75% and intermediate traces 61%. These are rubric-based reporting rates, not failed rerun rates."
    },
    {
      "claim_id": "C-R2-L082",
      "report_line": 82,
      "outcome": "qualified",
      "primary_section_and_scope": "P27 §2; P28 §2/§5.2; P25 §5 support metadata packaging/execution provenance/reporting. The exact proposed skill evidence package, reviewer record and publication policy are synthesis. Use source trajectory identifiers or protected references when full logs cannot be shared."
    },
    {
      "claim_id": "C-R2-L100",
      "report_line": 100,
      "outcome": "qualified",
      "primary_section_and_scope": "P1 §2; P2 §4; P9 §3–4; P14 §3 and P17 §4 distinguish adaptation artifacts. The proposed versioned held-out claim template is the report’s recommended reporting form, not a measured requirement common to all source papers."
    },
    {
      "claim_id": "C-R2-L102",
      "report_line": 102,
      "outcome": "qualified",
      "primary_section_and_scope": "P25 §5 proposes a reporting standard; its abstract/§4 reports 75%/61% missing artifacts. It does not show every three-run improvement claim is false, and “requires” means within this proposed card, not a binding cross-field mandate."
    },
    {
      "claim_id": "C-R2-L104",
      "report_line": 104,
      "outcome": "qualified",
      "primary_section_and_scope": "P22 §3; P23 calibration methods; P24 §2–3; P25 §5 support reporting judge/version/prompt/settings and order calibration. The complete minimum checklist is synthesis; independence and human calibration remain task-specific."
    },
    {
      "claim_id": "C-R2-L113",
      "report_line": 113,
      "outcome": "qualified",
      "primary_section_and_scope": "P16 Appendix E/Table 7 repeats solver execution, not full optimization/skill acquisition. Thus its SD cannot be cited as measured optimizer-run variance. P25 supports reporting randomness; P9 §5.2 independently provides a five-optimizer-run example. Keep recommendation but correct its stated empirical basis."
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
    "bibliography_note": "Priyaranjan Pattnayak and Apoorv Bhatia; ACL 2026 Short Papers:238–249; DOI 10.18653/v1/2026.acl-short.22 match. This recent source was directly retrieved, not dismissed as future-dated.",
    "claim_support_separate": true
  }
}
```
<!-- /meta -->

## Read record

Imported audit scope (not new reading):

```json
"ACL 2026 PDF, §§3–5, Appendix A coding rubric and corpus lists/tables"
```

## Claims and primary-source checks


## Numbers and setup


## Techniques


## For DMW


## DMW compared with this source


## Open questions


## Report provenance

- [2026-10-20-r1-r2/r2-sources.json row 25](../../../2026-10-20-r1-r2/r2-sources.json) · [authored audit](../../../literature/r2-learning-procedural-knowledge-audit.md); source citations ["P25"]; report citations ["R2:P25"].
