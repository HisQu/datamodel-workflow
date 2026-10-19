---
key: qdrantndindexing
aliases: ["LIT-046"]
lit_ids: ["LIT-046"]
status: skimmed
relevance: useful
dmw: ["V-1", "V-3", "V-4", "V-5", "V-7", "V-8"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: software_documentation_cluster
tags: ["vectors"]
---
<!-- meta -->
# Indexing / Quantization

**Qdrant contributors** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Qdrant contributors. “Indexing”; “Quantization”; Qdrant repository. Official living documentation and source, undated, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

Primary evidence: [source 1](https://qdrant.tech/documentation/manage-data/indexing/) · [source 2](https://qdrant.tech/documentation/manage-data/quantization/) · [source 3](https://github.com/qdrant/qdrant)

Stable key: `qdrantndindexing` · LIT aliases: LIT-046 · Area: `vectors`
<!-- /meta -->

## Claims

Origin: [LIT-046 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-046--qdrant-engine-indexing-and-quantisation-cluster). Report: [supplied original](../../../2026-10-20-gpt6-pro/vector-search.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Qdrant contributors. “Indexing”; “Quantization”; Qdrant repository. Official living documentation and source, undated, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

**C-046 — yes:** The report's engine-side payload filtering, quantisation/on-disk facilities and licence are supported. Its recommendation to accept a daemon only later is DMW-specific advice.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The [indexing guide](https://qdrant.tech/documentation/manage-data/indexing/) describes payload indexes, filter-cardinality estimates and vector/payload query planning. The [quantisation guide](https://qdrant.tech/documentation/manage-data/quantization/) documents compressed representations and memory/storage choices. The [engine repository](https://github.com/qdrant/qdrant) is Apache-2.0. These are properties of the engine, not automatically the Python local implementation. Filter-aware indexing is relevant evidence for treating scope selectivity as a first-class query-planning concern.

## For DMW

Design references: `V-1`, `V-3`, `V-4`, `V-5`, `V-7`, `V-8`. Topic: [[Embeddings and vector indexes]].

These are properties of the engine, not automatically the Python local implementation.

## Ours vs theirs

These are properties of the engine, not automatically the Python local implementation.

No source-specific accepted implementation comparison is established here. Read [LIT-046 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-046--qdrant-engine-indexing-and-quantisation-cluster) and [[Embeddings and vector indexes]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: These are properties of the engine, not automatically the Python local implementation.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-046 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** LIT-046, Qdrant contributors, [indexing](https://qdrant.tech/documentation/manage-data/indexing/), [quantization](https://qdrant.tech/documentation/manage-data/quantization/)

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Earlier verified engine configuration evidence; it is not automatic evidence for local-mode/Edge parity.

### Checks, version and read scope

Earlier verified engine configuration evidence; it is not automatic evidence for local-mode/Edge parity.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-18 | Qdrant supports binary quantization, full-vector rescoring and named dense/sparse vectors. | yes | LIT-294/046 verify engine capabilities; the result is not automatically binding/API parity. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Earlier verified engine configuration evidence; it is not automatic evidence for local-mode/Edge parity.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Indexing / Quantization evidence within [[Embeddings and vector indexes]]. Earlier verified engine configuration evidence; it is not automatic evidence for local-mode/Edge parity.

### Ours vs theirs

Earlier verified engine configuration evidence; it is not automatic evidence for local-mode/Edge parity. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Earlier verified engine configuration evidence; it is not automatic evidence for local-mode/Edge parity.

Related source identities: [[gem294-qdrant-storage-and-binary-sparse-vector-cluster|LIT-294]].
