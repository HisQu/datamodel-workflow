---
key: lancedbndpython
aliases: ["LIT-041"]
lit_ids: ["LIT-041"]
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
# LanceDB / Python

**LanceDB contributors** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** LanceDB contributors. “LanceDB”; “Python” SDK reference. Official repository and living documentation, undated, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

Primary evidence: [source 1](https://github.com/lancedb/lancedb) · [source 2](https://lancedb.github.io/lancedb/python/python/)

Stable key: `lancedbndpython` · LIT aliases: LIT-041 · Area: `vectors`
<!-- /meta -->

## Claims

Origin: [LIT-041 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-041--lancedb-repository-and-python-api-cluster). Report: [supplied original](../../../2026-10-20-gpt6-pro/vector-search.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** LanceDB contributors. “LanceDB”; “Python” SDK reference. Official repository and living documentation, undated, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

**C-041 — yes:** The report's API and licence claims are supported. Its relative product ranking is assessed separately in C-VEC-01.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The [repository](https://github.com/lancedb/lancedb) presents an embedded retrieval library under Apache-2.0. The [Python reference](https://lancedb.github.io/lancedb/python/python/) documents vector-index variants, scalar indexes, where(..., prefilter=True), update, delete and maintenance operations. Its scalar-index and query sections distinguish prefiltering from filtering a search result afterwards. These are relevant capabilities for dynamic scopes. They do not establish that all DMW hierarchy operations are cheap or that LanceDB is the best single-store alternative on the target hardware.

## For DMW

Design references: `V-1`, `V-3`, `V-4`, `V-5`, `V-7`, `V-8`. Topic: [[Embeddings and vector indexes]].

They do not establish that all DMW hierarchy operations are cheap or that LanceDB is the best single-store alternative on the target hardware.

## Ours vs theirs

They do not establish that all DMW hierarchy operations are cheap or that LanceDB is the best single-store alternative on the target hardware.

No source-specific accepted implementation comparison is established here. Read [LIT-041 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-041--lancedb-repository-and-python-api-cluster) and [[Embeddings and vector indexes]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: They do not establish that all DMW hierarchy operations are cheap or that LanceDB is the best single-store alternative on the target hardware.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-041 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** LIT-041, LanceDB contributors, [repository](https://github.com/lancedb/lancedb), [Python API](https://lancedb.github.io/lancedb/python/python/)

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Index literals and query/update/optimize methods read; `IVF_RQ` is the API spelling.

### Checks, version and read scope

Index literals and query/update/optimize methods read; `IVF_RQ` is the API spelling.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-07 | LanceDB is embedded, disk-oriented and Apache-2.0. | yes | Official overview, FAQ, repository and API support this feature bundle (LIT-041/286). |
| GEM-CL-VEC-92 | IVF_RaBitQ is the verified Python API index_type string. | no | The opened API lists IVF_RQ. The report mixes conceptual names, literals and a code sample using the correct IVF_RQ spelling (LIT-041/286). |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Index literals and query/update/optimize methods read; `IVF_RQ` is the API spelling.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for LanceDB / Python evidence within [[Embeddings and vector indexes]]. Index literals and query/update/optimize methods read; `IVF_RQ` is the API spelling.

### Ours vs theirs

Index literals and query/update/optimize methods read; `IVF_RQ` is the API spelling. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Index literals and query/update/optimize methods read; `IVF_RQ` is the API spelling.

Related source identities: [[gem286-lancedb-official-operational-documentation-cluster|LIT-286]].
