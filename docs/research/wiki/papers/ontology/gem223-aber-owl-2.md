---
key: "gem223-aber-owl-2"
aliases: ["LIT-223"]
lit_ids: ["LIT-223"]
status: "skimmed"
read: "README architecture and evaluation table."
evidence_scope: "README architecture and evaluation table.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["ontology"]
---
<!-- meta -->
# Aber-OWL 2: Distributed ontology query system

**bio-ontology-research-group and contributors** | Undated living official repository,  | year not recorded

**Full citation:** bio-ontology-research-group and contributors. Aber-OWL 2: Distributed ontology query system. Undated living official repository, retrieved 2026-10-19; release/year not pinned.

No local open-access PDF recorded; this may be a document or software source. | https://github.com/bio-ontology-research-group/aberowl2

Key: `gem223-aber-owl-2` | Area: `ontology` | Type: `document`

LIT IDs: LIT-223

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The README reports 162 scoped terms, 122 positives, 40 constructed negatives and 3,231 scored runs. Deterministic exact resolution is a separate condition. These are project-reported biomedical tests; they do not set DMW’s 85% abstention target.",
  "claims": "| <a id=\"gem-cl-onto-076\"></a>GEM-CL-ONTO-076 | **yes** | Aber-OWL 2’s README reports 3,231 runs over 162 terms (122 positive, 40 negative). These are project-reported, not DMW measurements. | [LIT-223](https://github.com/bio-ontology-research-group/aberowl2) |\n| <a id=\"gem-cl-onto-078\"></a>GEM-CL-ONTO-078 | **not verifiable** | The 200-record gold set, 150/50 split, one–two withheld terms and 30–50 competency questions are proposed study sizes, not validated sampling requirements. | [LIT-225](https://www.smarason.is/en/blogg/building-institutional-knowledge-graph-neo4j), [LIT-223](https://github.com/bio-ontology-research-group/aberowl2) |\n| <a id=\"gem-cl-onto-098\"></a>GEM-CL-ONTO-098 | **partly** | The proposed precision/recall-gap/utilization formulas are usable definitions. They need zero-denominator rules, task-specific IRI roles and alternative valid gold annotations; negative-grounding accuracy is not precision. | [LIT-223](https://github.com/bio-ontology-research-group/aberowl2), [LIT-224](https://d-nb.info/1382528000/34) |\n| <a id=\"gem-cl-onto-099\"></a>GEM-CL-ONTO-099 | **not verifiable** | Targets P≥0.92/0.96, MTR≤0.10, abstention≥0.85, F1≥0.70, CQ≥90%, LER≥0.40 and 100% after four repairs are unvalidated DMW goals. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-198](https://ceur-ws.org/Vol-4246/llms4kgoe-6.pdf), [LIT-223](https://github.com/bio-ontology-research-group/aberowl2), [LIT-224](https://d-nb.info/1382528000/34) |\n| <a id=\"gem-cl-onto-102\"></a>GEM-CL-ONTO-102 | **partly** | Splitting search misses from selection drops is a useful proposed diagnostic. It is not by itself proof of a single cause; gold ambiguity and validator/configuration errors also matter. | [LIT-180](https://openreview.net/pdf?id=7MVoH9Y3mi), [LIT-223](https://github.com/bio-ontology-research-group/aberowl2) |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "README architecture and evaluation table.",
  "evidence_scope": "README architecture and evaluation table.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-223 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** bio-ontology-research-group and contributors. Aber-OWL 2: Distributed ontology query system. Undated living official repository, retrieved 2026-10-19; release/year not pinned.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The README reports 162 scoped terms, 122 positives, 40 constructed negatives and 3,231 scored runs. Deterministic exact resolution is a separate condition. These are project-reported biomedical tests; they do not set DMW’s 85% abstention target.

### Checks, version and read scope

README architecture and evaluation table.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-076"></a>GEM-CL-ONTO-076 | **yes** | Aber-OWL 2’s README reports 3,231 runs over 162 terms (122 positive, 40 negative). These are project-reported, not DMW measurements. | [LIT-223](https://github.com/bio-ontology-research-group/aberowl2) |
| <a id="gem-cl-onto-078"></a>GEM-CL-ONTO-078 | **not verifiable** | The 200-record gold set, 150/50 split, one–two withheld terms and 30–50 competency questions are proposed study sizes, not validated sampling requirements. | [LIT-225](https://www.smarason.is/en/blogg/building-institutional-knowledge-graph-neo4j), [LIT-223](https://github.com/bio-ontology-research-group/aberowl2) |
| <a id="gem-cl-onto-098"></a>GEM-CL-ONTO-098 | **partly** | The proposed precision/recall-gap/utilization formulas are usable definitions. They need zero-denominator rules, task-specific IRI roles and alternative valid gold annotations; negative-grounding accuracy is not precision. | [LIT-223](https://github.com/bio-ontology-research-group/aberowl2), [LIT-224](https://d-nb.info/1382528000/34) |
| <a id="gem-cl-onto-099"></a>GEM-CL-ONTO-099 | **not verifiable** | Targets P≥0.92/0.96, MTR≤0.10, abstention≥0.85, F1≥0.70, CQ≥90%, LER≥0.40 and 100% after four repairs are unvalidated DMW goals. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-198](https://ceur-ws.org/Vol-4246/llms4kgoe-6.pdf), [LIT-223](https://github.com/bio-ontology-research-group/aberowl2), [LIT-224](https://d-nb.info/1382528000/34) |
| <a id="gem-cl-onto-102"></a>GEM-CL-ONTO-102 | **partly** | Splitting search misses from selection drops is a useful proposed diagnostic. It is not by itself proof of a single cause; gold ambiguity and validator/configuration errors also matter. | [LIT-180](https://openreview.net/pdf?id=7MVoH9Y3mi), [LIT-223](https://github.com/bio-ontology-research-group/aberowl2) |

### Numbers and setup limits

The README reports 162 scoped terms, 122 positives, 40 constructed negatives and 3,231 scored runs. These are project-reported biomedical tests; they do not set DMW’s 85% abstention target.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Aber-OWL 2: Distributed ontology query system evidence within [[Ontology lookup]]. These are project-reported biomedical tests; they do not set DMW’s 85% abstention target.

### Ours vs theirs

These are project-reported biomedical tests; they do not set DMW’s 85% abstention target. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? These are project-reported biomedical tests; they do not set DMW’s 85% abstention target.

Related source identities: [[gem180-agentic-tool-knowledge-graphs|LIT-180]], [[gem182-open-ontologies-preprint|LIT-182]], [[gem198-og-nsd|LIT-198]], [[gem224-llms4ol-2025-overview|LIT-224]], [[gem225-institutional-kg-practitioner-report|LIT-225]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
