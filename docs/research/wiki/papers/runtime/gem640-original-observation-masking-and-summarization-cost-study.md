---
key: "gem640-original-observation-masking-and-summarization-cost-study"
aliases: ["LIT-640"]
lit_ids: ["LIT-640"]
status: "skimmed"
read: "exact v3 §§3–5, Table 2 and §6 limitations. This independently resolves the statistic; it does not prove that every link in the secondary article originally intended this revision."
evidence_scope: "exact v3 §§3–5, Table 2 and §6 limitations. This independently resolves the statistic; it does not prove that every link in the secondary article originally intended this revision.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "paper"
tags: ["runtime"]
---
<!-- meta -->
# The Complexity Trap: Simple Observation Masking Is as Efficient as LLM Summarization for Agent Context Management

**Tobias Lindenbauer, Igor Slinko, Ludwig Felder, Egor Bogomolov, Yaroslav Zharov** | arXiv preprint | 2025

**Full citation:** Tobias Lindenbauer, Igor Slinko, Ludwig Felder, Egor Bogomolov and Yaroslav Zharov. The Complexity Trap: Simple Observation Masking Is as Efficient as LLM Summarization for Agent Context Management. arXiv:2508.21433v3, revised 2025-10-27; first submitted 2025-08-29. Version identifies itself as the DL4C 2025 workshop camera-ready paper. No separate proceedings record verified.

No local open-access PDF recorded; this may be a document or software source. | https://arxiv.org/abs/2508.21433 | https://arxiv.org/html/2508.21433v3

Key: `gem640-original-observation-masking-and-summarization-cost-study` | Area: `runtime` | Type: `paper`

LIT IDs: LIT-640

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2025-10-27",
  "identity_verified": true,
  "summary": "The study compares masking and summaries in software agents. Summary generation reaches 7.2% of instance cost in one configuration. Its findings are workload-bound and do not establish DMW overhead ceilings. Its hybrid also passes unmasked context to the summarizer, unlike the report's universal pre-clearing prescription.",
  "claims": "| GEM-CL-SESSION-87 | Summary API calls exceeded 7% of instance cost when left unconstrained. | LIT-640 Table 2 reaches 7.2% in one tested configuration; the added causal claim about missing constraints and a general ceiling is not established. | partly |",
  "support": "yes",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "exact v3 §§3–5, Table 2 and §6 limitations. This independently resolves the statistic; it does not prove that every link in the secondary article originally intended this revision.",
  "evidence_scope": "exact v3 §§3–5, Table 2 and §6 limitations. This independently resolves the statistic; it does not prove that every link in the secondary article originally intended this revision.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-640 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Tobias Lindenbauer, Igor Slinko, Ludwig Felder, Egor Bogomolov and Yaroslav Zharov. The Complexity Trap: Simple Observation Masking Is as Efficient as LLM Summarization for Agent Context Management. arXiv:2508.21433v3, revised 2025-10-27; first submitted 2025-08-29. Version identifies itself as the DL4C 2025 workshop camera-ready paper. No separate proceedings record verified.

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

The study compares masking and summaries in software agents. Summary generation reaches 7.2% of instance cost in one configuration. Its findings are workload-bound and do not establish DMW overhead ceilings. Its hybrid also passes unmasked context to the summarizer, unlike the report's universal pre-clearing prescription.

### Checks, version and read scope

exact v3 §§3–5, Table 2 and §6 limitations. This independently resolves the statistic; it does not prove that every link in the secondary article originally intended this revision.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-87 | Summary API calls exceeded 7% of instance cost when left unconstrained. | LIT-640 Table 2 reaches 7.2% in one tested configuration; the added causal claim about missing constraints and a general ceiling is not established. | partly |

### Numbers and setup limits

Summary generation reaches 7.2% of instance cost in one configuration. Its findings are workload-bound and do not establish DMW overhead ceilings.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for The Complexity Trap: Simple Observation Masking Is as Efficient as LLM Summarization for Agent Context Management evidence within [[Sessions caching and compaction]]. Summary generation reaches 7.2% of instance cost in one configuration. Its findings are workload-bound and do not establish DMW overhead ceilings.

### Ours vs theirs

Its findings are workload-bound and do not establish DMW overhead ceilings. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Its findings are workload-bound and do not establish DMW overhead ceilings.

Related source identities: [[gem583-context-engineering-production-advice|LIT-583]], [[gem586-morph-deletion-compaction-guide|LIT-586]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
