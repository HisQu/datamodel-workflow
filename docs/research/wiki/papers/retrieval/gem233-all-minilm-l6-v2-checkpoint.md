---
key: "gem233-all-minilm-l6-v2-checkpoint"
aliases: ["LIT-233"]
lit_ids: ["LIT-233"]
status: "skimmed"
read: "Official model card’s encoding/usage and dimension description."
evidence_scope: "Official model card’s encoding/usage and dimension description.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["retrieval"]
---
<!-- meta -->
# all-MiniLM-L6-v2 model card

**Sentence Transformers contributors** | Undated living official documentation,  | year not recorded

**Full citation:** Sentence Transformers contributors. all-MiniLM-L6-v2 model card. Undated living official documentation, retrieved 2026-10-19; no release pinned.

No local open-access PDF recorded; this may be a document or software source. | https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2

Key: `gem233-all-minilm-l6-v2-checkpoint` | Area: `retrieval` | Type: `document`

LIT IDs: LIT-233

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The model is a real local sentence encoder. Its existence does not make it RIGOR’s retrieval encoder or establish multilingual medieval recall. RIGOR’s MiniLM evaluation use must remain separate from its MPNet retrieval configuration.",
  "claims": "| <a id=\"gem-cl-onto-041\"></a>GEM-CL-ONTO-041 | **partly** | RIGOR v1 uses MPNet for retrieval and MiniLM for evaluation. The cited current PDF is v2 and does use MiniLM retrieval. The report mixes revisions. | [LIT-197](https://arxiv.org/html/2506.01232v1), [LIT-252](https://arxiv.org/pdf/2506.01232v2), [LIT-233](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) |\n| <a id=\"gem-cl-onto-084\"></a>GEM-CL-ONTO-084 | **partly** | Under 10 MB can cover 5,000 384-D float32 vectors (7.68 MB), not 1,024-D BGE-M3 vectors (20.48 MB) or the complete encoder/index process. | [LIT-230](https://huggingface.co/BAAI/bge-m3), [LIT-231](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Official model card’s encoding/usage and dimension description.",
  "evidence_scope": "Official model card’s encoding/usage and dimension description.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-233 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Sentence Transformers contributors. all-MiniLM-L6-v2 model card. Undated living official documentation, retrieved 2026-10-19; no release pinned.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The model is a real local sentence encoder. Its existence does not make it RIGOR’s retrieval encoder or establish multilingual medieval recall. RIGOR’s MiniLM evaluation use must remain separate from its MPNet retrieval configuration.

### Checks, version and read scope

Official model card’s encoding/usage and dimension description.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-041"></a>GEM-CL-ONTO-041 | **partly** | RIGOR v1 uses MPNet for retrieval and MiniLM for evaluation. The cited current PDF is v2 and does use MiniLM retrieval. The report mixes revisions. | [LIT-197](https://arxiv.org/html/2506.01232v1), [LIT-252](https://arxiv.org/pdf/2506.01232v2), [LIT-233](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) |
| <a id="gem-cl-onto-084"></a>GEM-CL-ONTO-084 | **partly** | Under 10 MB can cover 5,000 384-D float32 vectors (7.68 MB), not 1,024-D BGE-M3 vectors (20.48 MB) or the complete encoder/index process. | [LIT-230](https://huggingface.co/BAAI/bge-m3), [LIT-231](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Official model card’s encoding/usage and dimension description.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for all-MiniLM-L6-v2 model card evidence within [[Ontology lookup]]. RIGOR’s MiniLM evaluation use must remain separate from its MPNet retrieval configuration.

### Ours vs theirs

Its existence does not make it RIGOR’s retrieval encoder or establish multilingual medieval recall. RIGOR’s MiniLM evaluation use must remain separate from its MPNet retrieval configuration. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Its existence does not make it RIGOR’s retrieval encoder or establish multilingual medieval recall. RIGOR’s MiniLM evaluation use must remain separate from its MPNet retrieval configuration.

Related source identities: [[gem197-rigor|LIT-197]], [[gem230-bge-m3|LIT-230]], [[gem231-multilingual-minilm-checkpoint|LIT-231]], [[gem252-rigor-revised-preprint|LIT-252]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
