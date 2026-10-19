---
key: "gem638-current-opencode-mini-and-accounting-source"
aliases: ["LIT-638"]
lit_ids: ["LIT-638"]
status: "skimmed"
read: "Pinned MiniCommandInput, handler, Session.Info schema and main CLI flags."
evidence_scope: "Pinned MiniCommandInput, handler, Session.Info schema and main CLI flags.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "mixed_source_cluster"
tags: ["runtime"]
---
<!-- meta -->
# mini.ts; mini command handler; session schema; CLI

**OpenCode contributors** | Official anomalyco/opencode source at ba06ff9e0bf2dcefbbbc3a1d6094f3572d77c84e, 2026-10-19 | year not recorded

**Full citation:** OpenCode contributors. mini.ts; mini command handler; session schema; CLI. Official anomalyco/opencode source at ba06ff9e0bf2dcefbbbc3a1d6094f3572d77c84e, 2026-10-19; current CLI documentation retrieved 2026-10-19.

No local open-access PDF recorded; this may be a document or software source. | https://raw.githubusercontent.com/anomalyco/opencode/ba06ff9e0bf2dcefbbbc3a1d6094f3572d77c84e/packages/cli/src/mini.ts | https://raw.githubusercontent.com/anomalyco/opencode/ba06ff9e0bf2dcefbbbc3a1d6094f3572d77c84e/packages/cli/src/commands/handlers/mini.ts | https://raw.githubusercontent.com/anomalyco/opencode/ba06ff9e0bf2dcefbbbc3a1d6094f3572d77c84e/packages/schema/src/session.ts | https://opencode.ai/docs/cli/

Key: `gem638-current-opencode-mini-and-accounting-source` | Area: `runtime` | Type: `mixed_source_cluster`

LIT IDs: LIT-638

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The mini input explicitly carries replay and replayLimit. Current session schema exposes cost and token usage. CLI docs verify continue and fork. This corroborates interface support while keeping mini controls separate from generic TUI flags.",
  "claims": "| GEM-CL-SESSION-13 | Current OpenCode stores local session state and reports cost plus input/output/reasoning/cache accounting. | LIT-592/638 support storage/accounting; exact SQL-column schema and all platforms' paths were not established as universal. | partly |\n| GEM-CL-SESSION-14 | OpenCode offers continue/fork, generic TUI replay flags, hidden agents, and automatic pruning unless disabled. | LIT-130/638 support continue/fork and mini replay inputs. Mini is narrower than generic TUI; prune currently defaults false. | partly |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Pinned MiniCommandInput, handler, Session.Info schema and main CLI flags.",
  "evidence_scope": "Pinned MiniCommandInput, handler, Session.Info schema and main CLI flags.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-638 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** OpenCode contributors. mini.ts; mini command handler; session schema; CLI. Official anomalyco/opencode source at ba06ff9e0bf2dcefbbbc3a1d6094f3572d77c84e, 2026-10-19; current CLI documentation retrieved 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The mini input explicitly carries replay and replayLimit. Current session schema exposes cost and token usage. CLI docs verify continue and fork. This corroborates interface support while keeping mini controls separate from generic TUI flags.

### Checks, version and read scope

Pinned MiniCommandInput, handler, Session.Info schema and main CLI flags.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-13 | Current OpenCode stores local session state and reports cost plus input/output/reasoning/cache accounting. | LIT-592/638 support storage/accounting; exact SQL-column schema and all platforms' paths were not established as universal. | partly |
| GEM-CL-SESSION-14 | OpenCode offers continue/fork, generic TUI replay flags, hidden agents, and automatic pruning unless disabled. | LIT-130/638 support continue/fork and mini replay inputs. Mini is narrower than generic TUI; prune currently defaults false. | partly |

### Numbers and setup limits

Current session schema exposes cost and token usage.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for mini.ts; mini command handler; session schema; CLI evidence within [[Sessions caching and compaction]]. The mini input explicitly carries replay and replayLimit.

### Ours vs theirs

The mini input explicitly carries replay and replayLimit. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? The mini input explicitly carries replay and replayLimit.

Related source identities: [[opencodendcontext|LIT-130]], [[gem592-opencode-persistence-commentary|LIT-592]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
