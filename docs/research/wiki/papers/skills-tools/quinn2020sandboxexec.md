---
key: quinn2020sandboxexec
aliases: ["LIT-086"]
lit_ids: ["LIT-086"]
status: skimmed
relevance: useful
dmw: ["P-2", "P-4", "P-6", "P-8", "P-10", "CN-8"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: vendor_forum
tags: ["skills-tools"]
---
<!-- meta -->
# How to build a replacement for sandbox-exec?

**Quinn “The Eskimo!” (surname not supplied), Apple Developer Technical Support** · Official publisher material; see fullcitation · 2020

**Full citation:** Quinn “The Eskimo!” (full surname not supplied), Apple Developer Technical Support. Replies in *How to build a replacement for sandbox-exec?*, Apple Developer Forums, **September 2020 and November 2021**, thread subsequently updated; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

Primary evidence: [source 1](https://developer.apple.com/forums/thread/661939)

Stable key: `quinn2020sandboxexec` · LIT aliases: LIT-086 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-086 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-086--sandbox-exec-support-status). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Quinn “The Eskimo!” (full surname not supplied), Apple Developer Technical Support. Replies in *How to build a replacement for sandbox-exec?*, Apple Developer Forums, **September 2020 and November 2021**, thread subsequently updated; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

- **C-SKILL-046 — yes:** The report's recommendation against sandbox-exec as a strategic product foundation has vendor support. No removal date or availability guarantee is established.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Apple staff state that the custom sandbox profile language is not documented for third-party use and connect this to sandbox-exec deprecation. They distinguish the supported entitlement-based App Sandbox. This is primary vendor guidance, though older than the retrieval date. It supports avoiding reliance on an unsupported profile language; it does not prove that sandbox-exec has been removed from current macOS. [Apple forum](https://developer.apple.com/forums/thread/661939)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

Apple staff state that the custom sandbox profile language is not documented for third-party use and connect this to sandbox-exec deprecation. It supports avoiding reliance on an unsupported profile language; it does not prove that sandbox-exec has been removed from current macOS. [Apple forum](https://developer.apple.com/forums/thread/661939)

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-16 · macOS layer — new idea not yet covered in detail.** A signed helper is a documented route but not a ready implementation of the report's pipeline. **Suggestion:** verify inheritance, Deno/CPython packaging and broker IPC on target Macs; avoid promising dynamic per-script entitlements or relying on unsupported sandbox-exec policy APIs. [CN-8](../../../../components/connector.md#cn-8--permissions-and-isolation-on-the-pc), LIT-082 and LIT-086.

## Open questions

Evidence gap: Apple staff state that the custom sandbox profile language is not documented for third-party use and connect this to sandbox-exec deprecation. It supports avoiding reliance on an unsupported profile language; it does not prove that sandbox-exec has been removed from current macOS. [Apple forum](https://developer.apple.com/forums/thread/661939)

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-086 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Quinn “The Eskimo!”, Apple Developer Technical Support. How to build a replacement for sandbox-exec? 2020–2021 replies, retrieved 2026-10-19. [Source](https://developer.apple.com/forums/thread/661939)

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

Custom Seatbelt profile APIs are unsupported/deprecated; no removal date is promised.

### Checks, version and read scope

Custom Seatbelt profile APIs are unsupported/deprecated; no removal date is promised.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-46 — partly.** *Section 2: Apple App Sandbox cannot serve this workload because it only allows static signed entitlements.* LIT-082 documents signed helper inheritance, while LIT-086 warns against custom Seatbelt APIs. Dynamic per-invocation policy is a real design constraint; universal unusability was not shown.

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Custom Seatbelt profile APIs are unsupported/deprecated; no removal date is promised.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for How to build a replacement for sandbox-exec? evidence within [[Skills MCP and sandboxing]]. Custom Seatbelt profile APIs are unsupported/deprecated; no removal date is promised.

### Ours vs theirs

Custom Seatbelt profile APIs are unsupported/deprecated; no removal date is promised. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Custom Seatbelt profile APIs are unsupported/deprecated; no removal date is promised.

Related source identities: [[applendsandbox|LIT-082]].
