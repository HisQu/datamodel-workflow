---
key: garciandsqlitevec
aliases: ["LIT-032"]
lit_ids: ["LIT-032"]
status: skimmed
relevance: core
dmw: ["V-1", "V-3", "V-4", "V-5", "V-7", "V-8"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: software_documentation_cluster
tags: ["vectors"]
---
<!-- meta -->
# sqlite-vec / KNN queries / vec0 Virtual Table

**Alex Garcia, sqlite-vec contributors** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Alex Garcia and sqlite-vec contributors. “sqlite-vec”; “KNN queries”; “vec0 Virtual Table.” Official repository and documentation, undated living documentation; documentation banner v0.1.10-alpha.4 when retrieved. **Identity/URL:** verified. **Checked:** 2026-10-19.

Primary evidence: [source 1](https://github.com/asg017/sqlite-vec) · [source 2](https://alexgarcia.xyz/sqlite-vec/features/knn.html) · [source 3](https://alexgarcia.xyz/sqlite-vec/features/vec0.html)

Stable key: `garciandsqlitevec` · LIT aliases: LIT-032 · Area: `vectors`
<!-- /meta -->

## Claims

Origin: [LIT-032 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-032--sqlite-vec-official-project-and-query-documentation-cluster). Report: [supplied original](../../../2026-10-20-gpt6-pro/vector-search.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Alex Garcia and sqlite-vec contributors. “sqlite-vec”; “KNN queries”; “vec0 Virtual Table.” Official repository and documentation, undated living documentation; documentation banner v0.1.10-alpha.4 when retrieved. **Identity/URL:** verified. **Checked:** 2026-10-19.

**C-032 — yes:** The report's documented exact-search option, datatypes, metadata facilities, platforms, licence and pre-v1 caveat are supported. “Ideal” performance remains C-VEC-01/05. The current DMW spec's suggestion of sqlite-vec as an approximate index needs clarification; vec0 exact KNN is not HNSW.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The [repository](https://github.com/asg017/sqlite-vec) documents pure C, float/int8/binary vectors, broad SQLite platforms and a pre-v1 warning. The [KNN page](https://alexgarcia.xyz/sqlite-vec/features/knn.html) documents virtual-table search and manual brute-force distance ordering. The [vec0 page](https://alexgarcia.xyz/sqlite-vec/features/vec0.html) separates metadata, partition and auxiliary columns. These have different filtering semantics. A SQL join after top-k selection does not by itself produce top-k within an arbitrary scope. The project is dual MIT/Apache-2.0 licensed. This evidence concerns the documented vec0 path; experimental files on the repository's moving main branch are not a released ANN guarantee.

## For DMW

Design references: `V-1`, `V-3`, `V-4`, `V-5`, `V-7`, `V-8`. Topic: [[Embeddings and vector indexes]].

These have different filtering semantics. A SQL join after top-k selection does not by itself produce top-k within an arbitrary scope. This evidence concerns the documented vec0 path; experimental files on the repository's moving main branch are not a released ANN guarantee.

## Ours vs theirs

These have different filtering semantics. A SQL join after top-k selection does not by itself produce top-k within an arbitrary scope. This evidence concerns the documented vec0 path; experimental files on the repository's moving main branch are not a released ANN guarantee.

No source-specific accepted implementation comparison is established here. Read [LIT-032 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-032--sqlite-vec-official-project-and-query-documentation-cluster) and [[Embeddings and vector indexes]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: These have different filtering semantics. A SQL join after top-k selection does not by itself produce top-k within an arbitrary scope. This evidence concerns the documented vec0 path; experimental files on the repository's moving main branch are not a released ANN guarantee.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-032 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** LIT-032, Alex Garcia/contributors, [repository](https://github.com/asg017/sqlite-vec), [KNN](https://alexgarcia.xyz/sqlite-vec/features/knn.html)

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Stable exact KNN, vector types and metadata/partition distinctions; no universal scan-time/RAM guarantee.

### Checks, version and read scope

Stable exact KNN, vector types and metadata/partition distinctions; no universal scan-time/RAM guarantee.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-05 | Stable sqlite-vec vec0 is exhaustive; prerelease ANN work is separate. | yes | LIT-032/284 distinguish stable exact search and experimental roadmap work. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Stable exact KNN, vector types and metadata/partition distinctions; no universal scan-time/RAM guarantee.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for sqlite-vec / KNN queries / vec0 Virtual Table evidence within [[Embeddings and vector indexes]]. Stable exact KNN, vector types and metadata/partition distinctions; no universal scan-time/RAM guarantee.

### Ours vs theirs

Stable exact KNN, vector types and metadata/partition distinctions; no universal scan-time/RAM guarantee. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Stable exact KNN, vector types and metadata/partition distinctions; no universal scan-time/RAM guarantee.

Related source identities: [[gem284-sqlite-vec-release-and-roadmap-cluster|LIT-284]].
