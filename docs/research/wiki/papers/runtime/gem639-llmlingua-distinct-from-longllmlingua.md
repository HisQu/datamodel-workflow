---
key: "gem639-llmlingua-distinct-from-longllmlingua"
aliases: ["LIT-639"]
lit_ids: ["LIT-639"]
status: "skimmed"
read: "Publisher record, DOI redirect, exact v2 HTML §§4, 5.1, 5.5 and Appendix A.1. No measured code-fracture comparison established."
evidence_scope: "Publisher record, DOI redirect, exact v2 HTML §§4, 5.1, 5.5 and Appendix A.1. No measured code-fracture comparison established.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "paper"
tags: ["runtime"]
---
<!-- meta -->
# LLMLingua: Compressing Prompts for Accelerated Inference of Large Language Models

**Huiqiang Jiang, Qianhui Wu, Chin-Yew Lin, Yuqing Yang, Lili Qiu** | EMNLP 2023 | 2023

**Full citation:** Huiqiang Jiang, Qianhui Wu, Chin-Yew Lin, Yuqing Yang, Lili Qiu. LLMLingua: Compressing Prompts for Accelerated Inference of Large Language Models. Proceedings of EMNLP 2023, Association for Computational Linguistics, pp. 13358–13376. DOI 10.18653/v1/2023.emnlp-main.825; arXiv:2310.05736v2, revised 2023-12-06. Retrieved 2026-10-19.

No local open-access PDF recorded; this may be a document or software source. | https://aclanthology.org/2023.emnlp-main.825/ | https://arxiv.org/abs/2310.05736 | https://doi.org/10.18653/v1/2023.emnlp-main.825 | https://arxiv.org/html/2310.05736v2

Key: `gem639-llmlingua-distinct-from-longllmlingua` | Area: `runtime` | Type: `paper`

LIT IDs: LIT-639

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2023-12-06",
  "identity_verified": true,
  "summary": "The paper describes budget-controlled compression with a smaller model. Its experiments cover reasoning, conversation and summarization. They do not provide a controlled executable-code syntax comparison with line deletion. It is distinct from the earlier audit's LongLLMLingua.",
  "claims": "| GEM-CL-SESSION-53 | LLMLingua fractures code syntax while line deletion is semantically safe. | LIT-639's method/evaluation do not establish that comparison; vendor LIT-586 supplies no controlled code/ontology test. | not verifiable |",
  "support": "not verifiable",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Publisher record, DOI redirect, exact v2 HTML §§4, 5.1, 5.5 and Appendix A.1. No measured code-fracture comparison established.",
  "evidence_scope": "Publisher record, DOI redirect, exact v2 HTML §§4, 5.1, 5.5 and Appendix A.1. No measured code-fracture comparison established.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-639 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Huiqiang Jiang, Qianhui Wu, Chin-Yew Lin, Yuqing Yang, Lili Qiu. LLMLingua: Compressing Prompts for Accelerated Inference of Large Language Models. Proceedings of EMNLP 2023, Association for Computational Linguistics, pp. 13358–13376. DOI 10.18653/v1/2023.emnlp-main.825; arXiv:2310.05736v2, revised 2023-12-06. Retrieved 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** not verifiable.

### English source summary

The paper describes budget-controlled compression with a smaller model. Its experiments cover reasoning, conversation and summarization. They do not provide a controlled executable-code syntax comparison with line deletion. It is distinct from the earlier audit's LongLLMLingua.

### Checks, version and read scope

Publisher record, DOI redirect, exact v2 HTML §§4, 5.1, 5.5 and Appendix A.1. No measured code-fracture comparison established.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-53 | LLMLingua fractures code syntax while line deletion is semantically safe. | LIT-639's method/evaluation do not establish that comparison; vendor LIT-586 supplies no controlled code/ontology test. | not verifiable |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Publisher record, DOI redirect, exact v2 HTML §§4, 5.1, 5.5 and Appendix A.1. No measured code-fracture comparison established.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for LLMLingua: Compressing Prompts for Accelerated Inference of Large Language Models evidence within [[Sessions caching and compaction]]. The paper describes budget-controlled compression with a smaller model.

### Ours vs theirs

They do not provide a controlled executable-code syntax comparison with line deletion. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? They do not provide a controlled executable-code syntax comparison with line deletion.

Related source identities: [[gem586-morph-deletion-compaction-guide|LIT-586]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
