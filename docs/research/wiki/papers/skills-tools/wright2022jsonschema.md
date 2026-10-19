---
key: wright2022jsonschema
aliases: ["LIT-068"]
lit_ids: ["LIT-068"]
status: skimmed
relevance: useful
dmw: ["P-2", "P-4", "P-6", "P-8", "P-10", "CN-8"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: standard_cluster
tags: ["skills-tools"]
---
<!-- meta -->
# JSON Schema: A Media Type for Describing JSON Documents

**Austin Wright, Henry Andrews, Ben Hutton, Greg Dennis** · Official publisher material; see fullcitation · 2022

**Full citation:** Austin Wright (editor), Henry Andrews (editor), Ben Hutton (editor), and Greg Dennis. *JSON Schema: A Media Type for Describing JSON Documents*, `draft-bhutton-json-schema-01`, **16 June 2022**, intended status Informational, Internet-Draft. JSON Schema / IETF draft publication. Cluster includes the JSON Schema specification index and Draft 2020-12 release page. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

Primary evidence: [source 1](https://json-schema.org/draft/2020-12/json-schema-core) · [source 2](https://json-schema.org/draft/2020-12) · [source 3](https://json-schema.org/specification)

Stable key: `wright2022jsonschema` · LIT aliases: LIT-068 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-068 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-068--json-schema-draft-2020-12). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Austin Wright (editor), Henry Andrews (editor), Ben Hutton (editor), and Greg Dennis. *JSON Schema: A Media Type for Describing JSON Documents*, `draft-bhutton-json-schema-01`, **16 June 2022**, intended status Informational, Internet-Draft. JSON Schema / IETF draft publication. Cluster includes the JSON Schema specification index and Draft 2020-12 release page. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

- **C-SKILL-019 — yes:** The report's current-dialect claim is supported. The MCP default comes from MCP's own rules, not from JSON Schema imposing itself on every protocol.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The release name is 2020-12, while the opened editorial publication is dated June 2022. The official index still calls 2020-12 current. JSON Schema describes data structure and validation, with separate Core and Validation documents. It is not an IETF Standards Track RFC and does not enforce file or process capabilities. Generating DMW types, forms and validators from one schema is a proposed implementation strategy. [Core](https://json-schema.org/draft/2020-12/json-schema-core), [Index](https://json-schema.org/specification)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

It is not an IETF Standards Track RFC and does not enforce file or process capabilities. Generating DMW types, forms and validators from one schema is a proposed implementation strategy. [Core](https://json-schema.org/draft/2020-12/json-schema-core), [Index](https://json-schema.org/specification)

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-04 · Internal tool contract — design differs.** The report proposes `tool.json`, JSON Schema and multi-file artifacts; P-2 specifies one script with a TOML header and closed value kinds. **Suggestion:** derive any MCP schemas from the approved DMW interface first; treat a new manifest or multi-file item format as a separate proposal for Johannes. [P-2](../../../../components/processes.md#p-2--tools-are-versioned-items-one-script-with-a-declared-interface), [Content D-3](../../../../components/content.md#d-3--items-files-and-stable-ids), LIT-066 and LIT-068.

- **REC-SKILL-20 · Schema and output safety — agrees with the design, with added controls.** DMW specifies schemas and bounded outputs. **Suggestion:** reject unresolved network `$ref`s by default, bound validation complexity and stdout/stderr, and render control characters inert before terminal or UI display. [MCP quality](../../../../components/mcp-endpoint.md#quality), [P-6](../../../../components/processes.md#p-6--the-tool-run), LIT-067, LIT-068 and LIT-075.

## Open questions

Evidence gap: It is not an IETF Standards Track RFC and does not enforce file or process capabilities. Generating DMW types, forms and validators from one schema is a proposed implementation strategy. [Core](https://json-schema.org/draft/2020-12/json-schema-core), [Index](https://json-schema.org/specification)

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-068 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Austin Wright, Henry Andrews, Ben Hutton and Greg Dennis. JSON Schema Core, draft-bhutton-json-schema-01, 16 June 2022. [Source](https://json-schema.org/draft/2020-12/json-schema-core)

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

Schema composition does not prevent an envelope containing separate contracts.

### Checks, version and read scope

Schema composition does not prevent an envelope containing separate contracts.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-57 — no.** *Section 3: plain JSON Schema cannot express separate input/output contracts in one envelope.* JSON Schema can describe an object containing both schemas; LIT-068 does not impose that limitation. It simply supplies no process sandbox.

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Schema composition does not prevent an envelope containing separate contracts.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for JSON Schema: A Media Type for Describing JSON Documents evidence within [[Skills MCP and sandboxing]]. Schema composition does not prevent an envelope containing separate contracts.

### Ours vs theirs

Schema composition does not prevent an envelope containing separate contracts. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Schema composition does not prevent an envelope containing separate contracts.


## Gemini report attribution: LIT-068 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Austin Wright; Henry Andrews; Ben Hutton, editors; Greg Dennis. *JSON Schema Draft 2020-12*. Publisher/platform: json-schema.org. JSON Schema Core, editorial publication 2022-06-16; dialect 2020-12; reused original source identity. Retrieved/checked 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The actual meta-schema is reachable. The report's JSON schema parses and passes Draft202012Validator.check_schema. A fictional minimal instance with empty limits, modalities, capabilities and pricing also passes. Syntax and dialect compliance do not establish the report's promised mandatory evidence or hash semantics.

### Checks, version and read scope

** Official meta-schema and local in-memory validation of the captured schema; no code/report edits.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-62 | RFC 8785 plus SHA-256 defines the proposed deduplicated manifest. | partly | LIT-113, LIT-068. Canonicalization is real. Exclusion of manifest_hash, timestamp handling, semantic identity and storage envelope remain unspecified. |
| GEM-CL-CAP-64 | The provided manifest schema is syntactically valid Draft 2020-12. | yes | LIT-068. Parsed and checked in memory with Draft202012Validator.check_schema. |
| GEM-CL-CAP-65 | The schema enforces complete first-class evidence for every resolved capability and limit. | no | LIT-068. A fictional minimal instance with empty limits/modalities/capabilities/pricing validates. Most nested facts are optional; some quirk booleans lack provenance. |

### Numbers and setup limits

The report's JSON schema parses and passes Draft202012Validator.check_schema.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for JSON Schema: A Media Type for Describing JSON Documents evidence within [[Provider capabilities]]. The actual meta-schema is reachable.

### Ours vs theirs

A fictional minimal instance with empty limits, modalities, capabilities and pricing also passes. Syntax and dialect compliance do not establish the report's promised mandatory evidence or hash semantics. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? A fictional minimal instance with empty limits, modalities, capabilities and pricing also passes. Syntax and dialect compliance do not establish the report's promised mandatory evidence or hash semantics.

Related source identities: [[rundgren2020jcs|LIT-113]].
