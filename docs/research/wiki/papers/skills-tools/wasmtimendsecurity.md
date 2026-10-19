---
key: wasmtimendsecurity
aliases: ["LIT-075"]
lit_ids: ["LIT-075"]
status: skimmed
relevance: useful
dmw: ["P-2", "P-4", "P-6", "P-8", "P-10", "CN-8"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: documentation
tags: ["skills-tools"]
---
<!-- meta -->
# Security

**Bytecode Alliance / Wasmtime contributors** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Bytecode Alliance / Wasmtime contributors. *Security*. Wasmtime documentation, undated living documentation; retrieved 2026-10-19. No exact Wasmtime release is pinned by the report. **Identity verified: yes. Support verdict: partly. Checked: 2026-10-19.**

Primary evidence: [source 1](https://docs.wasmtime.dev/security.html)

Stable key: `wasmtimendsecurity` · LIT aliases: LIT-075 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-075 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-075--wasmtime-security). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **partly**. Audit checked: **2026-10-19**.

**Audit citation:** Bytecode Alliance / Wasmtime contributors. *Security*. Wasmtime documentation, undated living documentation; retrieved 2026-10-19. No exact Wasmtime release is pinned by the report. **Identity verified: yes. Support verdict: partly. Checked: 2026-10-19.**

- **C-SKILL-029 — yes:** The report's memory, explicit-import and WASI filesystem claims are supported.
- **C-SKILL-030 — partly:** Calling Wasmtime the strongest cross-platform choice is a design judgment. The security page establishes mechanisms, not superiority over all listed options.
- **C-SKILL-031 — yes:** Untrusted terminal control sequences are a documented risk. Output handling remains necessary despite runtime isolation.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Wasmtime documents sandboxed execution of untrusted code, bounds-checked linear memory, explicit host imports and capability-based WASI filesystem access. It also discusses implementation mitigations and unsafe terminal effects. These mechanisms substantiate a useful isolation option. They do not establish a universal assurance ranking or measured DMW cold-start cost. Host functions remain responsible for the authority they expose. [Wasmtime security](https://docs.wasmtime.dev/security.html)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

They do not establish a universal assurance ranking or measured DMW cold-start cost.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-12 · WASI tier — agrees with the design's later path.** ADR-0015 leaves room for a Wasm runtime. **Suggestion:** select exact WASI interfaces, Wasmtime version, host imports, resource controls and negative tests before enabling unreviewed trials. [ADR-0015 consequences](../../../../adr/0015-tools-run-on-the-hosts-connector.md#consequences), LIT-075 and LIT-076.

- **REC-SKILL-20 · Schema and output safety — agrees with the design, with added controls.** DMW specifies schemas and bounded outputs. **Suggestion:** reject unresolved network `$ref`s by default, bound validation complexity and stdout/stderr, and render control characters inert before terminal or UI display. [MCP quality](../../../../components/mcp-endpoint.md#quality), [P-6](../../../../components/processes.md#p-6--the-tool-run), LIT-067, LIT-068 and LIT-075.

## Open questions

Evidence gap: They do not establish a universal assurance ranking or measured DMW cold-start cost.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-075 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Bytecode Alliance / Wasmtime contributors. Security. Living docs, retrieved 2026-10-19. [Source](https://docs.wasmtime.dev/security.html)

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Guest memory and explicit host imports; no absolute security ranking.

### Checks, version and read scope

Guest memory and explicit host imports; no absolute security ranking.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-32 — yes.** *Section 2: WebAssembly isolation and explicitly granted host interfaces can limit guest memory and filesystem authority.* LIT-075/LIT-076 support the mechanism with host-function qualifications.
- **GEM-CL-SKILL-33 — no.** *Section 2: Pyodide/WASI runs identically via V8 or Wasmtime and is the only 100% uniform zero-admin sandbox.* Pyodide’s Emscripten environment is not interchangeable with WASI. Host imports and bridges matter; LIT-075–LIT-077 do not establish exclusivity or 100% assurance.

### Numbers and setup limits

Guest memory and explicit host imports; no absolute security ranking.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Security evidence within [[Skills MCP and sandboxing]]. Guest memory and explicit host imports; no absolute security ranking.

### Ours vs theirs

Guest memory and explicit host imports; no absolute security ranking. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Guest memory and explicit host imports; no absolute security ranking.

Related source identities: [[wasindinterfaces|LIT-076]], [[pyodidendcompatibility|LIT-077]].
