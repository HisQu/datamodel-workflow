---
key: "gem389-github-anthropics-sandbox-runtime"
aliases: ["LIT-389"]
lit_ids: ["LIT-389"]
status: "skimmed"
read: "README platform requirements, Windows alpha, TLS termination, Unix socket restrictions and known limitations."
evidence_scope: "README platform requirements, Windows alpha, TLS termination, Unix socket restrictions and known limitations.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["agents"]
---
<!-- meta -->
# GitHub - anthropics/sandbox-runtime

**Anthropic and sandbox-runtime contributors** | GitHub, undated moving repository | year not recorded

**Full citation:** Anthropic and sandbox-runtime contributors. *GitHub - anthropics/sandbox-runtime*. GitHub, undated moving repository; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://github.com/anthropics/sandbox-runtime>. Citation **11**.

No local open-access PDF recorded; this may be a document or software source. | https://github.com/anthropics/sandbox-runtime

Key: `gem389-github-anthropics-sandbox-runtime` | Area: `agents` | Type: `document`

LIT IDs: LIT-389

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The implementation documents macOS Seatbelt, Linux bubblewrap plus proxy bridging and seccomp, and alpha Windows support with elevated one-time setup. Its current helper uses nested isolation and has explicit inherited-FD limits. None of this proves the report’s sample profiles enforce all declared limits.",
  "claims": "- **GEM-CL-SKILL-38 — partly.** *Section 2: seccomp AF_UNIX blocking prevents all host IPC escapes.* LIT-389 documents socket-creation blocking, nested helper isolation and io_uring handling, but explicitly excludes inherited or passed socket descriptors. Mach and other IPC need separate policy.\n- **GEM-CL-SKILL-40 — partly.** *Section 2: bubblewrap requires bwrap, socat and ripgrep.* Those are SRT Linux integration dependencies (LIT-389), not intrinsic dependencies of every bubblewrap use (LIT-078).\n- **GEM-CL-SKILL-43 — partly.** *Section 2: weaker nested mode exposes host /proc and is the required solution to every unprivileged-container failure.* LIT-389/LIT-392 describe a weaker container accommodation. Visible processes belong to the outer namespace; it is neither a universal fix nor necessarily the physical host.\n- **GEM-CL-SKILL-44 — yes.** *Section 2: generated Seatbelt profiles can restrict file, process, IPC and network operations with inherited policy.* LIT-389/LIT-405/LIT-422 support the implementation mechanism. The latter is private reverse engineering, not Apple documentation.\n- **GEM-CL-SKILL-50 — yes.** *Section 2: Codex’s stronger Windows firewall boundary uses dedicated principals and elevated setup.* LIT-439 supports why synthetic restricted SIDs were insufficient for its firewall matching; LIT-389 documents current SRT alpha setup.\n- **GEM-CL-SKILL-56 — partly.** *Section 2: domain/port proxies cannot inspect encrypted payloads without TLS termination and do not stop exfiltration to allowed services.* LIT-389 documents optional TLS termination and limits. Whether domain-fronting works depends on routing/TLS policy; it is not established for every allowlisted domain.",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "README platform requirements, Windows alpha, TLS termination, Unix socket restrictions and known limitations.",
  "evidence_scope": "README platform requirements, Windows alpha, TLS termination, Unix socket restrictions and known limitations.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-389 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Anthropic and sandbox-runtime contributors. *GitHub - anthropics/sandbox-runtime*. GitHub, undated moving repository; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://github.com/anthropics/sandbox-runtime>. Citation **11**.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The implementation documents macOS Seatbelt, Linux bubblewrap plus proxy bridging and seccomp, and alpha Windows support with elevated one-time setup. Its current helper uses nested isolation and has explicit inherited-FD limits. None of this proves the report’s sample profiles enforce all declared limits.

### Checks, version and read scope

README platform requirements, Windows alpha, TLS termination, Unix socket restrictions and known limitations.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-38 — partly.** *Section 2: seccomp AF_UNIX blocking prevents all host IPC escapes.* LIT-389 documents socket-creation blocking, nested helper isolation and io_uring handling, but explicitly excludes inherited or passed socket descriptors. Mach and other IPC need separate policy.
- **GEM-CL-SKILL-40 — partly.** *Section 2: bubblewrap requires bwrap, socat and ripgrep.* Those are SRT Linux integration dependencies (LIT-389), not intrinsic dependencies of every bubblewrap use (LIT-078).
- **GEM-CL-SKILL-43 — partly.** *Section 2: weaker nested mode exposes host /proc and is the required solution to every unprivileged-container failure.* LIT-389/LIT-392 describe a weaker container accommodation. Visible processes belong to the outer namespace; it is neither a universal fix nor necessarily the physical host.
- **GEM-CL-SKILL-44 — yes.** *Section 2: generated Seatbelt profiles can restrict file, process, IPC and network operations with inherited policy.* LIT-389/LIT-405/LIT-422 support the implementation mechanism. The latter is private reverse engineering, not Apple documentation.
- **GEM-CL-SKILL-50 — yes.** *Section 2: Codex’s stronger Windows firewall boundary uses dedicated principals and elevated setup.* LIT-439 supports why synthetic restricted SIDs were insufficient for its firewall matching; LIT-389 documents current SRT alpha setup.
- **GEM-CL-SKILL-56 — partly.** *Section 2: domain/port proxies cannot inspect encrypted payloads without TLS termination and do not stop exfiltration to allowed services.* LIT-389 documents optional TLS termination and limits. Whether domain-fronting works depends on routing/TLS policy; it is not established for every allowlisted domain.

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is README platform requirements, Windows alpha, TLS termination, Unix socket restrictions and known limitations.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for GitHub - anthropics/sandbox-runtime evidence within [[Skills MCP and sandboxing]]. The implementation documents macOS Seatbelt, Linux bubblewrap plus proxy bridging and seccomp, and alpha Windows support with elevated one-time setup.

### Ours vs theirs

Its current helper uses nested isolation and has explicit inherited-FD limits. None of this proves the report’s sample profiles enforce all declared limits. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Its current helper uses nested isolation and has explicit inherited-FD limits. None of this proves the report’s sample profiles enforce all declared limits.

Related source identities: [[bubblewrapndisolation|LIT-078]], [[gem392-sandboxing-ai-agents-on-upsun|LIT-392]], [[gem405-macos-seatbelt-nono-docs|LIT-405]], [[gem422-apple-sandbox-guide-v1-0-reverse-engineering|LIT-422]], [[gem439-building-a-safe-effective-sandbox-to-enable-codex-on-windows|LIT-439]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
