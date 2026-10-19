---
key: rundgren2020jcs
aliases: ["LIT-113"]
lit_ids: ["LIT-113"]
status: skimmed
relevance: useful
dmw: ["CAP-1", "CAP-2", "CAP-3", "CAP-4", "CAP-5"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: standard
tags: ["capabilities"]
---
<!-- meta -->
# JSON Canonicalization Scheme (JCS)

**Anders Rundgren, Bret Jordan, Samuel Erdtman** · Official publisher material; see fullcitation · 2020

**Full citation:** Anders Rundgren; Bret Jordan; Samuel Erdtman. *JSON Canonicalization Scheme (JCS)*. RFC Editor, RFC 8785, Independent Submission, Informational, June 2020. DOI: `10.17487/RFC8785`. Retrieved 2026-10-19. This is not an Internet Standards Track specification.

Primary evidence: [source 1](https://www.rfc-editor.org/rfc/rfc8785) · [source 2](https://www.rfc-editor.org/rfc/rfc8785.txt)

Stable key: `rundgren2020jcs` · LIT aliases: LIT-113 · Area: `capabilities`
<!-- /meta -->

## Claims

Origin: [LIT-113 in the completed audit](../../../literature/provider-capability-apis-and-registries.md#lit-113--reproducible-json-hashing-supplementary-evidence). Report: [supplied original](../../../2026-10-20-gpt6-pro/capability-discovery.md). Identity: verified. Source-bundle support: **partly**. Audit checked: **2026-10-19**.

**Audit citation:** Anders Rundgren; Bret Jordan; Samuel Erdtman. *JSON Canonicalization Scheme (JCS)*. RFC Editor, RFC 8785, Independent Submission, Informational, June 2020. DOI: `10.17487/RFC8785`. Retrieved 2026-10-19. This is not an Internet Standards Track specification.

**C-113, attributed report claims:** “Reproduzierbare Resolution” proposes a semantic fingerprint and a separate evidence snapshot ID, both using canonical JSON and hashes. **Support: partly. Identity/URL: verified. Checked: 2026-10-19.** Canonicalization supports deterministic bytes; the exact two-hash architecture is an untested proposal. If adopted, use a structured versioned envelope rather than ambiguous string concatenation.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

JCS defines deterministic serialization for repeatable hashing, including constraints on JSON values, numbers and property ordering. It is useful evidence for specifying what “canonical JSON” means. It does not define capability snapshots, their lifecycle or two separate DMW digests. Equal hashes of resolved metadata also cannot guarantee equal provider behavior in a future run.

## For DMW

Design references: `CAP-1`, `CAP-2`, `CAP-3`, `CAP-4`, `CAP-5`. Topic: [[Provider capabilities]].

It does not define capability snapshots, their lifecycle or two separate DMW digests. Equal hashes of resolved metadata also cannot guarantee equal provider behavior in a future run.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-CAP-15 — Canonical bytes and two digests. New idea not yet covered.** The report's semantic/evidence digest split is useful but not established by provider standards. Suggestion: if adopted, specify a canonicalization version, numeric handling, array ordering and a structured snapshot envelope; retain all referenced evidence because a hash alone cannot explain a choice. Evidence: LIT-113. Do not promise identical future model behavior.

## Open questions

Evidence gap: It does not define capability snapshots, their lifecycle or two separate DMW digests. Equal hashes of resolved metadata also cannot guarantee equal provider behavior in a future run.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-113 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Anders Rundgren; Bret Jordan; Samuel Erdtman. *JSON Canonicalization Scheme (JCS)*. Publisher/platform: www.rfc-editor.org. RFC Editor, RFC 8785, June 2020; Informational, Independent Submission. DOI 10.17487/RFC8785. Retrieved/checked 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

JCS specifies deterministic serialization with numeric, string and property-order rules. It supports stable hashing of a specified payload. It does not define the report's manifest envelope, exclusion of its own hash, timestamp treatment or causal attribution from manifest differences. Canonical recorded evidence cannot guarantee repeated remote behavior.

### Checks, version and read scope

** Abstract, status and canonicalization rules.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-62 | RFC 8785 plus SHA-256 defines the proposed deduplicated manifest. | partly | LIT-113, LIT-068. Canonicalization is real. Exclusion of manifest_hash, timestamp handling, semantic identity and storage envelope remain unspecified. |
| GEM-CL-CAP-63 | Manifest differences immediately identify the exact cause of changed scientific output. | no | LIT-113, LIT-536. They reveal recorded input differences, not causal attribution or all opaque provider changes. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is ** Abstract, status and canonicalization rules.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for JSON Canonicalization Scheme (JCS) evidence within [[Provider capabilities]]. JCS specifies deterministic serialization with numeric, string and property-order rules.

### Ours vs theirs

It does not define the report's manifest envelope, exclusion of its own hash, timestamp treatment or causal attribution from manifest differences. Canonical recorded evidence cannot guarantee repeated remote behavior. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It does not define the report's manifest envelope, exclusion of its own hash, timestamp treatment or causal attribution from manifest differences. Canonical recorded evidence cannot guarantee repeated remote behavior.

Related source identities: [[wright2022jsonschema|LIT-068]], [[gem536-bug-anthropic-api-works-via-direct-v1-messages-call-but-openclaw|LIT-536]].
