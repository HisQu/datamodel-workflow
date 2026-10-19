---
key: "gem189-knowledge-graph-navigator-shacl-guide"
aliases: ["LIT-189"]
lit_ids: ["LIT-189"]
status: "skimmed"
read: "Guide’s targets, constraints and OWL comparison; checked against LIT-016 and LIT-026."
evidence_scope: "Guide’s targets, constraints and OWL comparison; checked against LIT-016 and LIT-026.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["ontology"]
---
<!-- meta -->
# SHACL: Validating Knowledge Graphs with Shapes

**Knowledge Graph Navigator** | Undated living guide,  | year not recorded

**Full citation:** Knowledge Graph Navigator. SHACL: Validating Knowledge Graphs with Shapes. Undated living guide, retrieved 2026-10-19; no individual author verified.

No local open-access PDF recorded; this may be a document or software source. | https://www.knowledgegraphnavigator.com/languages/shacl/

Key: `gem189-knowledge-graph-navigator-shacl-guide` | Area: `ontology` | Type: `document`

LIT IDs: LIT-189

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The guide explains shape-based validation and the distinction from OWL inference. It supplies useful orientation, but the normative SHACL specification determines target and constraint behavior. It does not prescribe DMW’s inference profile, budgets, repair success or engine choice.",
  "claims": "| <a id=\"gem-cl-onto-024\"></a>GEM-CL-ONTO-024 | **yes** | OWL inference and SHACL validation are different checks. Concrete candidate graphs need data, shapes, targets and inference configuration. | [LIT-016](https://www.w3.org/TR/shacl/), [LIT-026](https://www.w3.org/TR/owl2-direct-semantics/), [LIT-189](https://www.knowledgegraphnavigator.com/languages/shacl/), [LIT-238](https://github.com/RDFLib/pySHACL) |\n| <a id=\"gem-cl-onto-025\"></a>GEM-CL-ONTO-025 | **no** | Domain/range and inherited property relevance are not closed lists of permitted predicates. A domain/range mismatch need not be an OWL inconsistency. | [LIT-016](https://www.w3.org/TR/shacl/), [LIT-026](https://www.w3.org/TR/owl2-direct-semantics/) |\n| <a id=\"gem-cl-onto-026\"></a>GEM-CL-ONTO-026 | **no** | No explicit disjointness proof does not entail compatibility. A Boolean-only tool result loses unknown, unsupported, timeout and not-run states. | [LIT-026](https://www.w3.org/TR/owl2-direct-semantics/), [LIT-251](https://www.w3.org/TR/owl2-profiles/) |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Guide’s targets, constraints and OWL comparison; checked against LIT-016 and LIT-026.",
  "evidence_scope": "Guide’s targets, constraints and OWL comparison; checked against LIT-016 and LIT-026.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-189 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Knowledge Graph Navigator. SHACL: Validating Knowledge Graphs with Shapes. Undated living guide, retrieved 2026-10-19; no individual author verified.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The guide explains shape-based validation and the distinction from OWL inference. It supplies useful orientation, but the normative SHACL specification determines target and constraint behavior. It does not prescribe DMW’s inference profile, budgets, repair success or engine choice.

### Checks, version and read scope

Guide’s targets, constraints and OWL comparison; checked against LIT-016 and LIT-026.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-024"></a>GEM-CL-ONTO-024 | **yes** | OWL inference and SHACL validation are different checks. Concrete candidate graphs need data, shapes, targets and inference configuration. | [LIT-016](https://www.w3.org/TR/shacl/), [LIT-026](https://www.w3.org/TR/owl2-direct-semantics/), [LIT-189](https://www.knowledgegraphnavigator.com/languages/shacl/), [LIT-238](https://github.com/RDFLib/pySHACL) |
| <a id="gem-cl-onto-025"></a>GEM-CL-ONTO-025 | **no** | Domain/range and inherited property relevance are not closed lists of permitted predicates. A domain/range mismatch need not be an OWL inconsistency. | [LIT-016](https://www.w3.org/TR/shacl/), [LIT-026](https://www.w3.org/TR/owl2-direct-semantics/) |
| <a id="gem-cl-onto-026"></a>GEM-CL-ONTO-026 | **no** | No explicit disjointness proof does not entail compatibility. A Boolean-only tool result loses unknown, unsupported, timeout and not-run states. | [LIT-026](https://www.w3.org/TR/owl2-direct-semantics/), [LIT-251](https://www.w3.org/TR/owl2-profiles/) |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Guide’s targets, constraints and OWL comparison; checked against LIT-016 and LIT-026.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for SHACL: Validating Knowledge Graphs with Shapes evidence within [[Ontology lookup]]. It does not prescribe DMW’s inference profile, budgets, repair success or engine choice.

### Ours vs theirs

It does not prescribe DMW’s inference profile, budgets, repair success or engine choice. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It does not prescribe DMW’s inference profile, budgets, repair success or engine choice.

Related source identities: [[w3c2017shaclcluster|LIT-016]], [[w3c2012directsemantics|LIT-026]], [[gem238-pyshacl|LIT-238]], [[gem251-owl-2-profiles|LIT-251]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
