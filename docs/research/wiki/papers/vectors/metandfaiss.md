---
key: metandfaiss
aliases: ["LIT-043"]
lit_ids: ["LIT-043"]
status: skimmed
relevance: useful
dmw: ["V-1", "V-3", "V-4", "V-5", "V-7", "V-8"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: software_documentation
tags: ["vectors"]
---
<!-- meta -->
# Faiss

**Meta FAIR, FAISS contributors** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Meta FAIR and FAISS contributors. “Faiss.” Official facebookresearch repository, undated living README, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

Primary evidence: [source 1](https://github.com/facebookresearch/faiss)

Stable key: `metandfaiss` · LIT aliases: LIT-043 · Area: `vectors`
<!-- /meta -->

## Claims

Origin: [LIT-043 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-043--faiss-official-project). Report: [supplied original](../../../2026-10-20-gpt6-pro/vector-search.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Meta FAIR and FAISS contributors. “Faiss.” Official facebookresearch repository, undated living README, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

**C-043 — yes:** The report's vector-search toolkit and MIT-licence characterization is supported. “Most flexible” is comparative judgement, covered by C-VEC-01 rather than a measured fact.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The [official project](https://github.com/facebookresearch/faiss) provides dense-vector search and clustering with exact and approximate indexes, compressed representations and CPU/GPU implementations. Its repository licence is MIT. The library indexes vectors; it is not DMW's versioned document or hierarchy store. Different index types have different training, update and filtering constraints. This supports benchmarking FAISS while keeping source references outside it. Windows packaging and performance were not tested in this audit.

## For DMW

Design references: `V-1`, `V-3`, `V-4`, `V-5`, `V-7`, `V-8`. Topic: [[Embeddings and vector indexes]].

The library indexes vectors; it is not DMW's versioned document or hierarchy store. Different index types have different training, update and filtering constraints. Windows packaging and performance were not tested in this audit.

## Ours vs theirs

The library indexes vectors; it is not DMW's versioned document or hierarchy store. Different index types have different training, update and filtering constraints. Windows packaging and performance were not tested in this audit.

No source-specific accepted implementation comparison is established here. Read [LIT-043 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-043--faiss-official-project) and [[Embeddings and vector indexes]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: The library indexes vectors; it is not DMW's versioned document or hierarchy store. Different index types have different training, update and filtering constraints. Windows packaging and performance were not tested in this audit.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-043 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Reuse LIT-043 in ../embeddings-and-vector-indexes.md: Meta FAIR and FAISS contributors. Faiss. Official repository, undated living README, retrieved 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

FAISS supplies dense-vector similarity search with several index and hardware options. It is the actual indexing family in the RIGOR papers. It is not the canonical ontology store and does not by itself establish DMW retrieval quality.

### Checks, version and read scope

Official README reopened.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-041"></a>GEM-CL-ONTO-041 | **partly** | RIGOR v1 uses MPNet for retrieval and MiniLM for evaluation. The cited current PDF is v2 and does use MiniLM retrieval. The report mixes revisions. | [LIT-197](https://arxiv.org/html/2506.01232v1), [LIT-252](https://arxiv.org/pdf/2506.01232v2), [LIT-233](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) |
| <a id="gem-cl-onto-042"></a>GEM-CL-ONTO-042 | **partly** | V2 explicitly sets k=3 per source. Both revisions retrieve ontology, external-repository and documentation context, broader than labels/definitions alone. | [LIT-197](https://arxiv.org/html/2506.01232v1), [LIT-252](https://arxiv.org/pdf/2506.01232v2) |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Official README reopened.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Faiss evidence within [[Ontology lookup]]. It is not the canonical ontology store and does not by itself establish DMW retrieval quality.

### Ours vs theirs

It is not the canonical ontology store and does not by itself establish DMW retrieval quality. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It is not the canonical ontology store and does not by itself establish DMW retrieval quality.

Related source identities: [[gem197-rigor|LIT-197]], [[gem233-all-minilm-l6-v2-checkpoint|LIT-233]], [[gem252-rigor-revised-preprint|LIT-252]].

## Gemini report attribution: LIT-043 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** LIT-043, Meta FAIR/contributors, [FAISS README](https://github.com/facebookresearch/faiss)

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

CPU index toolkit, MIT licence and compressed/exact/approximate families; no universal budget.

### Checks, version and read scope

CPU index toolkit, MIT licence and compressed/exact/approximate families; no universal budget.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-02 | All one-million-vector HNSW configurations inevitably OOM small laptops. | not verifiable | Raw float32 storage is large; connectivity, precision, available RAM and paging differ. Inevitability is not measured (LIT-042/043/044/328). |
| GEM-CL-VEC-27 | FAISS has an on-disk IVF path as well as in-memory index families. | yes | LIT-043/355 verify this. It does not prove a universal small memory budget. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is CPU index toolkit, MIT licence and compressed/exact/approximate families; no universal budget.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Faiss evidence within [[Embeddings and vector indexes]]. CPU index toolkit, MIT licence and compressed/exact/approximate families; no universal budget.

### Ours vs theirs

CPU index toolkit, MIT licence and compressed/exact/approximate families; no universal budget. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? CPU index toolkit, MIT licence and compressed/exact/approximate families; no universal budget.

Related source identities: [[hnswlibndproject|LIT-042]], [[duckdbndvss|LIT-044]], [[gem328-usearch-package-and-rust-api|LIT-328]], [[gem355-faiss-on-disk-inverted-lists|LIT-355]].
