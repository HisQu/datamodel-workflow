---
key: usearchndproject
aliases: ["LIT-033"]
lit_ids: ["LIT-033"]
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
# USearch

**USearch maintainers** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** USearch maintainers and contributors. “USearch.” Official unum-cloud repository, undated living README, retrieved 2026-10-19; no release pin claimed. **Identity/URL:** verified. **Checked:** 2026-10-19.

Primary evidence: [source 1](https://github.com/unum-cloud/USearch)

Stable key: `usearchndproject` · LIT aliases: LIT-033 · Area: `vectors`
<!-- /meta -->

## Claims

Origin: [LIT-033 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-033--usearch-official-project). Report: [supplied original](../../../2026-10-20-gpt6-pro/vector-search.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** USearch maintainers and contributors. “USearch.” Official unum-cloud repository, undated living README, retrieved 2026-10-19; no release pin claimed. **Identity/URL:** verified. **Checked:** 2026-10-19.

**C-033 — yes:** The report's feature-level case for considering USearch is supported. Its assertion that this is DMW's best low-RAM complement to SQLite is a separate untested prediction, C-VEC-01.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The [README](https://github.com/unum-cloud/USearch) documents HNSW, exact search, save/load, memory-mapped views, deletion, arbitrary filtering predicates and several lower precision vector formats. It shows both bf16 and f16 and distinguishes loading from viewing a file. Linux, macOS and Windows are listed; the licence is Apache-2.0. The advertised speed comparisons use specific hardware and configurations. They are not measurements on DMW's target laptops. Nor does a memory-mapped view establish the same mutation behaviour as a fully loaded mutable index.

## For DMW

Design references: `V-1`, `V-3`, `V-4`, `V-5`, `V-7`, `V-8`. Topic: [[Embeddings and vector indexes]].

They are not measurements on DMW's target laptops.

## Ours vs theirs

They are not measurements on DMW's target laptops.

No source-specific accepted implementation comparison is established here. Read [LIT-033 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-033--usearch-official-project) and [[Embeddings and vector indexes]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: They are not measurements on DMW's target laptops.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-033 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** LIT-033, USearch contributors, [README](https://github.com/unum-cloud/USearch)

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Feature sections: HNSW, views, low precision, predicates; no proof it loses every DMW comparison.

### Checks, version and read scope

Feature sections: HNSW, views, low precision, predicates; no proof it loses every DMW comparison.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-24 | USearch supports views, low precision, predicate filtering and compaction. | yes | LIT-033/328 primary API sections support this bounded feature statement; format/binding version still matters. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Feature sections: HNSW, views, low precision, predicates; no proof it loses every DMW comparison.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for USearch evidence within [[Embeddings and vector indexes]]. Feature sections: HNSW, views, low precision, predicates; no proof it loses every DMW comparison.

### Ours vs theirs

Feature sections: HNSW, views, low precision, predicates; no proof it loses every DMW comparison. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Feature sections: HNSW, views, low precision, predicates; no proof it loses every DMW comparison.

Related source identities: [[gem328-usearch-package-and-rust-api|LIT-328]].
