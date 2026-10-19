---
key: qdrantndlocal
aliases: ["LIT-045"]
lit_ids: ["LIT-045"]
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
# Python Qdrant Client — Local mode

**Qdrant contributors** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Qdrant contributors. “Python Qdrant Client,” Local mode section. Official qdrant-client repository, undated living README, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

Primary evidence: [source 1](https://github.com/qdrant/qdrant-client)

Stable key: `qdrantndlocal` · LIT aliases: LIT-045 · Area: `vectors`
<!-- /meta -->

## Claims

Origin: [LIT-045 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-045--qdrant-python-local-mode). Report: [supplied original](../../../2026-10-20-gpt6-pro/vector-search.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Qdrant contributors. “Python Qdrant Client,” Local mode section. Official qdrant-client repository, undated living README, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

**C-045 — yes:** The report accurately describes persistent in-process local mode and the maintainers' intended use. “Unnecessarily heavy” is an architectural preference, not demonstrated performance evidence.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The [client README](https://github.com/qdrant/qdrant-client) explicitly documents in-memory local mode and QdrantClient(path=...) for persistent local storage without a Qdrant server. It describes this mode as useful for development, prototyping and testing and directs scaling deployments to server mode. This supports the report's distinction between local Python mode and the full engine. It does not provide a one-million-vector DMW benchmark.

## For DMW

Design references: `V-1`, `V-3`, `V-4`, `V-5`, `V-7`, `V-8`. Topic: [[Embeddings and vector indexes]].

It does not provide a one-million-vector DMW benchmark.

## Ours vs theirs

It does not provide a one-million-vector DMW benchmark.

No source-specific accepted implementation comparison is established here. Read [LIT-045 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-045--qdrant-python-local-mode) and [[Embeddings and vector indexes]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: It does not provide a one-million-vector DMW benchmark.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-045 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** LIT-045, Qdrant contributors, [client README](https://github.com/qdrant/qdrant-client)

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

Local mode section supports persistent Python local mode intended for development/prototyping/testing; no million-vector result.

### Checks, version and read scope

Local mode section supports persistent Python local mode intended for development/prototyping/testing; no million-vector result.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

The source register attributes the following bounded claims; the linked report audit holds the complete independent claim ledger.

| LIT-045, Qdrant contributors, [client README](https://github.com/qdrant/qdrant-client) | Local mode section supports persistent Python local mode intended for development/prototyping/testing; no million-vector result. | yes |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Local mode section supports persistent Python local mode intended for development/prototyping/testing; no million-vector result.

No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Python Qdrant Client — Local mode evidence within [[Embeddings and vector indexes]]. Local mode section supports persistent Python local mode intended for development/prototyping/testing; no million-vector result.

### Ours vs theirs

Local mode section supports persistent Python local mode intended for development/prototyping/testing; no million-vector result. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Local mode section supports persistent Python local mode intended for development/prototyping/testing; no million-vector result.

