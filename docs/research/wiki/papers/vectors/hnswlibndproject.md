---
key: hnswlibndproject
aliases: ["LIT-042"]
lit_ids: ["LIT-042"]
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
# hnswlib

**hnswlib contributors** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** hnswlib contributors. “hnswlib.” Official nmslib repository and LICENSE, undated living source, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

Primary evidence: [source 1](https://github.com/nmslib/hnswlib) · [source 2](https://raw.githubusercontent.com/nmslib/hnswlib/master/LICENSE)

Stable key: `hnswlibndproject` · LIT aliases: LIT-042 · Area: `vectors`
<!-- /meta -->

## Claims

Origin: [LIT-042 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-042--hnswlib-repository-and-licence-cluster). Report: [supplied original](../../../2026-10-20-gpt6-pro/vector-search.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** hnswlib contributors. “hnswlib.” Official nmslib repository and LICENSE, undated living source, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

**C-042 — yes:** The report's HNSW, Python, persistence, updates, filtering and licence claims are supported. Low-RAM suitability still needs measurements.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The [README](https://github.com/nmslib/hnswlib) documents add/update, mark_deleted, replacement of deleted elements, save/load and a label filter in knn_query. It warns that Python filters are slow with multithreading and recommends one thread for that mode. The [licence text](https://raw.githubusercontent.com/nmslib/hnswlib/master/LICENSE) is Apache-2.0. Its ordinary loading API provides no documented memory-mapped serving equivalent to USearch's view path. That difference is a feature comparison, not a measured DMW RAM comparison.

## For DMW

Design references: `V-1`, `V-3`, `V-4`, `V-5`, `V-7`, `V-8`. Topic: [[Embeddings and vector indexes]].

Its ordinary loading API provides no documented memory-mapped serving equivalent to USearch's view path. That difference is a feature comparison, not a measured DMW RAM comparison.

## Ours vs theirs

Its ordinary loading API provides no documented memory-mapped serving equivalent to USearch's view path. That difference is a feature comparison, not a measured DMW RAM comparison.

No source-specific accepted implementation comparison is established here. Read [LIT-042 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-042--hnswlib-repository-and-licence-cluster) and [[Embeddings and vector indexes]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: Its ordinary loading API provides no documented memory-mapped serving equivalent to USearch's view path. That difference is a feature comparison, not a measured DMW RAM comparison.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-042 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** LIT-042, hnswlib contributors, [README](https://github.com/nmslib/hnswlib)

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

`knn_query` supports a label-filter callable; blanket "no filtering" is wrong, while no metadata database is provided.

### Checks, version and read scope

`knn_query` supports a label-filter callable; blanket "no filtering" is wrong, while no metadata database is provided.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-02 | All one-million-vector HNSW configurations inevitably OOM small laptops. | not verifiable | Raw float32 storage is large; connectivity, precision, available RAM and paging differ. Inevitability is not measured (LIT-042/043/044/328). |
| GEM-CL-VEC-26 | hnswlib has no native filtering capability. | no | LIT-042 documents a label filter callable in knn_query. Absence of a metadata database is a different limitation. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is `knn_query` supports a label-filter callable; blanket "no filtering" is wrong, while no metadata database is provided.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for hnswlib evidence within [[Embeddings and vector indexes]]. `knn_query` supports a label-filter callable; blanket "no filtering" is wrong, while no metadata database is provided.

### Ours vs theirs

`knn_query` supports a label-filter callable; blanket "no filtering" is wrong, while no metadata database is provided. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? `knn_query` supports a label-filter callable; blanket "no filtering" is wrong, while no metadata database is provided.

Related source identities: [[metandfaiss|LIT-043]], [[duckdbndvss|LIT-044]], [[gem328-usearch-package-and-rust-api|LIT-328]].
