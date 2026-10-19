---
key: "gem440-homebrew-7-0-0-security-and-linux-sandbox-changes"
aliases: ["LIT-440"]
lit_ids: ["LIT-440"]
status: "skimmed"
read: "Security release sections; https://github.com/Homebrew/brew/pull/23255 ; https://github.com/Homebrew/brew/security/advisories/GHSA-5263-whxq-77hp . All three opened."
evidence_scope: "Security release sections; https://github.com/Homebrew/brew/pull/23255 ; https://github.com/Homebrew/brew/security/advisories/GHSA-5263-whxq-77hp . All three opened.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["agents"]
---
<!-- meta -->
# Homebrew 7.0.0 security and Linux sandbox changes

**Homebrew maintainers; Linux PR by Mike McQuaid** | Homebrew, 13 September 2026 | 2026

**Full citation:** Homebrew maintainers; Linux PR by Mike McQuaid. *Homebrew 7.0.0 security and Linux sandbox changes*. Homebrew, 13 September 2026; Linux Landlock PR merged 23 July 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** [Working evidence URL](https://brew.sh/2026/09/13/homebrew-7.0.0/).

No local open-access PDF recorded; this may be a document or software source. | https://brew.sh/2026/09/13/homebrew-7.0.0/ | https://github.com/Homebrew/brew/pull/23255 | https://github.com/Homebrew/brew/security/advisories/GHSA-5263-whxq-77hp

Key: `gem440-homebrew-7-0-0-security-and-linux-sandbox-changes` | Area: `agents` | Type: `document`

LIT IDs: LIT-440

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The release documents IPC escape fixes and an ongoing fetch/install migration. The Landlock PR shows a real July migration for CI compatibility. These are real releases, not future inventions, but the text explicitly does not promise safe execution of arbitrary untrusted packages.",
  "claims": "- **GEM-CL-SKILL-47 — yes.** *Section 2: broad loopback/Mach/Unix-socket permissions create host-service escape surfaces.* Homebrew’s original advisory/release LIT-440 verifies a concrete LaunchServices handoff escape and IPC restrictions.\n- **GEM-CL-SKILL-70 — partly.** *Section 4: split networked dependency fetch from offline verification and reject source builds.* LIT-440 supports the pattern but describes ongoing migration. Binary-only wheels reduce install-time build execution, not malicious wheel or runtime behavior. The report gives no verified download command.",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Security release sections; https://github.com/Homebrew/brew/pull/23255 ; https://github.com/Homebrew/brew/security/advisories/GHSA-5263-whxq-77hp . All three opened.",
  "evidence_scope": "Security release sections; https://github.com/Homebrew/brew/pull/23255 ; https://github.com/Homebrew/brew/security/advisories/GHSA-5263-whxq-77hp . All three opened.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-440 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Homebrew maintainers; Linux PR by Mike McQuaid. *Homebrew 7.0.0 security and Linux sandbox changes*. Homebrew, 13 September 2026; Linux Landlock PR merged 23 July 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** [Working evidence URL](https://brew.sh/2026/09/13/homebrew-7.0.0/).

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The release documents IPC escape fixes and an ongoing fetch/install migration. The Landlock PR shows a real July migration for CI compatibility. These are real releases, not future inventions, but the text explicitly does not promise safe execution of arbitrary untrusted packages.

### Checks, version and read scope

Security release sections; https://github.com/Homebrew/brew/pull/23255 ; https://github.com/Homebrew/brew/security/advisories/GHSA-5263-whxq-77hp . All three opened.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-47 — yes.** *Section 2: broad loopback/Mach/Unix-socket permissions create host-service escape surfaces.* Homebrew’s original advisory/release LIT-440 verifies a concrete LaunchServices handoff escape and IPC restrictions.
- **GEM-CL-SKILL-70 — partly.** *Section 4: split networked dependency fetch from offline verification and reject source builds.* LIT-440 supports the pattern but describes ongoing migration. Binary-only wheels reduce install-time build execution, not malicious wheel or runtime behavior. The report gives no verified download command.

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Security release sections; https://github.com/Homebrew/brew/pull/23255 ; https://github.com/Homebrew/brew/security/advisories/GHSA-5263-whxq-77hp . All three opened.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Homebrew 7.0.0 security and Linux sandbox changes evidence within [[Skills MCP and sandboxing]]. The release documents IPC escape fixes and an ongoing fetch/install migration.

### Ours vs theirs

These are real releases, not future inventions, but the text explicitly does not promise safe execution of arbitrary untrusted packages. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? These are real releases, not future inventions, but the text explicitly does not promise safe execution of arbitrary untrusted packages.


[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
