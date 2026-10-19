---
key: jiang2024longllmlingua
aliases: ["LIT-141"]
lit_ids: ["LIT-141"]
status: skimmed
relevance: useful
dmw: ["T-4", "T-5", "CN-5", "P-15"]
read: "Abstract; latency experiments including compression time and V100-32G setup"
evidence_scope: "Abstract; latency experiments including compression time and V100-32G setup; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: paper
tags: ["sessions"]
---
<!-- meta -->
# LongLLMLingua: Accelerating and Enhancing LLMs in Long Context Scenarios via Prompt Compression

**Huiqiang Jiang, Qianhui Wu, Xufang Luo, Dongsheng Li, Chin-Yew Lin, Yuqing Yang, Lili Qiu** · ACL 2024, Volume 1: Long Papers · 2024

**Full citation:** Huiqiang Jiang, Qianhui Wu, Xufang Luo, Dongsheng Li, Chin-Yew Lin, Yuqing Yang and Lili Qiu. 2024. *LongLLMLingua: Accelerating and Enhancing LLMs in Long Context Scenarios via Prompt Compression*. Proceedings of ACL 2024, Volume 1: Long Papers, pp. 1658–1677. Association for Computational Linguistics. DOI: `10.18653/v1/2024.acl-long.91`. Preprint `2310.06839`, v1 2023-10-10; v2 2024-08-12. **URLs:** [publisher record](https://aclanthology.org/2024.acl-long.91/), [full paper](https://aclanthology.org/2024.acl-long.91.pdf), [versioned preprint](https://arxiv.org/html/2310.06839v2).

Primary evidence: [source 1](https://aclanthology.org/2024.acl-long.91/) · [source 2](https://aclanthology.org/2024.acl-long.91.pdf) · [source 3](https://arxiv.org/html/2310.06839v2)

Stable key: `jiang2024longllmlingua` · LIT aliases: LIT-141 · Area: `sessions`
<!-- /meta -->

## Claims

Origin: [LIT-141 in the completed audit](../../../literature/agent-sessions-caching-and-compaction.md#lit-141--longllmlingua). Report: [supplied original](../../../2026-10-20-gpt6-pro/session-efficiency.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Huiqiang Jiang, Qianhui Wu, Xufang Luo, Dongsheng Li, Chin-Yew Lin, Yuqing Yang and Lili Qiu. 2024. *LongLLMLingua: Accelerating and Enhancing LLMs in Long Context Scenarios via Prompt Compression*. Proceedings of ACL 2024, Volume 1: Long Papers, pp. 1658–1677. Association for Computational Linguistics. DOI: `10.18653/v1/2024.acl-long.91`. Preprint `2310.06839`, v1 2023-10-10; v2 2024-08-12. **URLs:** [publisher record](https://aclanthology.org/2024.acl-long.91/), [full paper](https://aclanthology.org/2024.acl-long.91.pdf), [versioned preprint](https://arxiv.org/html/2310.06839v2).

**Report attribution:** SC-37. The cited numeric range is genuine. It motivates evaluation, not DMW savings forecasts or summary correctness. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19. DOI navigation failed in the web tool; publisher PDF and preprint were readable.

Related report-ledger rows (verbatim; claims retain their own verdicts):

| Claim ID | Report assertion | Evidence | Verdict |
|---|---|---|---|
| SC-37 | LongLLMLingua reported 1.4–2.6× latency acceleration around 10k tokens at 2–6× compression. | LIT-141; original experimental conditions | yes |

## Numbers

Published 1.4–2.6× end-to-end acceleration near 10k tokens at 2–6× compression. Latency includes compression time on V100-32G; no DMW savings forecast.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The method uses question-aware selection, compression and reordering. The published abstract reports 1.4–2.6× end-to-end acceleration for roughly 10k-token prompts compressed 2–6×. Latency experiments include compression time and use a V100-32G. These are task- and hardware-specific results. Selective prompt compression is different from repeatedly generating free conversation summaries. The paper supplies no invariant that every constraint, permission or source reference survives compression.

## For DMW

Design references: `T-4`, `T-5`, `CN-5`, `P-15`. Topic: [[Sessions caching and compaction]].

Selective prompt compression is different from repeatedly generating free conversation summaries. The paper supplies no invariant that every constraint, permission or source reference survives compression.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SESSION-CAPSULE-01 — new idea not yet covered.** [T-4/T-5](../../../../components/threads.md#t-4--turns-and-frozen-input) records compaction versions but uses full/recent deterministic preambles. **Suggestion:** trial a separately versioned, bounded capsule plus exact constraints, source-entry ranges and an uncompressed recent tail, with retained original history. Its creation can run locally; the canonical log records the chosen artifact and inputs. Evidence: LIT-125, 140–141 motivates testing, not sufficiency.

- **REC-SESSION-EVAL-01 — new idea not yet covered.** No supplied DMW measurements substantiate the savings targets. **Suggestion:** compare deterministic replay/recent history with the optional capsule on fictional or sanitized tasks, checking exact constraint/reference retention, output quality, cold recovery, actual cost and latency before setting targets. Include restart, lost session, old-entry fork, model/tool change and unavailable-artifact cases. Evidence: LIT-140–141 supports bounded evaluation only.

## Open questions

Evidence gap: Selective prompt compression is different from repeatedly generating free conversation summaries. The paper supplies no invariant that every constraint, permission or source reference survives compression.

Reading status: **skimmed**. Coverage: Abstract; latency experiments including compression time and V100-32G setup. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
