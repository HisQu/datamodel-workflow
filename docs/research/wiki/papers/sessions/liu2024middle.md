---
key: liu2024middle
aliases: ["LIT-140"]
lit_ids: ["LIT-140"]
status: skimmed
relevance: useful
dmw: ["T-4", "T-5", "CN-5", "P-15"]
read: "Paper: multi-document QA and key-value retrieval experiments"
evidence_scope: "Paper: multi-document QA and key-value retrieval experiments; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: paper
tags: ["sessions"]
---
<!-- meta -->
# Lost in the Middle: How Language Models Use Long Contexts

**Nelson F. Liu, Kevin Lin, John Hewitt, Ashwin Paranjape, Michele Bevilacqua, Fabio Petroni, Percy Liang** · Transactions of the Association for Computational Linguistics 12:157–173 · 2024

**Full citation:** Nelson F. Liu, Kevin Lin, John Hewitt, Ashwin Paranjape, Michele Bevilacqua, Fabio Petroni and Percy Liang. 2024. *Lost in the Middle: How Language Models Use Long Contexts*. Transactions of the Association for Computational Linguistics 12:157–173. DOI: `10.1162/tacl_a_00638`. **URLs:** [publisher record](https://aclanthology.org/2024.tacl-1.9/), [full paper](https://aclanthology.org/2024.tacl-1.9.pdf).

Primary evidence: [source 1](https://aclanthology.org/2024.tacl-1.9/) · [source 2](https://aclanthology.org/2024.tacl-1.9.pdf)

Stable key: `liu2024middle` · LIT aliases: LIT-140 · Area: `sessions`
<!-- /meta -->

## Claims

Origin: [LIT-140 in the completed audit](../../../literature/agent-sessions-caching-and-compaction.md#lit-140--lost-in-the-middle). Report: [supplied original](../../../2026-10-20-gpt6-pro/session-efficiency.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Nelson F. Liu, Kevin Lin, John Hewitt, Ashwin Paranjape, Michele Bevilacqua, Fabio Petroni and Percy Liang. 2024. *Lost in the Middle: How Language Models Use Long Contexts*. Transactions of the Association for Computational Linguistics 12:157–173. DOI: `10.1162/tacl_a_00638`. **URLs:** [publisher record](https://aclanthology.org/2024.tacl-1.9/), [full paper](https://aclanthology.org/2024.tacl-1.9.pdf).

**Report attribution:** SC-36. The paper supports the bounded historical finding. Extending it to guaranteed superiority of a 2026 DMW hybrid rebuild is untested. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19. DOI navigation failed in the web tool; the publisher record and full paper were readable.

Related report-ledger rows (verbatim; claims retain their own verdicts):

| Claim ID | Report assertion | Evidence | Verdict |
|---|---|---|---|
| SC-36 | Lost in the Middle found lower performance for middle-position evidence in tested long contexts. | LIT-140; historical models/tasks only | yes |

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Controlled multi-document question answering and key-value retrieval experiments vary the position of relevant evidence. Tested models often perform worse when evidence lies in the middle. The paper studies specific older models, including GPT-3.5, Claude 1.3 and subsets with GPT-4. It challenges the assumption that a longer supplied context automatically improves information use. It does not test DMW, current models, ontology provenance, or the report's state-capsule design.

## For DMW

Design references: `T-4`, `T-5`, `CN-5`, `P-15`. Topic: [[Sessions caching and compaction]].

It does not test DMW, current models, ontology provenance, or the report's state-capsule design.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SESSION-CAPSULE-01 — new idea not yet covered.** [T-4/T-5](../../../../components/threads.md#t-4--turns-and-frozen-input) records compaction versions but uses full/recent deterministic preambles. **Suggestion:** trial a separately versioned, bounded capsule plus exact constraints, source-entry ranges and an uncompressed recent tail, with retained original history. Its creation can run locally; the canonical log records the chosen artifact and inputs. Evidence: LIT-125, 140–141 motivates testing, not sufficiency.

- **REC-SESSION-EVAL-01 — new idea not yet covered.** No supplied DMW measurements substantiate the savings targets. **Suggestion:** compare deterministic replay/recent history with the optional capsule on fictional or sanitized tasks, checking exact constraint/reference retention, output quality, cold recovery, actual cost and latency before setting targets. Include restart, lost session, old-entry fork, model/tool change and unavailable-artifact cases. Evidence: LIT-140–141 supports bounded evaluation only.

## Open questions

Evidence gap: It does not test DMW, current models, ontology provenance, or the report's state-capsule design.

Reading status: **skimmed**. Coverage: Paper: multi-document QA and key-value retrieval experiments. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
