---
key: w3c2017shaclcluster
aliases: ["LIT-016"]
lit_ids: ["LIT-016"]
status: skimmed
relevance: core
dmw: ["P-11", "D-9", "D-15", "V-8"]
read: "SHACL §§2.1.3, 3 and constraint components; SHACL 1.2 draft status"
evidence_scope: "SHACL §§2.1.3, 3 and constraint components; SHACL 1.2 draft status; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: standard_cluster
tags: ["ontology"]
---
<!-- meta -->
# Shapes Constraint Language (SHACL) / SHACL 1.2 Core

**Holger Knublauch, Dimitris Kontokostas** · W3C; exact Recommendation/Note/draft status retained in fullcitation · 2017

**Full citation:** Holger Knublauch and Dimitris Kontokostas, editors. *Shapes Constraint Language (SHACL)*. W3C Recommendation, 2017-07-20. [Official text](https://www.w3.org/TR/shacl/); [dated version](https://www.w3.org/TR/2017/REC-shacl-20170720/). Current-development comparison: Holger Knublauch, Thomas Bergwinkl, Yousouf Taghzouti and Jesse Wright, editors, *SHACL 1.2 Core*, W3C Working Draft, 2026-10-14. [Draft](https://www.w3.org/TR/shacl12-core/). Identity/URLs: verified. Claim-support verdict: **partly**.

Primary evidence: [source 1](https://www.w3.org/TR/shacl/) · [source 2](https://www.w3.org/TR/2017/REC-shacl-20170720/) · [source 3](https://www.w3.org/TR/shacl12-core/)

Stable key: `w3c2017shaclcluster` · LIT aliases: LIT-016 · Area: `ontology`
<!-- /meta -->

## Claims

Origin: [LIT-016 in the completed audit](../../../literature/kg-agents-and-ontology-retrieval.md#lit-016--shacl-source-cluster). Report: [supplied original](../../../2026-10-20-gpt6-pro/ontology-lookup.md). Identity: verified. Source-bundle support: **partly**. Audit checked: **2026-10-19**.

**Audit citation:** Holger Knublauch and Dimitris Kontokostas, editors. *Shapes Constraint Language (SHACL)*. W3C Recommendation, 2017-07-20. [Official text](https://www.w3.org/TR/shacl/); [dated version](https://www.w3.org/TR/2017/REC-shacl-20170720/). Current-development comparison: Holger Knublauch, Thomas Bergwinkl, Yousouf Taghzouti and Jesse Wright, editors, *SHACL 1.2 Core*, W3C Working Draft, 2026-10-14. [Draft](https://www.w3.org/TR/shacl12-core/). Identity/URLs: verified. Claim-support verdict: **partly**.

- CL-ONTO-025 — **yes**: the report correctly recommends separate SHACL conformance and OWL consistency checks.
- CL-ONTO-026 — **no**: its natural-language-card discussion treats a SHACL target as a validation condition. A target alone does not demand a property, reject a value or establish a violation. Constraints do that after target selection.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

SHACL validates a data graph against a shapes graph and returns a validation report. Targets select focus nodes. Constraints then test those nodes and their values. OWL consistency and SHACL conformance are different questions. The opened SHACL 1.2 document is a draft and names the 2017 text as the latest Recommendation. Relevant evidence: SHACL §§2.1.3, 3 and constraint components.

## For DMW

Design references: `P-11`, `D-9`, `D-15`, `V-8`. Topic: [[Ontology lookup]].

OWL consistency and SHACL conformance are different questions.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-ONTO-06 — new idea not yet covered.** Property cards can explain relevance through explicit domain, inherited axioms, restrictions and shape paths. **Suggestion:** report the basis and asserted/inferred provenance; never describe the list as a closed list of allowed properties (LIT-013, LIT-016, LIT-018).

- **REC-ONTO-09 — agrees with the design.** Johannes wants inconsistency blocked, while processes P-3 already puts SHACL, consistency, competency questions and unsatisfiable classes behind built-in checks. **Suggestion:** reuse that engine for proposed assertions and change sets instead of implementing reasoning inside an LLM (LIT-016, LIT-026).

- **REC-ONTO-11 — new idea not yet covered.** The report's single status loses independent results. **Suggestion:** return separate identifier, entailment, consistency, class-satisfiability and SHACL fields, plus `not_run`, timeout and unsupported-feature reasons; target selection must be explicit (LIT-016, LIT-026).

## Open questions

Evidence gap: OWL consistency and SHACL conformance are different questions.

Reading status: **skimmed**. Coverage: SHACL §§2.1.3, 3 and constraint components; SHACL 1.2 draft status. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-016 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Reuse LIT-016: Holger Knublauch and Dimitris Kontokostas, editors. Shapes Constraint Language (SHACL). W3C Recommendation, 2017-07-20. Original audit also records SHACL 1.2 Core draft, 2026-10-14.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Conformance concerns the selected focus nodes and constraints. Empty targets can pass without checking the intended annotations. SHACL conformance is neither vocabulary completeness nor OWL consistency. Extra identifier and target-coverage checks need explicit contracts.

### Checks, version and read scope

2017 normative target, class, count and validation-report definitions reopened. Draft status comes from existing audit, not a new implementation assertion.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-024"></a>GEM-CL-ONTO-024 | **yes** | OWL inference and SHACL validation are different checks. Concrete candidate graphs need data, shapes, targets and inference configuration. | [LIT-016](https://www.w3.org/TR/shacl/), [LIT-026](https://www.w3.org/TR/owl2-direct-semantics/), [LIT-189](https://www.knowledgegraphnavigator.com/languages/shacl/), [LIT-238](https://github.com/RDFLib/pySHACL) |
| <a id="gem-cl-onto-025"></a>GEM-CL-ONTO-025 | **no** | Domain/range and inherited property relevance are not closed lists of permitted predicates. A domain/range mismatch need not be an OWL inconsistency. | [LIT-016](https://www.w3.org/TR/shacl/), [LIT-026](https://www.w3.org/TR/owl2-direct-semantics/) |
| <a id="gem-cl-onto-026"></a>GEM-CL-ONTO-026 | **no** | No explicit disjointness proof does not entail compatibility. A Boolean-only tool result loses unknown, unsupported, timeout and not-run states. | [LIT-026](https://www.w3.org/TR/owl2-direct-semantics/), [LIT-251](https://www.w3.org/TR/owl2-profiles/) |
| <a id="gem-cl-onto-079"></a>GEM-CL-ONTO-079 | **no** | SHACL/OWL checks alone do not guarantee zero unknown IRIs. Intended vocabulary membership and shape-target coverage need explicit checks; fresh individual IRIs must remain possible. | [LIT-016](https://www.w3.org/TR/shacl/), [LIT-226](https://arxiv.org/pdf/2404.17524), [LIT-238](https://github.com/RDFLib/pySHACL), [LIT-250](https://www.facebook.com/connecteddata/posts/open-ontologiesplan-a-change-to-a-production-ontology-see-every-consequence-befo/1575455027960192/) |
| <a id="gem-cl-onto-082"></a>GEM-CL-ONTO-082 | **yes** | The readable Connected Data post explicitly says raw-file and tool extraction reach parity, conflicting with the preprint advantage. Neither result was independently reproduced. | [LIT-250](https://www.facebook.com/connecteddata/posts/open-ontologiesplan-a-change-to-a-production-ontology-see-every-consequence-befo/1575455027960192/) |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is 2017 normative target, class, count and validation-report definitions reopened. Draft status comes from existing audit, not a new implementation assertion.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Shapes Constraint Language (SHACL) / SHACL 1.2 Core evidence within [[Ontology lookup]]. Conformance concerns the selected focus nodes and constraints.

### Ours vs theirs

Extra identifier and target-coverage checks need explicit contracts. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Extra identifier and target-coverage checks need explicit contracts.

Related source identities: [[w3c2012directsemantics|LIT-026]], [[gem189-knowledge-graph-navigator-shacl-guide|LIT-189]], [[gem226-capability-ontology-generation|LIT-226]], [[gem238-pyshacl|LIT-238]], [[gem250-connected-data-promotion|LIT-250]], [[gem251-owl-2-profiles|LIT-251]].

## R10 check (2026-10-29)

Specification defines graph validation and shapes. It does not ensure historical truth, RL compatibility or CQ completeness.

Reading scope: Specification abstract and validation overview.

[Claim audit](../../../literature/2026-10-29-r10-citation-audit.md#s38). Earlier report attributions remain historical.
