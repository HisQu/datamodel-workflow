---
key: modelsdevnddeployment
aliases: ["LIT-102"]
lit_ids: ["LIT-102"]
status: skimmed
relevance: useful
dmw: ["CAP-1", "CAP-2", "CAP-3", "CAP-4", "CAP-5"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: software_source_cluster
tags: ["capabilities"]
---
<!-- meta -->
# LICENSE / Deploy

**Models.dev contributors** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Models.dev contributors. *LICENSE*; *Deploy* workflow. GitHub `anomalyco/models.dev`, `dev` branch. Licence copyright 2025 models.dev; workflow undated, retrieved 2026-10-19.

Primary evidence: [source 1](https://raw.githubusercontent.com/anomalyco/models.dev/dev/LICENSE) · [source 2](https://raw.githubusercontent.com/anomalyco/models.dev/dev/.github/workflows/deploy.yml)

Stable key: `modelsdevnddeployment` · LIT aliases: LIT-102 · Area: `capabilities`
<!-- /meta -->

## Claims

Origin: [LIT-102 in the completed audit](../../../literature/provider-capability-apis-and-registries.md#lit-102--modelsdev-licence-and-deployment-workflow). Report: [supplied original](../../../2026-10-20-gpt6-pro/capability-discovery.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Models.dev contributors. *LICENSE*; *Deploy* workflow. GitHub `anomalyco/models.dev`, `dev` branch. Licence copyright 2025 models.dev; workflow undated, retrieved 2026-10-19.

**C-102, attributed report claims:** The registry comparison says Models.dev is MIT-licensed and its deployment workflow runs on pushes to its development branch. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** These moving branch URLs are retrieval evidence, not pinned historical snapshots.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The repository licence is MIT. The inspected workflow is triggered by pushes to `dev` and manual dispatch, subject to its repository condition. This explains the publication mechanism. It does not promise that every change is correct, published immediately or served with a freshness SLA.

## For DMW

Design references: `CAP-1`, `CAP-2`, `CAP-3`, `CAP-4`, `CAP-5`. Topic: [[Provider capabilities]].

It does not promise that every change is correct, published immediately or served with a freshness SLA.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-CAP-08 — Optional registry enrichment. Design differs (how).** CAP-1 names five sources and excludes shipped model tables; it has no registry source. The report adds Models.dev, LiteLLM and a preferred registry ranking. Suggestion: discuss an optional, revisioned, locally cached registry source as a later extension; do not make an online registry a new MVP dependency or silently treat its records as provider reports. Evidence: LIT-101–LIT-105; C-CAP-02 remains unverified.

## Open questions

Evidence gap: It does not promise that every change is correct, published immediately or served with a freshness SLA.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
