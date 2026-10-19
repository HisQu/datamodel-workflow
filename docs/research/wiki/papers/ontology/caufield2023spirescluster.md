---
key: caufield2023spirescluster
aliases: ["LIT-010"]
lit_ids: ["LIT-010"]
status: skimmed
relevance: useful
dmw: ["P-11", "D-9", "D-15", "V-8"]
read: "Method description; OntoGPT README"
evidence_scope: "Method description; OntoGPT README; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: mixed_source_cluster
tags: ["ontology"]
---
<!-- meta -->
# Structured prompt interrogation and recursive extraction of semantics (SPIRES): A method for populating knowledge bases using zero-shot learning / OntoGPT

**J. Harry Caufield, Harshad Hegde, Vincent Emonet, Nomi L. Harris, Marcin P. Joachimiak, Nicolas Matentzoglu, HyeongSik Kim, Sierra A. T. Moxon, Justin T. Reese, Melissa A. Haendel, Peter N. Robinson, Christopher J. Mungall** · arXiv preprint; OntoGPT repository · 2023

**Full citation:** J. Harry Caufield, Harshad Hegde, Vincent Emonet, Nomi L. Harris, Marcin P. Joachimiak, Nicolas Matentzoglu, HyeongSik Kim, Sierra A. T. Moxon, Justin T. Reese, Melissa A. Haendel, Peter N. Robinson and Christopher J. Mungall. *Structured prompt interrogation and recursive extraction of semantics (SPIRES): A method for populating knowledge bases using zero-shot learning*. arXiv:2304.02711, v2 dated 2023-12-22, first submitted 2023-04-05. [Identity](https://arxiv.org/abs/2304.02711); [full text](https://arxiv.org/html/2304.02711v2). Implementation: Monarch Initiative contributors, [OntoGPT repository](https://github.com/monarch-initiative/ontogpt), undated living README retrieved 2026-10-19. Identity/URLs: verified. Claim-support verdict: **yes**.

Primary evidence: [source 1](https://arxiv.org/abs/2304.02711) · [source 2](https://arxiv.org/html/2304.02711v2) · [source 3](https://github.com/monarch-initiative/ontogpt)

Stable key: `caufield2023spirescluster` · LIT aliases: LIT-010 · Area: `ontology`
<!-- /meta -->

## Claims

Origin: [LIT-010 in the completed audit](../../../literature/kg-agents-and-ontology-retrieval.md#lit-010--spires-and-ontogpt-source-cluster). Report: [supplied original](../../../2026-10-20-gpt6-pro/ontology-lookup.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** J. Harry Caufield, Harshad Hegde, Vincent Emonet, Nomi L. Harris, Marcin P. Joachimiak, Nicolas Matentzoglu, HyeongSik Kim, Sierra A. T. Moxon, Justin T. Reese, Melissa A. Haendel, Peter N. Robinson and Christopher J. Mungall. *Structured prompt interrogation and recursive extraction of semantics (SPIRES): A method for populating knowledge bases using zero-shot learning*. arXiv:2304.02711, v2 dated 2023-12-22, first submitted 2023-04-05. [Identity](https://arxiv.org/abs/2304.02711); [full text](https://arxiv.org/html/2304.02711v2). Implementation: Monarch Initiative contributors, [OntoGPT repository](https://github.com/monarch-initiative/ontogpt), undated living README retrieved 2026-10-19. Identity/URLs: verified. Claim-support verdict: **yes**.

- CL-ONTO-018 — **yes**: the report's schema-oriented prompts and subsequent mapping to ontology IDs match the method and implementation.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

SPIRES uses a schema to generate extraction prompts, recursively fills nested structures and grounds named entities to vocabulary or ontology identifiers. OntoGPT implements this family of methods. It is useful evidence for separating extraction and identifier grounding. Its biomedical examples do not establish DMW accuracy or make every extracted relation logically valid.

## For DMW

Design references: `P-11`, `D-9`, `D-15`, `V-8`. Topic: [[Ontology lookup]].

Its biomedical examples do not establish DMW accuracy or make every extracted relation logically valid.

## Ours vs theirs

Its biomedical examples do not establish DMW accuracy or make every extracted relation logically valid.

No source-specific accepted implementation comparison is established here. Read [LIT-010 in the completed audit](../../../literature/kg-agents-and-ontology-retrieval.md#lit-010--spires-and-ontogpt-source-cluster) and [[Ontology lookup]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: Its biomedical examples do not establish DMW accuracy or make every extracted relation logically valid.

Reading status: **skimmed**. Coverage: Method description; OntoGPT README. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
