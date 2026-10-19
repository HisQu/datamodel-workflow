---
key: sqlitendwith
aliases: ["LIT-054"]
lit_ids: ["LIT-054"]
status: skimmed
relevance: core
dmw: ["V-1", "V-3", "V-4", "V-5", "V-7", "V-8"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: documentation
tags: ["vectors"]
---
<!-- meta -->
# The WITH Clause

**SQLite developers** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** SQLite developers. “The WITH Clause.” Official SQLite language documentation, undated living documentation, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

Primary evidence: [source 1](https://www.sqlite.org/lang_with.html)

Stable key: `sqlitendwith` · LIT aliases: LIT-054 · Area: `vectors`
<!-- /meta -->

## Claims

Origin: [LIT-054 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-054--sqlite-hierarchy-queries-supplemental-official-source). Report: [supplied original](../../../2026-10-20-gpt6-pro/vector-search.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** SQLite developers. “The WITH Clause.” Official SQLite language documentation, undated living documentation, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

**C-054 — yes:** The report's relational treatment of hierarchy has an official implementation basis. Keeping SQLite as a local derived projection is an architectural inference, not a change of DMW's source of truth.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The [official documentation](https://www.sqlite.org/lang_with.html) demonstrates recursive common table expressions for trees and graphs. This supports the feasibility of resolving parent/child scopes in a local relational projection. It does not prove a specific schema, materialised path design, one-million-entry latency or low-RAM behaviour. A local SQLite projection also does not replace the canonical versioned corpus store specified by DMW.

## For DMW

Design references: `V-1`, `V-3`, `V-4`, `V-5`, `V-7`, `V-8`. Topic: [[Embeddings and vector indexes]].

It does not prove a specific schema, materialised path design, one-million-entry latency or low-RAM behaviour. A local SQLite projection also does not replace the canonical versioned corpus store specified by DMW.

## Ours vs theirs

It does not prove a specific schema, materialised path design, one-million-entry latency or low-RAM behaviour. A local SQLite projection also does not replace the canonical versioned corpus store specified by DMW.

No source-specific accepted implementation comparison is established here. Read [LIT-054 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-054--sqlite-hierarchy-queries-supplemental-official-source) and [[Embeddings and vector indexes]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: It does not prove a specific schema, materialised path design, one-million-entry latency or low-RAM behaviour. A local SQLite projection also does not replace the canonical versioned corpus store specified by DMW.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
