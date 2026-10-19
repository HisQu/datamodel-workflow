---
key: sbertndruntime
aliases: ["LIT-031"]
lit_ids: ["LIT-031"]
status: skimmed
relevance: core
dmw: ["V-1", "V-3", "V-4", "V-5", "V-7", "V-8"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: documentation_cluster
tags: ["vectors"]
---
<!-- meta -->
# SentenceTransformer

**Sentence Transformers maintainers** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Sentence Transformers maintainers. “SentenceTransformer” API reference and Sentence Transformers documentation. Official project documentation, undated living documentation, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

Primary evidence: [source 1](https://sbert.net/) · [source 2](https://sbert.net/docs/package_reference/sentence_transformer/model.html)

Stable key: `sbertndruntime` · LIT aliases: LIT-031 · Area: `vectors`
<!-- /meta -->

## Claims

Origin: [LIT-031 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-031--sentence-transformers-runtime-documentation-cluster). Report: [supplied original](../../../2026-10-20-gpt6-pro/vector-search.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Sentence Transformers maintainers. “SentenceTransformer” API reference and Sentence Transformers documentation. Official project documentation, undated living documentation, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

**C-031 — yes:** Local Sentence Transformers encoding and explicit embedding configuration are supported. This checks the framework underlying the report and Johannes's reuse request. A local adapter and an HTTP embedding route are separate integration choices.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The official API exposes model revision selection, CPU device selection, prompts, output precision, normalisation and truncation options. These are controls whose values can affect cached embeddings. The library can run the existing local model flow without choosing a new provider. Its API options do not prove that arbitrary truncation preserves a model's retrieval quality. Opened [documentation](https://sbert.net/) and [current model API](https://sbert.net/docs/package_reference/sentence_transformer/model.html); the older SentenceTransformer API URL redirects to that page.

## For DMW

Design references: `V-1`, `V-3`, `V-4`, `V-5`, `V-7`, `V-8`. Topic: [[Embeddings and vector indexes]].

Its API options do not prove that arbitrary truncation preserves a model's retrieval quality.

## Ours vs theirs

Its API options do not prove that arbitrary truncation preserves a model's retrieval quality.

No source-specific accepted implementation comparison is established here. Read [LIT-031 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-031--sentence-transformers-runtime-documentation-cluster) and [[Embeddings and vector indexes]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: Its API options do not prove that arbitrary truncation preserves a model's retrieval quality.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-031 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** LIT-031, Sentence Transformers maintainers, [model API](https://sbert.net/docs/package_reference/sentence_transformer/model.html)

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Original audit/API options: CPU use, revision, precision and backend controls exist; "PyTorch-only" is too broad.

### Checks, version and read scope

Original audit/API options: CPU use, revision, precision and backend controls exist; "PyTorch-only" is too broad.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-36 | Sentence Transformers necessarily means a PyTorch-only CPU pipeline. | no | Existing LIT-031 documents alternative backend/precision controls. Framework name alone does not determine the runtime footprint. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Original audit/API options: CPU use, revision, precision and backend controls exist; "PyTorch-only" is too broad.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for SentenceTransformer evidence within [[Embeddings and vector indexes]]. Original audit/API options: CPU use, revision, precision and backend controls exist; "PyTorch-only" is too broad.

### Ours vs theirs

Original audit/API options: CPU use, revision, precision and backend controls exist; "PyTorch-only" is too broad. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Original audit/API options: CPU use, revision, precision and backend controls exist; "PyTorch-only" is too broad.

