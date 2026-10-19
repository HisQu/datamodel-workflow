---
key: "gem428-bwrap-man-linux-command-library"
aliases: ["LIT-428"]
lit_ids: ["LIT-428"]
status: "skimmed"
read: "Synopsis, parameters and caveats; upstream README/release checked independently."
evidence_scope: "Synopsis, parameters and caveats; upstream README/release checked independently.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["security"]
---
<!-- meta -->
# bwrap man - Linux Command Library

**Linux Command Library contributors** | Linux Command Library, undated living manual summary | year not recorded

**Full citation:** Linux Command Library contributors. *bwrap man - Linux Command Library*. Linux Command Library, undated living manual summary; retrieved 2026-10-19. **Identity: verified. Source support: yes. Checked: 2026-10-19.** Working evidence URL: <https://linuxcommandlibrary.com/man/bwrap>. Citation **52**.

No local open-access PDF recorded; this may be a document or software source. | https://linuxcommandlibrary.com/man/bwrap

Key: `gem428-bwrap-man-linux-command-library` | Area: `security` | Type: `document`

LIT IDs: LIT-428

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The manual summary describes read-only binds, namespaces, process lifetime flags and optional seccomp. It supports the existence and general meanings of bwrap options. A safe executable policy still needs the upstream implementation and actual deployment tests.",
  "claims": "- **GEM-CL-SKILL-36 — yes.** *Section 2: bubblewrap supplies namespaces, bind mounts and caller-selected seccomp, without a daemon.* LIT-078/LIT-428 document these building blocks and warn that the caller defines the policy.",
  "support": "yes",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Synopsis, parameters and caveats; upstream README/release checked independently.",
  "evidence_scope": "Synopsis, parameters and caveats; upstream README/release checked independently.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-428 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Linux Command Library contributors. *bwrap man - Linux Command Library*. Linux Command Library, undated living manual summary; retrieved 2026-10-19. **Identity: verified. Source support: yes. Checked: 2026-10-19.** Working evidence URL: <https://linuxcommandlibrary.com/man/bwrap>. Citation **52**.

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

The manual summary describes read-only binds, namespaces, process lifetime flags and optional seccomp. It supports the existence and general meanings of bwrap options. A safe executable policy still needs the upstream implementation and actual deployment tests.

### Checks, version and read scope

Synopsis, parameters and caveats; upstream README/release checked independently.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-36 — yes.** *Section 2: bubblewrap supplies namespaces, bind mounts and caller-selected seccomp, without a daemon.* LIT-078/LIT-428 document these building blocks and warn that the caller defines the policy.

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Synopsis, parameters and caveats; upstream README/release checked independently.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for bwrap man - Linux Command Library evidence within [[Skills MCP and sandboxing]]. The manual summary describes read-only binds, namespaces, process lifetime flags and optional seccomp.

### Ours vs theirs

The manual summary describes read-only binds, namespaces, process lifetime flags and optional seccomp. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? The manual summary describes read-only binds, namespaces, process lifetime flags and optional seccomp.

Related source identities: [[bubblewrapndisolation|LIT-078]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
