---
key: wasindinterfaces
aliases: ["LIT-076"]
lit_ids: ["LIT-076"]
status: skimmed
relevance: useful
dmw: ["P-2", "P-4", "P-6", "P-8", "P-10", "CN-8"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: software_documentation
tags: ["skills-tools"]
---
<!-- meta -->
# WebAssembly System Interface

**WebAssembly Community Group / WASI Subgroup contributors** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** WebAssembly Community Group / WASI Subgroup contributors. *WebAssembly System Interface*. Official WASI repository, undated living repository; retrieved 2026-10-19. No single WASI interface version is selected in the report. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19. Supplemental source.**

Primary evidence: [source 1](https://github.com/WebAssembly/WASI)

Stable key: `wasindinterfaces` · LIT aliases: LIT-076 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-076 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-076--wasi-identity-and-interface-boundary). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** WebAssembly Community Group / WASI Subgroup contributors. *WebAssembly System Interface*. Official WASI repository, undated living repository; retrieved 2026-10-19. No single WASI interface version is selected in the report. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19. Supplemental source.**

- **C-SKILL-032 — yes:** Supplemental check: “supports WASI” is not enough to establish package compatibility. DMW would need explicit interface/runtime requirements.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

WASI is the WebAssembly System Interface, with individual APIs developed through separate proposals. It is an interface family, not a synonym for Wasmtime, browser WebAssembly or Pyodide. A runtime comparison must specify the actual interface version and host imports. The report's general WASI direction is compatible with that distinction, but leaves its runtime contract open. [WASI repository](https://github.com/WebAssembly/WASI)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

It is an interface family, not a synonym for Wasmtime, browser WebAssembly or Pyodide.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-12 · WASI tier — agrees with the design's later path.** ADR-0015 leaves room for a Wasm runtime. **Suggestion:** select exact WASI interfaces, Wasmtime version, host imports, resource controls and negative tests before enabling unreviewed trials. [ADR-0015 consequences](../../../../adr/0015-tools-run-on-the-hosts-connector.md#consequences), LIT-075 and LIT-076.

- **REC-SKILL-29 · Capability discovery — agrees with the design.** Runtime availability, native skills, extension support and model support are different facts. **Suggestion:** keep each fact sourced and dated, leave unknowns unknown and use explicit probes rather than hardcoded provider/model assumptions or a single scalar sandbox-strength label. [Capabilities CAP-1 to CAP-5](../../../../components/capabilities.md#cap-1--facts-come-from-five-places-each-named), [ADR-0017](../../../../adr/0017-capabilities-as-discovered-facts.md), LIT-065, LIT-076 and LIT-087.

## Open questions

Evidence gap: It is an interface family, not a synonym for Wasmtime, browser WebAssembly or Pyodide.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-076 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** WebAssembly Community Group / WASI contributors. WebAssembly System Interface. Moving repository, retrieved 2026-10-19. [Source](https://github.com/WebAssembly/WASI)

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

WASI is an interface family, not another name for Pyodide.

### Checks, version and read scope

WASI is an interface family, not another name for Pyodide.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-32 — yes.** *Section 2: WebAssembly isolation and explicitly granted host interfaces can limit guest memory and filesystem authority.* LIT-075/LIT-076 support the mechanism with host-function qualifications.
- **GEM-CL-SKILL-33 — no.** *Section 2: Pyodide/WASI runs identically via V8 or Wasmtime and is the only 100% uniform zero-admin sandbox.* Pyodide’s Emscripten environment is not interchangeable with WASI. Host imports and bridges matter; LIT-075–LIT-077 do not establish exclusivity or 100% assurance.

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is WASI is an interface family, not another name for Pyodide.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for WebAssembly System Interface evidence within [[Skills MCP and sandboxing]]. WASI is an interface family, not another name for Pyodide.

### Ours vs theirs

WASI is an interface family, not another name for Pyodide. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? WASI is an interface family, not another name for Pyodide.

Related source identities: [[wasmtimendsecurity|LIT-075]], [[pyodidendcompatibility|LIT-077]].
