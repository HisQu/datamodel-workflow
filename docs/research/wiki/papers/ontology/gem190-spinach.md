---
key: "gem190-spinach"
aliases: ["LIT-190"]
lit_ids: ["LIT-190"]
status: "skimmed"
read: "§4 actions/state, output limits, rollback policy; abstract and benchmark results; all four cited manifestations opened."
evidence_scope: "§4 actions/state, output limits, rollback policy; abstract and benchmark results; all four cited manifestations opened.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "paper"
tags: ["ontology"]
---
<!-- meta -->
# SPINACH: SPARQL-Based Information Navigation for Challenging Real-World Questions

**Shicheng Liu, Sina J. Semnani, Harold Triedman, Jialiang Xu, Isaac Dan Zhao, Monica S. Lam** | Findings of EMNLP 2024 | 2024

**Full citation:** Shicheng Liu, Sina J. Semnani, Harold Triedman, Jialiang Xu, Isaac Dan Zhao and Monica S. Lam. SPINACH: SPARQL-Based Information Navigation for Challenging Real-World Questions. Findings of EMNLP 2024, pp. 15977–16001, ACL; arXiv:2407.11417v2, 2024-10-21.

No local open-access PDF recorded; this may be a document or software source. | https://arxiv.org/html/2407.11417v2

Key: `gem190-spinach` | Area: `ontology` | Type: `paper`

LIT IDs: LIT-190

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2024-10-21",
  "identity_verified": true,
  "summary": "The agent keeps action history, searches identifiers, inspects entries/examples and executes SPARQL. Search/table caps and 15-plus-15 action budgets are explicit implementation settings. Query execution is not an OWL/SHACL annotation gate. QALD-10’s reported improvement is 10.0%, unlike the report’s 27–31% range for all three QALD datasets.",
  "claims": "| <a id=\"gem-cl-onto-018\"></a>GEM-CL-ONTO-018 | **not verifiable** | The cited works do not establish tool granularity as the primary determinant of all agent stability, or prove overload from every multi-tool design. | [LIT-180](https://openreview.net/pdf?id=7MVoH9Y3mi), [LIT-181](https://aclanthology.org/2025.acl-long.468.pdf), [LIT-190](https://arxiv.org/html/2407.11417v2), [LIT-205](https://www.reddit.com/r/mcp/comments/1ooqeqy/mcp_tool_descriptions_best_practices/) |\n| <a id=\"gem-cl-onto-019\"></a>GEM-CL-ONTO-019 | **yes** | SPINACH has five actions and retains action/observation history rather than a growing subgraph state. | [LIT-190](https://arxiv.org/html/2407.11417v2) |\n| <a id=\"gem-cl-onto-020\"></a>GEM-CL-ONTO-020 | **yes** | The SPINACH abstract reports at least 38.1% F1 improvement over its best listed baseline. Preserve the authors’ metric wording. | [LIT-190](https://arxiv.org/html/2407.11417v2) |\n| <a id=\"gem-cl-onto-021\"></a>GEM-CL-ONTO-021 | **no** | The reported QALD-7/9+/10 improvements are 31.0%, 27.0% and 10.0%. The report’s 27–31% range excludes the actual QALD-10 result. | [LIT-190](https://arxiv.org/html/2407.11417v2) |\n| <a id=\"gem-cl-onto-022\"></a>GEM-CL-ONTO-022 | **yes** | SPINACH limits search output to eight entities/four properties and large query tables to first/last five rows. | [LIT-190](https://arxiv.org/html/2407.11417v2) |\n| <a id=\"gem-cl-onto-023\"></a>GEM-CL-ONTO-023 | **yes** | Its policy budgets 15 actions plus rollback allowance, with 30 total actions. These are study settings. | [LIT-190](https://arxiv.org/html/2407.11417v2) |\n| <a id=\"gem-cl-onto-031\"></a>GEM-CL-ONTO-031 | **partly** | SPINACH supports identifier search, entry inspection, examples and execution. It does not implement the report’s mandatory OWL/SHACL validation or mapped_terms state header. | [LIT-190](https://arxiv.org/html/2407.11417v2) |\n| <a id=\"gem-cl-onto-039\"></a>GEM-CL-ONTO-039 | **not verifiable** | Batching four mentions may reduce calls arithmetically, but 60–75% end-to-end inference savings were not tested for DMW. | [LIT-190](https://arxiv.org/html/2407.11417v2) |\n| <a id=\"gem-cl-onto-040\"></a>GEM-CL-ONTO-040 | **not verifiable** | SPINACH’s output caps are documented; the report attributes a separate causal reliability improvement without an isolated truncation ablation. | [LIT-190](https://arxiv.org/html/2407.11417v2) |\n| <a id=\"gem-cl-onto-094\"></a>GEM-CL-ONTO-094 | **not verifiable** | Annotation 6+3 calls, proposal 10+4 calls, 2,500/6,000 context tokens and 600-token response caps are untested workflow settings. | [LIT-190](https://arxiv.org/html/2407.11417v2), [LIT-209](https://proceedings.mlr.press/v284/barua25a.html) |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "§4 actions/state, output limits, rollback policy; abstract and benchmark results; all four cited manifestations opened.",
  "evidence_scope": "§4 actions/state, output limits, rollback policy; abstract and benchmark results; all four cited manifestations opened.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-190 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Shicheng Liu, Sina J. Semnani, Harold Triedman, Jialiang Xu, Isaac Dan Zhao and Monica S. Lam. SPINACH: SPARQL-Based Information Navigation for Challenging Real-World Questions. Findings of EMNLP 2024, pp. 15977–16001, ACL; arXiv:2407.11417v2, 2024-10-21.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The agent keeps action history, searches identifiers, inspects entries/examples and executes SPARQL. Search/table caps and 15-plus-15 action budgets are explicit implementation settings. Query execution is not an OWL/SHACL annotation gate. QALD-10’s reported improvement is 10.0%, unlike the report’s 27–31% range for all three QALD datasets.

### Checks, version and read scope

§4 actions/state, output limits, rollback policy; abstract and benchmark results; all four cited manifestations opened.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-018"></a>GEM-CL-ONTO-018 | **not verifiable** | The cited works do not establish tool granularity as the primary determinant of all agent stability, or prove overload from every multi-tool design. | [LIT-180](https://openreview.net/pdf?id=7MVoH9Y3mi), [LIT-181](https://aclanthology.org/2025.acl-long.468.pdf), [LIT-190](https://arxiv.org/html/2407.11417v2), [LIT-205](https://www.reddit.com/r/mcp/comments/1ooqeqy/mcp_tool_descriptions_best_practices/) |
| <a id="gem-cl-onto-019"></a>GEM-CL-ONTO-019 | **yes** | SPINACH has five actions and retains action/observation history rather than a growing subgraph state. | [LIT-190](https://arxiv.org/html/2407.11417v2) |
| <a id="gem-cl-onto-020"></a>GEM-CL-ONTO-020 | **yes** | The SPINACH abstract reports at least 38.1% F1 improvement over its best listed baseline. Preserve the authors’ metric wording. | [LIT-190](https://arxiv.org/html/2407.11417v2) |
| <a id="gem-cl-onto-021"></a>GEM-CL-ONTO-021 | **no** | The reported QALD-7/9+/10 improvements are 31.0%, 27.0% and 10.0%. The report’s 27–31% range excludes the actual QALD-10 result. | [LIT-190](https://arxiv.org/html/2407.11417v2) |
| <a id="gem-cl-onto-022"></a>GEM-CL-ONTO-022 | **yes** | SPINACH limits search output to eight entities/four properties and large query tables to first/last five rows. | [LIT-190](https://arxiv.org/html/2407.11417v2) |
| <a id="gem-cl-onto-023"></a>GEM-CL-ONTO-023 | **yes** | Its policy budgets 15 actions plus rollback allowance, with 30 total actions. These are study settings. | [LIT-190](https://arxiv.org/html/2407.11417v2) |
| <a id="gem-cl-onto-031"></a>GEM-CL-ONTO-031 | **partly** | SPINACH supports identifier search, entry inspection, examples and execution. It does not implement the report’s mandatory OWL/SHACL validation or mapped_terms state header. | [LIT-190](https://arxiv.org/html/2407.11417v2) |
| <a id="gem-cl-onto-039"></a>GEM-CL-ONTO-039 | **not verifiable** | Batching four mentions may reduce calls arithmetically, but 60–75% end-to-end inference savings were not tested for DMW. | [LIT-190](https://arxiv.org/html/2407.11417v2) |
| <a id="gem-cl-onto-040"></a>GEM-CL-ONTO-040 | **not verifiable** | SPINACH’s output caps are documented; the report attributes a separate causal reliability improvement without an isolated truncation ablation. | [LIT-190](https://arxiv.org/html/2407.11417v2) |
| <a id="gem-cl-onto-094"></a>GEM-CL-ONTO-094 | **not verifiable** | Annotation 6+3 calls, proposal 10+4 calls, 2,500/6,000 context tokens and 600-token response caps are untested workflow settings. | [LIT-190](https://arxiv.org/html/2407.11417v2), [LIT-209](https://proceedings.mlr.press/v284/barua25a.html) |

### Numbers and setup limits

Search/table caps and 15-plus-15 action budgets are explicit implementation settings. QALD-10’s reported improvement is 10.0%, unlike the report’s 27–31% range for all three QALD datasets.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for SPINACH: SPARQL-Based Information Navigation for Challenging Real-World Questions evidence within [[Ontology lookup]]. The agent keeps action history, searches identifiers, inspects entries/examples and executes SPARQL.

### Ours vs theirs

Query execution is not an OWL/SHACL annotation gate. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Query execution is not an OWL/SHACL annotation gate.

Related source identities: [[gem180-agentic-tool-knowledge-graphs|LIT-180]], [[gem181-kg-agent|LIT-181]], [[gem205-tool-description-forum-post|LIT-205]], [[gem209-description-logic-concept-learning|LIT-209]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
