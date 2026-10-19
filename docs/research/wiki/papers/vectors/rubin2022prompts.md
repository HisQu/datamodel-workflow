---
key: rubin2022prompts
aliases: ["LIT-050"]
lit_ids: ["LIT-050"]
status: skimmed
relevance: useful
dmw: ["V-1", "V-3", "V-4", "V-5", "V-7", "V-8"]
read: "Paper method and three-task evaluation"
evidence_scope: "Paper method and three-task evaluation; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: paper
tags: ["vectors"]
---
<!-- meta -->
# Learning To Retrieve Prompts for In-Context Learning

**Ohad Rubin, Jonathan Herzig, Jonathan Berant** · NAACL-HLT 2022, ACL · 2022

**Full citation:** Ohad Rubin, Jonathan Herzig and Jonathan Berant. “Learning To Retrieve Prompts for In-Context Learning.” NAACL-HLT 2022, ACL, pp. 2655–2671, July 2022. DOI: 10.18653/v1/2022.naacl-main.191. **Identity/URL:** verified. **Checked:** 2026-10-19.

Primary evidence: [source 1](https://aclanthology.org/2022.naacl-main.191/) · [source 2](https://aclanthology.org/2022.naacl-main.191.pdf)

Stable key: `rubin2022prompts` · LIT aliases: LIT-050 · Area: `vectors`
<!-- /meta -->

## Claims

Origin: [LIT-050 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-050--learned-demonstration-retrieval). Report: [supplied original](../../../2026-10-20-gpt6-pro/vector-search.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Ohad Rubin, Jonathan Herzig and Jonathan Berant. “Learning To Retrieve Prompts for In-Context Learning.” NAACL-HLT 2022, ACL, pp. 2655–2671, July 2022. DOI: 10.18653/v1/2022.naacl-main.191. **Identity/URL:** verified. **Checked:** 2026-10-19.

**C-050 — yes:** The report correctly attributes learned utility-based retrieval and the three-task comparison. Its proposed separate, measurable selection stage is a reasonable inference.

## Numbers

Three meaning-representation tasks; no DMW retrieval/extraction replication.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The [publisher record](https://aclanthology.org/2022.naacl-main.191/) and [paper](https://aclanthology.org/2022.naacl-main.191.pdf) describe training a dense retriever from the language model's probability of a correct output given a candidate demonstration. Evaluation covers three sequence-to-sequence meaning-representation tasks and beats the compared baselines. This is evidence that demonstration utility can differ from generic textual similarity. It is not evidence that DMW needs to train such a retriever for its MVP.

## For DMW

Design references: `V-1`, `V-3`, `V-4`, `V-5`, `V-7`, `V-8`. Topic: [[Embeddings and vector indexes]].

It is not evidence that DMW needs to train such a retriever for its MVP.

## Ours vs theirs

It is not evidence that DMW needs to train such a retriever for its MVP.

No source-specific accepted implementation comparison is established here. Read [LIT-050 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-050--learned-demonstration-retrieval) and [[Embeddings and vector indexes]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: It is not evidence that DMW needs to train such a retriever for its MVP.

Reading status: **skimmed**. Coverage: Paper method and three-task evaluation. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-050 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** LIT-050, Ohad Rubin, Jonathan Herzig and Jonathan Berant, [NAACL 2022 record](https://aclanthology.org/2022.naacl-main.191/), [paper](https://aclanthology.org/2022.naacl-main.191.pdf)

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Method/three-task evaluation support learned prompt retrieval; "primary determinant of all accuracy" is overreach.

### Checks, version and read scope

Method/three-task evaluation support learned prompt retrieval; "primary determinant of all accuracy" is overreach.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-64 | EPR and IDEAL demonstrate task-aware prompt/annotation selection methods. | yes | LIT-050/338/339 support their bounded methods. They do not establish one universal determinant of accuracy. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Method/three-task evaluation support learned prompt retrieval; "primary determinant of all accuracy" is overreach.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Learning To Retrieve Prompts for In-Context Learning evidence within [[Embeddings and vector indexes]]. Method/three-task evaluation support learned prompt retrieval; "primary determinant of all accuracy" is overreach.

### Ours vs theirs

Method/three-task evaluation support learned prompt retrieval; "primary determinant of all accuracy" is overreach. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Method/three-task evaluation support learned prompt retrieval; "primary determinant of all accuracy" is overreach.

Related source identities: [[gem338-epr-preprint-edition|LIT-338]], [[gem339-ideal|LIT-339]].
