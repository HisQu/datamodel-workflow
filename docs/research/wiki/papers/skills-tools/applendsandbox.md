---
key: applendsandbox
aliases: ["LIT-082"]
lit_ids: ["LIT-082"]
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
# App Sandbox / App Sandbox Entitlement / Embedding a command-line tool in a sandboxed app

**Apple Inc** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Apple Inc. *App Sandbox*, *App Sandbox Entitlement* and *Embedding a command-line tool in a sandboxed app*. Apple Developer Documentation, undated living documentation; retrieved 2026-10-19. **Identity verified: yes. Support verdict: partly. Checked: 2026-10-19.**

Primary evidence: [source 1](https://developer.apple.com/documentation/security/app-sandbox) · [source 2](https://developer.apple.com/tutorials/data/documentation/security/app-sandbox.json) · [source 3](https://developer.apple.com/documentation/bundleresources/entitlements/com.apple.security.app-sandbox) · [source 4](https://developer.apple.com/tutorials/data/documentation/bundleresources/entitlements/com.apple.security.app-sandbox.json) · [source 5](https://developer.apple.com/documentation/xcode/embedding-a-helper-tool-in-a-sandboxed-app) · [source 6](https://developer.apple.com/tutorials/data/documentation/xcode/embedding-a-helper-tool-in-a-sandboxed-app.json)

Stable key: `applendsandbox` · LIT aliases: LIT-082 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-082 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-082--apple-app-sandbox-and-signed-helper-cluster). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **partly**. Audit checked: **2026-10-19**.

**Audit citation:** Apple Inc. *App Sandbox*, *App Sandbox Entitlement* and *Embedding a command-line tool in a sandboxed app*. Apple Developer Documentation, undated living documentation; retrieved 2026-10-19. **Identity verified: yes. Support verdict: partly. Checked: 2026-10-19.**

- **C-SKILL-041 — yes:** Entitlement-based sandboxing and a signed embedded-helper route are documented.
- **C-SKILL-042 — partly:** The exact proposed Connector → sandbox helper → Deno/Python arrangement is plausible but untested. Signing alone neither assigns least privilege nor supplies per-script dynamic entitlements.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Apple documents resource restrictions through entitlements. Its helper guide describes signed embedded command-line tools, including tools built outside Xcode, and sandbox inheritance. It says the process also applies to independent Developer ID distribution. This supports a helper as an implementation direction. It does not validate arbitrary CPython/native-wheel execution or a fresh per-run policy for DMW. The HTML pages required JavaScript; Apple's JSON content was opened and read instead. [App Sandbox data](https://developer.apple.com/tutorials/data/documentation/security/app-sandbox.json), [Helper data](https://developer.apple.com/tutorials/data/documentation/xcode/embedding-a-helper-tool-in-a-sandboxed-app.json)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

It does not validate arbitrary CPython/native-wheel execution or a fresh per-run policy for DMW.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-16 · macOS layer — new idea not yet covered in detail.** A signed helper is a documented route but not a ready implementation of the report's pipeline. **Suggestion:** verify inheritance, Deno/CPython packaging and broker IPC on target Macs; avoid promising dynamic per-script entitlements or relying on unsupported sandbox-exec policy APIs. [CN-8](../../../../components/connector.md#cn-8--permissions-and-isolation-on-the-pc), LIT-082 and LIT-086.

## Open questions

Evidence gap: It does not validate arbitrary CPython/native-wheel execution or a fresh per-run policy for DMW.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-082 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Apple. App Sandbox. Living official JSON documentation, retrieved 2026-10-19. [Source](https://developer.apple.com/tutorials/data/documentation/security/app-sandbox.json)

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Supported entitlement-based boundary; the prior record also covers signed-helper inheritance. No new arbitrary-CPython experiment.

### Checks, version and read scope

Supported entitlement-based boundary; the prior record also covers signed-helper inheritance. No new arbitrary-CPython experiment.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-46 — partly.** *Section 2: Apple App Sandbox cannot serve this workload because it only allows static signed entitlements.* LIT-082 documents signed helper inheritance, while LIT-086 warns against custom Seatbelt APIs. Dynamic per-invocation policy is a real design constraint; universal unusability was not shown.

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Supported entitlement-based boundary; the prior record also covers signed-helper inheritance. No new arbitrary-CPython experiment.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for App Sandbox / App Sandbox Entitlement / Embedding a command-line tool in a sandboxed app evidence within [[Skills MCP and sandboxing]]. Supported entitlement-based boundary; the prior record also covers signed-helper inheritance.

### Ours vs theirs

No new arbitrary-CPython experiment. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? No new arbitrary-CPython experiment.

Related source identities: [[quinn2020sandboxexec|LIT-086]].
