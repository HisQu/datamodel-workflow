---
key: "gem202-meyer-and-colleagues-chatgpt-experiments"
aliases: ["LIT-202"]
lit_ids: ["LIT-202"]
status: "skimmed"
read: "PDF §§4.2–4.3, Tables 2–3; abstract and cited ResearchGate route opened."
evidence_scope: "PDF §§4.2–4.3, Tables 2–3; abstract and cited ResearchGate route opened.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "paper"
tags: ["ontology"]
---
<!-- meta -->
# LLM-assisted Knowledge Graph Engineering: Experiments with ChatGPT

**Lars-Peter Meyer, Claus Stadler, Johannes Frey, Norman Radtke, Kurt Junghanns, Roy Meissner, Gordian Dziwis, Kirill Bulert, Michael Martin** | arXiv preprint | 2023

**Full citation:** Lars-Peter Meyer, Claus Stadler, Johannes Frey, Norman Radtke, Kurt Junghanns, Roy Meissner, Gordian Dziwis, Kirill Bulert and Michael Martin. LLM-assisted Knowledge Graph Engineering: Experiments with ChatGPT. arXiv:2307.06917v1, 2023-07-13; ESWC 2023 Satellite Events version also represented by the cited ResearchGate page.

No local open-access PDF recorded; this may be a document or software source. | https://arxiv.org/pdf/2307.06917

Key: `gem202-meyer-and-colleagues-chatgpt-experiments` | Area: `ontology` | Type: `paper`

LIT IDs: LIT-202

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2023-07-13",
  "identity_verified": true,
  "summary": "Mondial serialization counts match the report. Five queries per tested model were syntactically valid but none produced the correct result. This is not zero execution success, not a 2026 MCP-wrapper evaluation, and not a universal format ranking. JSON-LD namespace drift is observed; its pretraining explanation is an interpretation.",
  "claims": "| <a id=\"gem-cl-onto-050\"></a>GEM-CL-ONTO-050 | **no** | The Mondial result is 0/5 correct answers with 5/5 syntactically valid queries, not zero execution success, and it predates the cited MCP wrappers. | [LIT-202](https://arxiv.org/pdf/2307.06917), [LIT-203](https://github.com/ekzhu/mcp-server-sparql), [LIT-204](https://github.com/rareba/sparql-mcp) |\n| <a id=\"gem-cl-onto-051\"></a>GEM-CL-ONTO-051 | **yes** | The Mondial table gives Turtle 5,339; Functional 9,696; Manchester 11,336; RDF/XML 17,179; JSON-LD 47,229 tokens. | [LIT-202](https://arxiv.org/pdf/2307.06917) |\n| <a id=\"gem-cl-onto-054\"></a>GEM-CL-ONTO-054 | **partly** | Meyer documents JSON-LD/schema namespace drift. The report’s causal claim about dominant web pretraining is not an experimentally isolated explanation. | [LIT-202](https://arxiv.org/pdf/2307.06917) |\n| <a id=\"gem-cl-onto-055\"></a>GEM-CL-ONTO-055 | **partly** | Turtle is smallest among the listed Mondial serializations. That does not make JSON-LD destructive or Turtle universally most reliable for all models/tasks. | [LIT-202](https://arxiv.org/pdf/2307.06917) |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "PDF §§4.2–4.3, Tables 2–3; abstract and cited ResearchGate route opened.",
  "evidence_scope": "PDF §§4.2–4.3, Tables 2–3; abstract and cited ResearchGate route opened.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-202 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Lars-Peter Meyer, Claus Stadler, Johannes Frey, Norman Radtke, Kurt Junghanns, Roy Meissner, Gordian Dziwis, Kirill Bulert and Michael Martin. LLM-assisted Knowledge Graph Engineering: Experiments with ChatGPT. arXiv:2307.06917v1, 2023-07-13; ESWC 2023 Satellite Events version also represented by the cited ResearchGate page.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Mondial serialization counts match the report. Five queries per tested model were syntactically valid but none produced the correct result. This is not zero execution success, not a 2026 MCP-wrapper evaluation, and not a universal format ranking. JSON-LD namespace drift is observed; its pretraining explanation is an interpretation.

### Checks, version and read scope

PDF §§4.2–4.3, Tables 2–3; abstract and cited ResearchGate route opened.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-050"></a>GEM-CL-ONTO-050 | **no** | The Mondial result is 0/5 correct answers with 5/5 syntactically valid queries, not zero execution success, and it predates the cited MCP wrappers. | [LIT-202](https://arxiv.org/pdf/2307.06917), [LIT-203](https://github.com/ekzhu/mcp-server-sparql), [LIT-204](https://github.com/rareba/sparql-mcp) |
| <a id="gem-cl-onto-051"></a>GEM-CL-ONTO-051 | **yes** | The Mondial table gives Turtle 5,339; Functional 9,696; Manchester 11,336; RDF/XML 17,179; JSON-LD 47,229 tokens. | [LIT-202](https://arxiv.org/pdf/2307.06917) |
| <a id="gem-cl-onto-054"></a>GEM-CL-ONTO-054 | **partly** | Meyer documents JSON-LD/schema namespace drift. The report’s causal claim about dominant web pretraining is not an experimentally isolated explanation. | [LIT-202](https://arxiv.org/pdf/2307.06917) |
| <a id="gem-cl-onto-055"></a>GEM-CL-ONTO-055 | **partly** | Turtle is smallest among the listed Mondial serializations. That does not make JSON-LD destructive or Turtle universally most reliable for all models/tasks. | [LIT-202](https://arxiv.org/pdf/2307.06917) |

### Numbers and setup limits

This is not zero execution success, not a 2026 MCP-wrapper evaluation, and not a universal format ranking.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for LLM-assisted Knowledge Graph Engineering: Experiments with ChatGPT evidence within [[Ontology lookup]]. Mondial serialization counts match the report.

### Ours vs theirs

This is not zero execution success, not a 2026 MCP-wrapper evaluation, and not a universal format ranking. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? This is not zero execution success, not a 2026 MCP-wrapper evaluation, and not a universal format ranking.

Related source identities: [[gem203-ekzhu-sparql-mcp|LIT-203]], [[gem204-rareba-sparql-mcp|LIT-204]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
