---
key: yang2027trustworthy
aliases: ["LIT-939"]
status: unread
relevance: core
lit_ids: ["LIT-939"]
tags: [ontology-workflow-evaluation]
---
<!-- meta -->
# Toward trustworthy LLM-based scientific information extraction: An ontology-guided, validation-aware workflow and a single-domain case study

**Shuai Yang, Yundong Xu, Chaoju Jia, Yimeng Wang** | Information Processing & Management 64(2), 105179 | 2027

**Full citation:** Shuai Yang; Yundong Xu; Chaoju Jia; Yimeng Wang. 2027. Toward trustworthy LLM-based scientific information extraction: An ontology-guided, validation-aware workflow and a single-domain case study. Information Processing & Management 64(2), 105179. https://doi.org/10.1016/j.ipm.2026.105179. Checked 2026-10-27.

No local open-access PDF recorded; this may be a document or software source. | 10.1016/j.ipm.2026.105179 | https://www.sciencedirect.com/science/article/pii/S0306457326005698 | https://api.crossref.org/works/10.1016/j.ipm.2026.105179 | https://api.elsevier.com/content/article/PII:S0306457326005698?httpAccept=text/xml

Key: `yang2027trustworthy` | Area: `ontology-workflow-evaluation` | Type: `paper`

LIT IDs: LIT-939

Metadata checked: 2026-10-27 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "status": "unread",
  "summary": "The abstract describes a yeast metabolic-engineering extraction workflow combining evidence targeting, context expansion, adversarial checking and ontology validation. It reports a 183-record expert reference from 15 articles and improved extraction over prompting baselines. This intake inspected only an OpenAlex-recovered abstract and primary bibliographic metadata; methods, tables and numerical claims were not checked against primary text.",
  "claims": [
    {
      "claim_id": "DM-939-C1",
      "claim": "The workflow combines section-aware targeting, context expansion, Seed-of-Doubt checking and ontology-guided semantic validation.",
      "primary_source_locator": "OpenAlex exact-DOI abstract; primary methods unavailable",
      "checked_date": "2026-10-27",
      "outcome": "not checked",
      "finding": "Matches Daniel's supplied description and the recovered abstract, but no primary methods were available."
    },
    {
      "claim_id": "DM-939-C2",
      "claim": "Extraction F1 is reported as 0.96, versus 0.80 zero-shot and 0.89 self-refinement.",
      "primary_source_locator": "Recovered abstract only; underlying methods/results tables unavailable",
      "checked_date": "2026-10-27",
      "outcome": "not checked",
      "finding": "Abstract reports 183 expert records from 15 articles, with article-clustered 95% bootstrap CI [0.93, 0.99]. Exact model, hardware, annotation procedure, workload details and table evidence were not inspected. No DMW gain or cross-domain generalization is established."
    }
  ],
  "date_status": "Crossref assigns February 2027, volume 64 issue 2; Elsevier coredata agrees. The DOI contains 2026. Crossref records a CC BY-NC VoR license start of 2026-09-21, which is not treated as a verified online-publication date.",
  "read": {
    "status": "unread",
    "sections": [
      "Crossref DOI record and Elsevier coredata metadata",
      "Abstract reconstructed from the exact-DOI OpenAlex record (discovery evidence only)"
    ],
    "limit": "Abstract-only discovery access; no primary abstract or article body retrieved. Primary-source reading remains unread under README conventions."
  },
  "evidence_scope": "Abstract-only discovery access; no primary abstract or article body retrieved. Primary-source reading remains unread under README conventions."
}
```
<!-- /meta -->

## Read record

Abstract-only discovery access; no primary abstract or article body retrieved. Primary-source reading remains unread under README conventions.

Inspected: Crossref DOI record and Elsevier coredata metadata; Abstract reconstructed from the exact-DOI OpenAlex record (discovery evidence only).

Crossref assigns February 2027, volume 64 issue 2; Elsevier coredata agrees. The DOI contains 2026. Crossref records a CC BY-NC VoR license start of 2026-09-21, which is not treated as a verified online-publication date.

## Claims and primary-source checks

- **DM-939-C1 — not checked**: The workflow combines section-aware targeting, context expansion, Seed-of-Doubt checking and ontology-guided semantic validation. Matches Daniel's supplied description and the recovered abstract, but no primary methods were available. Locator: OpenAlex exact-DOI abstract; primary methods unavailable; checked 2026-10-27.
- **DM-939-C2 — not checked**: Extraction F1 is reported as 0.96, versus 0.80 zero-shot and 0.89 self-refinement. Abstract reports 183 expert records from 15 articles, with article-clustered 95% bootstrap CI [0.93, 0.99]. Exact model, hardware, annotation procedure, workload details and table evidence were not inspected. No DMW gain or cross-domain generalization is established. Locator: Recovered abstract only; underlying methods/results tables unavailable; checked 2026-10-27.

## Numbers and setup

Recovered abstract only: 220 articles, 2312 extracted records, 37 fields; evaluation on 183 expert records from 15 articles. These are author-reported discovery claims, not verified measurements. No software/model/hardware configuration was established.

## Techniques

Section-aware retrieval, context expansion, adversarial validation and ontology-guided checks are described in the recovered abstract. Their implementation was not inspected.

## For DMW

[Proposal] Evaluate a pinned extraction Workflow with source spans, context expansion, structural checks and a separate semantic review stage. Record validation findings alongside candidates. The inaccessible primary methods prevent treating this paper as a verified implementation recipe or evidence for a specific DMW effect size.

## DMW compared with this source

These are research proposals, not design changes or implementation verification. See [IMP-190–IMP-193](../../../implications-for-dmw.md#daniel-motz-2026-10-27) and the [intake/access ledger](../../../literature/daniel-motz-2026-10-27-intake.md).

## Open questions

Can the primary methods and ablation tables be retrieved later through the public OA route, and does their semantic validator actually implement SHACL or a different mechanism? No SHACL implementation is asserted here.
