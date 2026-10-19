---
key: "gem542-thinking-controls-manual-budgets-and-migration"
aliases: ["LIT-542"]
lit_ids: ["LIT-542"]
status: "skimmed"
read: "** Thinking overview; Budget rules; migration sampling section; context editing strategies and beta requirements."
evidence_scope: "** Thinking overview; Budget rules; migration sampling section; context editing strategies and beta requirements.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# Thinking controls, manual budgets and migration

**Anthropic** | platform.claude.com | year not recorded

**Full citation:** Anthropic. *Thinking controls, manual budgets and migration*. Publisher/platform: platform.claude.com. Undated living Claude Platform documentation. Retrieved/checked 2026-10-19.

No local open-access PDF recorded; this may be a document or software source. | https://platform.claude.com/docs/en/build-with-claude/thinking | https://platform.claude.com/docs/en/build-with-claude/extended-thinking | https://platform.claude.com/docs/en/models/sonnet-5-5/migration-guide | https://platform.claude.com/docs/en/build-with-claude/context-editing

Key: `gem542-thinking-controls-manual-budgets-and-migration` | Area: `providers` | Type: `document`

LIT IDs: LIT-542

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "Thinking controls differ by model generation and operation. The manual budget rule has an interleaved-thinking exception. The migration guide says earlier models accept sampling parameters while newer models reject non-default settings. Context editing has beta-header and strategy rules. Converting abstract effort to proportional budgets or automatically clearing history is policy, not mandated normalization.",
  "claims": "| GEM-CL-CAP-09 | All Claude 4+ models universally prohibit temperature with top_p. | no | LIT-485, LIT-541, LIT-542. Primary docs describe generation- and thinking-specific rules; the report generalizes a subset into a family-wide rule. |\n| GEM-CL-CAP-67 | Anthropic effort, manual budgets and context clearing normalize transparently. | partly | LIT-094, LIT-542, LIT-538. Controls exist. Manual-budget exceptions, generation differences and context-editing beta/config rules defeat automatic proportional equivalence. |\n| GEM-CL-CAP-70 | Automatic XML thought/tool extraction and history clearing are safe transparent adaptations. | not verifiable | LIT-487, LIT-539, LIT-542. These require versioned parser rules, limits and tool authorization. No DMW implementation/security test was supplied. |\n| GEM-CL-CAP-78 | Thinking chunks should be persisted as a step artifact by default. | not verifiable | LIT-516, LIT-545, LIT-542. This is policy advice without demonstrated DMW need; CN-5 currently drops thought chunks. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "** Thinking overview; Budget rules; migration sampling section; context editing strategies and beta requirements.",
  "evidence_scope": "** Thinking overview; Budget rules; migration sampling section; context editing strategies and beta requirements.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-542 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Anthropic. *Thinking controls, manual budgets and migration*. Publisher/platform: platform.claude.com. Undated living Claude Platform documentation. Retrieved/checked 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Thinking controls differ by model generation and operation. The manual budget rule has an interleaved-thinking exception. The migration guide says earlier models accept sampling parameters while newer models reject non-default settings. Context editing has beta-header and strategy rules. Converting abstract effort to proportional budgets or automatically clearing history is policy, not mandated normalization.

### Checks, version and read scope

** Thinking overview; Budget rules; migration sampling section; context editing strategies and beta requirements.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-09 | All Claude 4+ models universally prohibit temperature with top_p. | no | LIT-485, LIT-541, LIT-542. Primary docs describe generation- and thinking-specific rules; the report generalizes a subset into a family-wide rule. |
| GEM-CL-CAP-67 | Anthropic effort, manual budgets and context clearing normalize transparently. | partly | LIT-094, LIT-542, LIT-538. Controls exist. Manual-budget exceptions, generation differences and context-editing beta/config rules defeat automatic proportional equivalence. |
| GEM-CL-CAP-70 | Automatic XML thought/tool extraction and history clearing are safe transparent adaptations. | not verifiable | LIT-487, LIT-539, LIT-542. These require versioned parser rules, limits and tool authorization. No DMW implementation/security test was supplied. |
| GEM-CL-CAP-78 | Thinking chunks should be persisted as a step artifact by default. | not verifiable | LIT-516, LIT-545, LIT-542. This is policy advice without demonstrated DMW need; CN-5 currently drops thought chunks. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is ** Thinking overview; Budget rules; migration sampling section; context editing strategies and beta requirements.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Thinking controls, manual budgets and migration evidence within [[Provider capabilities]]. Thinking controls differ by model generation and operation.

### Ours vs theirs

Converting abstract effort to proportional budgets or automatically clearing history is policy, not mandated normalization. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Converting abstract effort to proportional budgets or automatically clearing history is policy, not mandated normalization.

Related source identities: [[anthropicndmodels|LIT-094]], [[gem485-claude-3-haiku-20240307-just-started-returning-errors-here-s-what|LIT-485]], [[gem487-vllm-quirks-netclaw|LIT-487]], [[gem516-github-agentclientprotocol-agent-client-protocol-a-protocol-for-c|LIT-516]], [[gem538-llm-provider-configuration-tinymce-documentation|LIT-538]], [[gem539-vllm-serving-and-parser-contracts|LIT-539]], [[gem541-model-deprecations|LIT-541]], [[gem545-gemini-thinking|LIT-545]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
