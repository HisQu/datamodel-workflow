---
key: levy2023diverse
aliases: ["LIT-051"]
lit_ids: ["LIT-051"]
status: skimmed
relevance: useful
dmw: ["V-1", "V-3", "V-4", "V-5", "V-7", "V-8"]
read: "Paper: demonstration structure and three datasets"
evidence_scope: "Paper: demonstration structure and three datasets; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: paper
tags: ["vectors"]
---
<!-- meta -->
# Diverse Demonstrations Improve In-context Compositional Generalization

**Itay Levy, Ben Bogin, Jonathan Berant** · ACL 2023, Volume 1: Long Papers · 2023

**Full citation:** Itay Levy, Ben Bogin and Jonathan Berant. “Diverse Demonstrations Improve In-context Compositional Generalization.” ACL 2023, Volume 1: Long Papers, pp. 1401–1422, July 2023. DOI: 10.18653/v1/2023.acl-long.78. **Identity/URL:** verified. **Checked:** 2026-10-19.

Primary evidence: [source 1](https://aclanthology.org/2023.acl-long.78/) · [source 2](https://aclanthology.org/2023.acl-long.78.pdf)

Stable key: `levy2023diverse` · LIT aliases: LIT-051 · Area: `vectors`
<!-- /meta -->

## Claims

Origin: [LIT-051 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-051--structural-diversity-in-demonstrations). Report: [supplied original](../../../2026-10-20-gpt6-pro/vector-search.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Itay Levy, Ben Bogin and Jonathan Berant. “Diverse Demonstrations Improve In-context Compositional Generalization.” ACL 2023, Volume 1: Long Papers, pp. 1401–1422, July 2023. DOI: 10.18653/v1/2023.acl-long.78. **Identity/URL:** verified. **Checked:** 2026-10-19.

**C-051 — yes:** The report's description of the original structural-diversity finding is supported and its transfer caveat is necessary. DMW's expected improvement remains C-VEC-15.

## Numbers

Three compositional semantic-parsing datasets; no validation of DMW label-coverage/MMR settings.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The [publisher record](https://aclanthology.org/2023.acl-long.78/) and [paper](https://aclanthology.org/2023.acl-long.78.pdf) study three compositional semantic-parsing datasets. Demonstrations selected to cover output-program structures improve compositional generalisation. This supports testing collective coverage. Structural coverage in semantic parsing is not identical to label coverage in entity extraction, and the paper does not validate the report's exact coverage-plus-MMR algorithm for DMW.

## For DMW

Design references: `V-1`, `V-3`, `V-4`, `V-5`, `V-7`, `V-8`. Topic: [[Embeddings and vector indexes]].

Structural coverage in semantic parsing is not identical to label coverage in entity extraction, and the paper does not validate the report's exact coverage-plus-MMR algorithm for DMW.

## Ours vs theirs

Structural coverage in semantic parsing is not identical to label coverage in entity extraction, and the paper does not validate the report's exact coverage-plus-MMR algorithm for DMW.

No source-specific accepted implementation comparison is established here. Read [LIT-051 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-051--structural-diversity-in-demonstrations) and [[Embeddings and vector indexes]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: Structural coverage in semantic parsing is not identical to label coverage in entity extraction, and the paper does not validate the report's exact coverage-plus-MMR algorithm for DMW.

Reading status: **skimmed**. Coverage: Paper: demonstration structure and three datasets. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
