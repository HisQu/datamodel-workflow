---
key: "gem238-pyshacl"
aliases: ["LIT-238"]
lit_ids: ["LIT-238"]
status: "skimmed"
read: "Official README’s data/shapes inputs, validation and inference options."
evidence_scope: "Official README’s data/shapes inputs, validation and inference options.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["ontology"]
---
<!-- meta -->
# pySHACL: A Python validator for SHACL

**RDFLib/pySHACL contributors** | Undated living official documentation,  | year not recorded

**Full citation:** RDFLib/pySHACL contributors. pySHACL: A Python validator for SHACL. Undated living official documentation, retrieved 2026-10-19; no release pinned.

No local open-access PDF recorded; this may be a document or software source. | https://github.com/RDFLib/pySHACL

Key: `gem238-pyshacl` | Area: `ontology` | Type: `document`

LIT IDs: LIT-238

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The project validates RDF against shapes and exposes configurable inference. This supports using a real validator for candidate graphs. Availability does not imply all nodes were targeted or that a conforming graph uses only canonical identifiers.",
  "claims": "| <a id=\"gem-cl-onto-024\"></a>GEM-CL-ONTO-024 | **yes** | OWL inference and SHACL validation are different checks. Concrete candidate graphs need data, shapes, targets and inference configuration. | [LIT-016](https://www.w3.org/TR/shacl/), [LIT-026](https://www.w3.org/TR/owl2-direct-semantics/), [LIT-189](https://www.knowledgegraphnavigator.com/languages/shacl/), [LIT-238](https://github.com/RDFLib/pySHACL) |\n| <a id=\"gem-cl-onto-079\"></a>GEM-CL-ONTO-079 | **no** | SHACL/OWL checks alone do not guarantee zero unknown IRIs. Intended vocabulary membership and shape-target coverage need explicit checks; fresh individual IRIs must remain possible. | [LIT-016](https://www.w3.org/TR/shacl/), [LIT-226](https://arxiv.org/pdf/2404.17524), [LIT-238](https://github.com/RDFLib/pySHACL), [LIT-250](https://www.facebook.com/connecteddata/posts/open-ontologiesplan-a-change-to-a-production-ontology-see-every-consequence-befo/1575455027960192/) |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Official README’s data/shapes inputs, validation and inference options.",
  "evidence_scope": "Official README’s data/shapes inputs, validation and inference options.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-238 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** RDFLib/pySHACL contributors. pySHACL: A Python validator for SHACL. Undated living official documentation, retrieved 2026-10-19; no release pinned.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The project validates RDF against shapes and exposes configurable inference. This supports using a real validator for candidate graphs. Availability does not imply all nodes were targeted or that a conforming graph uses only canonical identifiers.

### Checks, version and read scope

Official README’s data/shapes inputs, validation and inference options.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-024"></a>GEM-CL-ONTO-024 | **yes** | OWL inference and SHACL validation are different checks. Concrete candidate graphs need data, shapes, targets and inference configuration. | [LIT-016](https://www.w3.org/TR/shacl/), [LIT-026](https://www.w3.org/TR/owl2-direct-semantics/), [LIT-189](https://www.knowledgegraphnavigator.com/languages/shacl/), [LIT-238](https://github.com/RDFLib/pySHACL) |
| <a id="gem-cl-onto-079"></a>GEM-CL-ONTO-079 | **no** | SHACL/OWL checks alone do not guarantee zero unknown IRIs. Intended vocabulary membership and shape-target coverage need explicit checks; fresh individual IRIs must remain possible. | [LIT-016](https://www.w3.org/TR/shacl/), [LIT-226](https://arxiv.org/pdf/2404.17524), [LIT-238](https://github.com/RDFLib/pySHACL), [LIT-250](https://www.facebook.com/connecteddata/posts/open-ontologiesplan-a-change-to-a-production-ontology-see-every-consequence-befo/1575455027960192/) |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Official README’s data/shapes inputs, validation and inference options.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for pySHACL: A Python validator for SHACL evidence within [[Ontology lookup]]. The project validates RDF against shapes and exposes configurable inference.

### Ours vs theirs

Availability does not imply all nodes were targeted or that a conforming graph uses only canonical identifiers. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Availability does not imply all nodes were targeted or that a conforming graph uses only canonical identifiers.

Related source identities: [[w3c2017shaclcluster|LIT-016]], [[w3c2012directsemantics|LIT-026]], [[gem189-knowledge-graph-navigator-shacl-guide|LIT-189]], [[gem226-capability-ontology-generation|LIT-226]], [[gem250-connected-data-promotion|LIT-250]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
