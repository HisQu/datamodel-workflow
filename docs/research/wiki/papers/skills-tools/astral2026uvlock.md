---
key: astral2026uvlock
aliases: ["LIT-083"]
lit_ids: ["LIT-083"]
status: skimmed
relevance: useful
dmw: ["P-2", "P-4", "P-6", "P-8", "P-10", "CN-8"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: documentation_cluster
tags: ["skills-tools"]
---
<!-- meta -->
# Structure and files / Locking and syncing

**Astral** · Official publisher material; see fullcitation · 2026

**Full citation:** Astral. *Structure and files* (**21 July 2026** displayed) and *Locking and syncing*. uv documentation, living documentation; retrieved 2026-10-19. No uv binary release pinned. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

Primary evidence: [source 1](https://docs.astral.sh/uv/concepts/projects/layout/) · [source 2](https://docs.astral.sh/uv/concepts/projects/sync/)

Stable key: `astral2026uvlock` · LIT aliases: LIT-083 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-083 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-083--uv-lockfiles-and-synchronization). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Astral. *Structure and files* (**21 July 2026** displayed) and *Locking and syncing*. uv documentation, living documentation; retrieved 2026-10-19. No uv binary release pinned. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

- **C-SKILL-043 — yes:** The report's cross-platform resolved-version claim is supported. Its runtime pinning and offline build distribution are additional DMW design proposals, not guarantees supplied by `uv.lock` alone.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

`uv.lock` records exact resolved dependencies across Python platform markers and is intended for version control. Lock checking and environment synchronization have distinct modes. A lockfile helps reproduce dependency selection, but it is not a digest of the Python interpreter, built native artifacts, model weights or external responses. The report correctly asks for additional runtime identity. [Lockfile](https://docs.astral.sh/uv/concepts/projects/layout/), [Sync](https://docs.astral.sh/uv/concepts/projects/sync/)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

A lockfile helps reproduce dependency selection, but it is not a digest of the Python interpreter, built native artifacts, model weights or external responses.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-13 · Preserve native embedding compatibility — design differs in priority.** The report allows native Python, but the current vector proposal lists JavaScript seed tools and API-compatible embedding routes; Johannes explicitly requests the v1 flow first. **Suggestion:** prioritize a versioned native sentence-transformers adapter with pinned model/checkpoint, preprocessing and runtime evidence; do not make Pyodide/WASI or an API migration a prerequisite. [Intent answers to Q-80](../../../../sources/johannes-intent-2026-10-20.md#answers-to-q-80-condensing-the-v1-workflow-and-q-81-same-day-verbatim), [V-2](../../../../components/vector-search.md#v-2--the-search-code-is-item-tools), [V-4](../../../../components/vector-search.md#v-4--embedding-runs-through-the-connectors-routes), LIT-077 and LIT-083.

- **REC-SKILL-24 · Runtime and dependency identity — agrees with the reproducibility goal; design is less detailed.** P-6 records runtime and SDK versions; the report additionally hashes runtime/dependency artifacts and platform ABI. **Suggestion:** record enough local runtime, dependency and model-checkpoint identity to distinguish native executions; resolve dependencies before user runs and retain verified offline artifacts where feasible. [P-6](../../../../components/processes.md#p-6--the-tool-run), [ADR-0018](../../../../adr/0018-curated-artifacts-and-local-derived-data.md), LIT-073 and LIT-083.

## Open questions

Evidence gap: A lockfile helps reproduce dependency selection, but it is not a digest of the Python interpreter, built native artifacts, model weights or external responses.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
