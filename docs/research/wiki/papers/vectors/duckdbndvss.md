---
key: duckdbndvss
aliases: ["LIT-044"]
lit_ids: ["LIT-044"]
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
# Vector Similarity Search Extension

**DuckDB contributors, DuckDB Foundation** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** DuckDB contributors and DuckDB Foundation. “Vector Similarity Search Extension”; DuckDB repository. Official living documentation and source, undated, retrieved 2026-10-19. **Identity/URL:** verified after following the official redirect. **Checked:** 2026-10-19.

Primary evidence: [source 1](https://duckdb.org/docs/current/core_extensions/vss) · [source 2](https://github.com/duckdb/duckdb)

Stable key: `duckdbndvss` · LIT aliases: LIT-044 · Area: `vectors`
<!-- /meta -->

## Claims

Origin: [LIT-044 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-044--duckdb-vss-documentation-and-repository-cluster). Report: [supplied original](../../../2026-10-20-gpt6-pro/vector-search.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** DuckDB contributors and DuckDB Foundation. “Vector Similarity Search Extension”; DuckDB repository. Official living documentation and source, undated, retrieved 2026-10-19. **Identity/URL:** verified after following the official redirect. **Checked:** 2026-10-19.

**C-044 — yes:** The report's specific RAM, persistence, datatype, checkpoint and mutation caveats are supported on the check date. Rejecting it for DMW is advice, not a generally proved prohibition.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The [current VSS documentation](https://duckdb.org/docs/current/core_extensions/vss) warns that HNSW persistence is experimental because WAL recovery is incomplete. It states that the index is not buffer managed, must fit in RAM, and is outside memory_limit. It documents float32 vectors, full-index serialisation at checkpoints, live inserts/updates/deletes and re-compaction. Index-option sections explain construction/search trade-offs. The [DuckDB repository](https://github.com/duckdb/duckdb) uses MIT. The older separate hnsw_indexes URLs failed; the consolidated current page contains the relevant evidence.

## For DMW

Design references: `V-1`, `V-3`, `V-4`, `V-5`, `V-7`, `V-8`. Topic: [[Embeddings and vector indexes]].

It states that the index is not buffer managed, must fit in RAM, and is outside memory_limit.

## Ours vs theirs

It states that the index is not buffer managed, must fit in RAM, and is outside memory_limit.

No source-specific accepted implementation comparison is established here. Read [LIT-044 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-044--duckdb-vss-documentation-and-repository-cluster) and [[Embeddings and vector indexes]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: It states that the index is not buffer managed, must fit in RAM, and is outside memory_limit.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-044 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** LIT-044, DuckDB contributors, [current VSS](https://duckdb.org/docs/current/core_extensions/vss), [extension repository](https://github.com/duckdb/duckdb-vss)

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

Limitations and persistence sections support RAM/WAL warnings; static prefilters exist, but search stays approximate.

### Checks, version and read scope

Limitations and persistence sections support RAM/WAL warnings; static prefilters exist, but search stays approximate.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-02 | All one-million-vector HNSW configurations inevitably OOM small laptops. | not verifiable | Raw float32 storage is large; connectivity, precision, available RAM and paging differ. Inevitability is not measured (LIT-042/043/044/328). |
| GEM-CL-VEC-22 | DuckDB VSS RAM is outside memory_limit and persistence has WAL caveats. | yes | LIT-044 current limitations/persistence sections say so. The warning is specific to this extension/index implementation. |
| GEM-CL-VEC-23 | DuckDB supports pushed static prefilters and lazy deletion with compaction. | yes | LIT-044 repository documents transaction-visible filter bitmaps, approximate recall and hnsw_compact_index. Some predicates fall back. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Limitations and persistence sections support RAM/WAL warnings; static prefilters exist, but search stays approximate.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Vector Similarity Search Extension evidence within [[Embeddings and vector indexes]]. Limitations and persistence sections support RAM/WAL warnings; static prefilters exist, but search stays approximate.

### Ours vs theirs

Limitations and persistence sections support RAM/WAL warnings; static prefilters exist, but search stays approximate. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Limitations and persistence sections support RAM/WAL warnings; static prefilters exist, but search stays approximate.

Related source identities: [[hnswlibndproject|LIT-042]], [[metandfaiss|LIT-043]], [[gem328-usearch-package-and-rust-api|LIT-328]].
