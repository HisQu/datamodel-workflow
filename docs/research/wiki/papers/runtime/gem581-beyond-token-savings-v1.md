---
key: "gem581-beyond-token-savings-v1"
aliases: ["LIT-581"]
lit_ids: ["LIT-581"]
status: "skimmed"
read: "Full HTML: §§2–4, Appendix A.2 and A.5.2; abstract metadata. alphaXiv is a mirror, not a second experiment."
evidence_scope: "Full HTML: §§2–4, Appendix A.2 and A.5.2; abstract metadata. alphaXiv is a mirror, not a second experiment.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "paper"
tags: ["runtime"]
---
<!-- meta -->
# Beyond Token Savings: A Systematic Study of Context Compression in LLM Agents

**Ritul Satish, Prasoon Sinha, Akiho Kawada, Neeraja J. Yadwadkar** | arXiv preprint | 2026

**Full citation:** Ritul Satish, Prasoon Sinha, Akiho Kawada, Neeraja J. Yadwadkar. Beyond Token Savings: A Systematic Study of Context Compression in LLM Agents. arXiv:2609.32961v1, 2026-09-26. Preprint; no peer-reviewed venue established.

No local open-access PDF recorded; this may be a document or software source. | https://arxiv.org/html/2609.32961v1 | https://arxiv.org/abs/2609.32961 | https://www.alphaxiv.org/abs/2609.32961

Key: `gem581-beyond-token-savings-v1` | Area: `runtime` | Type: `paper`

LIT IDs: LIT-581

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2026-09-26",
  "identity_verified": true,
  "summary": "The study varies compression across models and tasks. It reports lower token use without uniform quality, latency or cost gains. Its monetary metric is estimated input cost, excluding output billing.",
  "claims": "| GEM-CL-SESSION-38 | Study design: 12 primary policies, three models, two suites. | LIT-581: 65 configurations; local mini-swe-agent; bounded scope. | partly |\n| GEM-CL-SESSION-39 | TRC: .57x tokens/.79x latency/.71x input-cost; 53.7% resolve. | LIT-581, Qwen SWE-bench cohort. | yes |\n| GEM-CL-SESSION-40 | SU: .59x tokens; −11pp resolve. | LIT-581, same cohort. | yes |\n| GEM-CL-SESSION-41 | OTRC means LLM summarization. | LIT-581 instead defines step-triggered clearing; no summarizer. | no |\n| GEM-CL-SESSION-42 | Terminal slowdowns and 28–46% summary overhead generalize. | LIT-581 supports specific cohorts, not general hybrid guarantees. | partly |\n| GEM-CL-SESSION-43 | 10K→20K SU sweep improves success/cost/time as quoted. | LIT-581: verified 25-task Qwen ablation, not the main cohort. | yes |\n| GEM-CL-SESSION-44 | Tail/clearing gains are universal; task coverage changes. | LIT-581: SWE gains verified; seven gained/eight lost. DMW untested. | partly |\n| GEM-CL-SESSION-78 | The DMW hybrid guarantees sub-second TTFT and matches/exceeds full-context quality. | LIT-581 tests a different harness/model; LIT-615 is explanatory. No DMW or commercial-provider benchmark supports this forecast. | not verifiable |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Full HTML: §§2–4, Appendix A.2 and A.5.2; abstract metadata. alphaXiv is a mirror, not a second experiment.",
  "evidence_scope": "Full HTML: §§2–4, Appendix A.2 and A.5.2; abstract metadata. alphaXiv is a mirror, not a second experiment.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-581 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Ritul Satish, Prasoon Sinha, Akiho Kawada, Neeraja J. Yadwadkar. Beyond Token Savings: A Systematic Study of Context Compression in LLM Agents. arXiv:2609.32961v1, 2026-09-26. Preprint; no peer-reviewed venue established.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The study varies compression across models and tasks. It reports lower token use without uniform quality, latency or cost gains. Its monetary metric is estimated input cost, excluding output billing.

### Checks, version and read scope

Full HTML: §§2–4, Appendix A.2 and A.5.2; abstract metadata. alphaXiv is a mirror, not a second experiment.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-38 | Study design: 12 primary policies, three models, two suites. | LIT-581: 65 configurations; local mini-swe-agent; bounded scope. | partly |
| GEM-CL-SESSION-39 | TRC: .57x tokens/.79x latency/.71x input-cost; 53.7% resolve. | LIT-581, Qwen SWE-bench cohort. | yes |
| GEM-CL-SESSION-40 | SU: .59x tokens; −11pp resolve. | LIT-581, same cohort. | yes |
| GEM-CL-SESSION-41 | OTRC means LLM summarization. | LIT-581 instead defines step-triggered clearing; no summarizer. | no |
| GEM-CL-SESSION-42 | Terminal slowdowns and 28–46% summary overhead generalize. | LIT-581 supports specific cohorts, not general hybrid guarantees. | partly |
| GEM-CL-SESSION-43 | 10K→20K SU sweep improves success/cost/time as quoted. | LIT-581: verified 25-task Qwen ablation, not the main cohort. | yes |
| GEM-CL-SESSION-44 | Tail/clearing gains are universal; task coverage changes. | LIT-581: SWE gains verified; seven gained/eight lost. DMW untested. | partly |
| GEM-CL-SESSION-78 | The DMW hybrid guarantees sub-second TTFT and matches/exceeds full-context quality. | LIT-581 tests a different harness/model; LIT-615 is explanatory. No DMW or commercial-provider benchmark supports this forecast. | not verifiable |

### Numbers and setup limits

It reports lower token use without uniform quality, latency or cost gains. Its monetary metric is estimated input cost, excluding output billing.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Beyond Token Savings: A Systematic Study of Context Compression in LLM Agents evidence within [[Sessions caching and compaction]]. The study varies compression across models and tasks.

### Ours vs theirs

Its monetary metric is estimated input cost, excluding output billing. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Its monetary metric is estimated input cost, excluding output billing.

Related source identities: [[gem615-minio-prompt-cache-explanation|LIT-615]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
