---
key: "gem228-open-ontologies-official-implementation"
aliases: ["LIT-228"]
lit_ids: ["LIT-228"]
status: "skimmed"
read: "README’s scope/limitations, optional feature tools and ecosystem governance description."
evidence_scope: "README’s scope/limitations, optional feature tools and ecosystem governance description.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["ontology"]
---
<!-- meta -->
# Open Ontologies

**Fabio Rovai and contributors** | Undated living GitHub README and ECOSYSTEM.md,  | year not recorded

**Full citation:** Fabio Rovai and contributors. Open Ontologies. Undated living GitHub README and ECOSYSTEM.md, retrieved 2026-10-19; current source was not pinned to the preprint revision.

No local open-access PDF recorded; this may be a document or software source. | https://github.com/fabio-rovai/open-ontologies

Key: `gem228-open-ontologies-official-implementation` | Area: `ontology` | Type: `document`

LIT IDs: LIT-228

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The current repository documents a broader lifecycle and proof-checking implementation. Some tools depend on optional features absent from default binaries. Tool counts and reasoning claims must be tied to builds. Its independent-checker discussion expressly limits what agreement between similar implementations establishes.",
  "claims": "| <a id=\"gem-cl-onto-005\"></a>GEM-CL-ONTO-005 | **partly** | Rust/Oxigraph and the historical tool counts are documented. Current tools depend on revision and optional build features; complete DL support is not established by those counts. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-187](https://news.ycombinator.com/item?id=47356390), [LIT-201](https://skillsllm.com/skill/open-ontologies), [LIT-228](https://github.com/fabio-rovai/open-ontologies) |\n| <a id=\"gem-cl-onto-052\"></a>GEM-CL-ONTO-052 | **no** | Oxigraph, OWL RL, partial tableaux and full DL reasoners cannot be interchanged as one complete consistency gate. Profile/feature coverage must be explicit. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-228](https://github.com/fabio-rovai/open-ontologies), [LIT-236](https://github.com/oxigraph/oxigraph), [LIT-242](https://www.cs.ox.ac.uk/isg/tools/HermiT/), [LIT-251](https://www.w3.org/TR/owl2-profiles/) |\n| <a id=\"gem-cl-onto-081\"></a>GEM-CL-ONTO-081 | **no** | Agentic lookup does not itself eliminate index synchronization drift, guarantee proofs for every annotation or remove all hardware constraints. The proposed hybrid still has derived indexes. | [LIT-228](https://github.com/fabio-rovai/open-ontologies), [LIT-024](https://arxiv.org/abs/2410.05779), [LIT-025](https://arxiv.org/abs/2404.16130) |\n| <a id=\"gem-cl-onto-097\"></a>GEM-CL-ONTO-097 | **not verifiable** | A verification-token commit lock and queue behavior are proposed server contracts, not existing DMW behavior demonstrated by MCP or these projects. | [LIT-066](https://modelcontextprotocol.io/specification/2026-07-28/server/tools), [LIT-228](https://github.com/fabio-rovai/open-ontologies) |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "README’s scope/limitations, optional feature tools and ecosystem governance description.",
  "evidence_scope": "README’s scope/limitations, optional feature tools and ecosystem governance description.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-228 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Fabio Rovai and contributors. Open Ontologies. Undated living GitHub README and ECOSYSTEM.md, retrieved 2026-10-19; current source was not pinned to the preprint revision.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The current repository documents a broader lifecycle and proof-checking implementation. Some tools depend on optional features absent from default binaries. Tool counts and reasoning claims must be tied to builds. Its independent-checker discussion expressly limits what agreement between similar implementations establishes.

### Checks, version and read scope

README’s scope/limitations, optional feature tools and ecosystem governance description.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-005"></a>GEM-CL-ONTO-005 | **partly** | Rust/Oxigraph and the historical tool counts are documented. Current tools depend on revision and optional build features; complete DL support is not established by those counts. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-187](https://news.ycombinator.com/item?id=47356390), [LIT-201](https://skillsllm.com/skill/open-ontologies), [LIT-228](https://github.com/fabio-rovai/open-ontologies) |
| <a id="gem-cl-onto-052"></a>GEM-CL-ONTO-052 | **no** | Oxigraph, OWL RL, partial tableaux and full DL reasoners cannot be interchanged as one complete consistency gate. Profile/feature coverage must be explicit. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-228](https://github.com/fabio-rovai/open-ontologies), [LIT-236](https://github.com/oxigraph/oxigraph), [LIT-242](https://www.cs.ox.ac.uk/isg/tools/HermiT/), [LIT-251](https://www.w3.org/TR/owl2-profiles/) |
| <a id="gem-cl-onto-081"></a>GEM-CL-ONTO-081 | **no** | Agentic lookup does not itself eliminate index synchronization drift, guarantee proofs for every annotation or remove all hardware constraints. The proposed hybrid still has derived indexes. | [LIT-228](https://github.com/fabio-rovai/open-ontologies), [LIT-024](https://arxiv.org/abs/2410.05779), [LIT-025](https://arxiv.org/abs/2404.16130) |
| <a id="gem-cl-onto-097"></a>GEM-CL-ONTO-097 | **not verifiable** | A verification-token commit lock and queue behavior are proposed server contracts, not existing DMW behavior demonstrated by MCP or these projects. | [LIT-066](https://modelcontextprotocol.io/specification/2026-07-28/server/tools), [LIT-228](https://github.com/fabio-rovai/open-ontologies) |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is README’s scope/limitations, optional feature tools and ecosystem governance description.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Open Ontologies evidence within [[Ontology lookup]]. The current repository documents a broader lifecycle and proof-checking implementation.

### Ours vs theirs

Tool counts and reasoning claims must be tied to builds. Its independent-checker discussion expressly limits what agreement between similar implementations establishes. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Tool counts and reasoning claims must be tied to builds. Its independent-checker discussion expressly limits what agreement between similar implementations establishes.

Related source identities: [[guo2024lightrag|LIT-024]], [[edge2024graphrag|LIT-025]], [[mcp2026toolrevisions|LIT-066]], [[gem182-open-ontologies-preprint|LIT-182]], [[gem187-open-ontologies-launch-post|LIT-187]], [[gem201-skillsllm-listing|LIT-201]], [[gem236-oxigraph|LIT-236]], [[gem242-hermit|LIT-242]], [[gem251-owl-2-profiles|LIT-251]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
