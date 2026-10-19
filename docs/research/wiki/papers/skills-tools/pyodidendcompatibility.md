---
key: pyodidendcompatibility
aliases: ["LIT-077"]
lit_ids: ["LIT-077"]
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
# Pyodide Python compatibility

**Pyodide contributors, Mozilla** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Pyodide contributors and Mozilla. *Pyodide Python compatibility*. Official Pyodide documentation, **version 314.0.7** shown by the stable page at retrieval; retrieved 2026-10-19. **Identity verified: yes. Support verdict: partly. Checked: 2026-10-19.**

Primary evidence: [source 1](https://pyodide.org/en/stable/usage/wasm-constraints.html)

Stable key: `pyodidendcompatibility` · LIT aliases: LIT-077 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-077 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-077--pyodide-compatibility-and-host-authority). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **partly**. Audit checked: **2026-10-19**.

**Audit citation:** Pyodide contributors and Mozilla. *Pyodide Python compatibility*. Official Pyodide documentation, **version 314.0.7** shown by the stable page at retrieval; retrieved 2026-10-19. **Identity verified: yes. Support verdict: partly. Checked: 2026-10-19.**

- **C-SKILL-033 — yes:** The report's multiprocessing, threading, ordinary sockets and SSL limitations match the opened page, including removed modules such as `fcntl`, `resource`, `venv`, `msvcrt` and `winreg`.
- **C-SKILL-034 — partly:** Its high-isolation rating supports only the qualified Wasm mechanism claim. Complete DMW isolation depends on the embedding host and imported JavaScript capabilities, which were not tested.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The compatibility page lists missing or nonfunctional OS-related modules, limited SSL, and untested synchronous HTTP behavior under Node. It confirms that Pyodide is not a drop-in desktop CPython replacement. A compatibility list does not prove that the JavaScript host exposes no sensitive functions. Wasm memory isolation and host authority are separate questions. [Pyodide compatibility](https://pyodide.org/en/stable/usage/wasm-constraints.html)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

The compatibility page lists missing or nonfunctional OS-related modules, limited SSL, and untested synchronous HTTP behavior under Node. It confirms that Pyodide is not a drop-in desktop CPython replacement. A compatibility list does not prove that the JavaScript host exposes no sensitive functions.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-13 · Preserve native embedding compatibility — design differs in priority.** The report allows native Python, but the current vector proposal lists JavaScript seed tools and API-compatible embedding routes; Johannes explicitly requests the v1 flow first. **Suggestion:** prioritize a versioned native sentence-transformers adapter with pinned model/checkpoint, preprocessing and runtime evidence; do not make Pyodide/WASI or an API migration a prerequisite. [Intent answers to Q-80](../../../../sources/johannes-intent-2026-10-20.md#answers-to-q-80-condensing-the-v1-workflow-and-q-81-same-day-verbatim), [V-2](../../../../components/vector-search.md#v-2--the-search-code-is-item-tools), [V-4](../../../../components/vector-search.md#v-4--embedding-runs-through-the-connectors-routes), LIT-077 and LIT-083.

## Open questions

Evidence gap: The compatibility page lists missing or nonfunctional OS-related modules, limited SSL, and untested synchronous HTTP behavior under Node. It confirms that Pyodide is not a drop-in desktop CPython replacement. A compatibility list does not prove that the JavaScript host exposes no sensitive functions.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-077 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Pyodide contributors. Pyodide Python compatibility. Stable page showed 314.0.7, retrieved 2026-10-19. [Source](https://pyodide.org/en/stable/usage/wasm-constraints.html)

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Missing/nonfunctional OS modules and Node-specific limits; host authority remains separate.

### Checks, version and read scope

Missing/nonfunctional OS modules and Node-specific limits; host authority remains separate.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-33 — no.** *Section 2: Pyodide/WASI runs identically via V8 or Wasmtime and is the only 100% uniform zero-admin sandbox.* Pyodide’s Emscripten environment is not interchangeable with WASI. Host imports and bridges matter; LIT-075–LIT-077 do not establish exclusivity or 100% assurance.
- **GEM-CL-SKILL-34 — yes.** *Section 2: arbitrary native wheels, subprocess/multiprocessing and ordinary sockets limit Pyodide compatibility.* LIT-077 explicitly documents important gaps. It also describes Node-specific HTTP limitations.

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Missing/nonfunctional OS modules and Node-specific limits; host authority remains separate.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Pyodide Python compatibility evidence within [[Skills MCP and sandboxing]]. Missing/nonfunctional OS modules and Node-specific limits; host authority remains separate.

### Ours vs theirs

Missing/nonfunctional OS modules and Node-specific limits; host authority remains separate. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Missing/nonfunctional OS modules and Node-specific limits; host authority remains separate.

Related source identities: [[wasmtimendsecurity|LIT-075]], [[wasindinterfaces|LIT-076]].
