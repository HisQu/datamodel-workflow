---
key: "gem445-running-scripts-caching-commands"
aliases: ["LIT-445"]
lit_ids: ["LIT-445"]
status: "skimmed"
read: "Script locking/reproducibility; https://docs.astral.sh/uv/concepts/cache/ ; https://docs.astral.sh/uv/reference/cli/ . All opened; reference flag definitions were checked."
evidence_scope: "Script locking/reproducibility; https://docs.astral.sh/uv/concepts/cache/ ; https://docs.astral.sh/uv/reference/cli/ . All opened; reference flag definitions were checked.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["agents"]
---
<!-- meta -->
# Running scripts; Caching; Commands

**Astral and uv contributors** | uv documentation, undated living pages | year not recorded

**Full citation:** Astral and uv contributors. *Running scripts; Caching; Commands*. uv documentation, undated living pages; retrieved 2026-10-19; no binary version pinned. **Identity: verified. Source support: partly. Checked: 2026-10-19.** [Working evidence URL](https://docs.astral.sh/uv/guides/scripts/).

No local open-access PDF recorded; this may be a document or software source. | https://docs.astral.sh/uv/guides/scripts/ | https://docs.astral.sh/uv/concepts/cache/ | https://docs.astral.sh/uv/reference/cli/

Key: `gem445-running-scripts-caching-commands` | Area: `agents` | Type: `document`

LIT IDs: LIT-445

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The guide confirms adjacent script lockfiles and exclude-newer. Cache docs describe concurrent access, file locks and a same-filesystem linking requirement, with copy fallback. Offline uses available cache data; it does not manufacture missing interpreters or wheels. This supports controls, not identical outputs or zero disk cost.",
  "claims": "- **GEM-CL-SKILL-61 — yes.** *Section 3: uv lock --script creates an adjacent lockfile and tool.uv.exclude-newer accepts a cutoff timestamp.* LIT-445 verifies the commands and extension. LIT-433 is a user example, not their normative definition.\n- **GEM-CL-SKILL-62 — partly.** *Section 3: a script lockfile guarantees all platform wheels, hashes and offline execution.* LIT-445 supports locked resolution and offline controls. Required artifacts/interpreters must exist locally; a lockfile does not guarantee wheels for every platform or prevent all build/runtime effects.\n- **GEM-CL-SKILL-74 — no.** *Section 5: uv hardlinks/reflinks make all shared packages consume zero extra disk blocks.* LIT-445 documents same-filesystem dependence and copy fallback. Metadata, changed files and new wheels still consume space; reflink availability is filesystem-dependent.",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Script locking/reproducibility; https://docs.astral.sh/uv/concepts/cache/ ; https://docs.astral.sh/uv/reference/cli/ . All opened; reference flag definitions were checked.",
  "evidence_scope": "Script locking/reproducibility; https://docs.astral.sh/uv/concepts/cache/ ; https://docs.astral.sh/uv/reference/cli/ . All opened; reference flag definitions were checked.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-445 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Astral and uv contributors. *Running scripts; Caching; Commands*. uv documentation, undated living pages; retrieved 2026-10-19; no binary version pinned. **Identity: verified. Source support: partly. Checked: 2026-10-19.** [Working evidence URL](https://docs.astral.sh/uv/guides/scripts/).

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The guide confirms adjacent script lockfiles and exclude-newer. Cache docs describe concurrent access, file locks and a same-filesystem linking requirement, with copy fallback. Offline uses available cache data; it does not manufacture missing interpreters or wheels. This supports controls, not identical outputs or zero disk cost.

### Checks, version and read scope

Script locking/reproducibility; https://docs.astral.sh/uv/concepts/cache/ ; https://docs.astral.sh/uv/reference/cli/ . All opened; reference flag definitions were checked.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-61 — yes.** *Section 3: uv lock --script creates an adjacent lockfile and tool.uv.exclude-newer accepts a cutoff timestamp.* LIT-445 verifies the commands and extension. LIT-433 is a user example, not their normative definition.
- **GEM-CL-SKILL-62 — partly.** *Section 3: a script lockfile guarantees all platform wheels, hashes and offline execution.* LIT-445 supports locked resolution and offline controls. Required artifacts/interpreters must exist locally; a lockfile does not guarantee wheels for every platform or prevent all build/runtime effects.
- **GEM-CL-SKILL-74 — no.** *Section 5: uv hardlinks/reflinks make all shared packages consume zero extra disk blocks.* LIT-445 documents same-filesystem dependence and copy fallback. Metadata, changed files and new wheels still consume space; reflink availability is filesystem-dependent.

### Numbers and setup limits

This supports controls, not identical outputs or zero disk cost.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Running scripts; Caching; Commands evidence within [[Skills MCP and sandboxing]]. The guide confirms adjacent script lockfiles and exclude-newer.

### Ours vs theirs

Offline uses available cache data; it does not manufacture missing interpreters or wheels. This supports controls, not identical outputs or zero disk cost. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Offline uses available cache data; it does not manufacture missing interpreters or wheels. This supports controls, not identical outputs or zero disk cost.

Related source identities: [[gem433-in-praise-of-pep-723-user-feedback-discussions-on-python-org|LIT-433]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
