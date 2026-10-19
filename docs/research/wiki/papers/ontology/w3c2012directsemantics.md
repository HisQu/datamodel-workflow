---
key: w3c2012directsemantics
aliases: ["LIT-026"]
lit_ids: ["LIT-026"]
status: skimmed
relevance: core
dmw: ["P-11", "D-9", "D-15", "V-8"]
read: "§2.5 Inference Problems"
evidence_scope: "§2.5 Inference Problems; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: standard
tags: ["ontology"]
---
<!-- meta -->
# OWL 2 Web Ontology Language Direct Semantics (Second Edition)

**Boris Motik, Peter F. Patel-Schneider, Bernardo Cuenca Grau, Ian Horrocks, Bijan Parsia, Uli Sattler** · W3C; exact Recommendation/Note/draft status retained in fullcitation · 2012

**Full citation:** Boris Motik, Peter F. Patel-Schneider and Bernardo Cuenca Grau, editors; Ian Horrocks, Bijan Parsia and Uli Sattler, contributors. *OWL 2 Web Ontology Language Direct Semantics (Second Edition)*. W3C Recommendation, 2012-12-11. [Official text](https://www.w3.org/TR/owl2-direct-semantics/); [dated version](https://www.w3.org/TR/2012/REC-owl2-direct-semantics-20121211/). Identity/URLs: verified. Claim-support verdict: **partly**.

Primary evidence: [source 1](https://www.w3.org/TR/owl2-direct-semantics/) · [source 2](https://www.w3.org/TR/2012/REC-owl2-direct-semantics-20121211/)

Stable key: `w3c2012directsemantics` · LIT aliases: LIT-026 · Area: `ontology`
<!-- /meta -->

## Claims

Origin: [LIT-026 in the completed audit](../../../literature/kg-agents-and-ontology-retrieval.md#lit-026--owl-2-direct-semantics). Report: [supplied original](../../../2026-10-20-gpt6-pro/ontology-lookup.md). Identity: verified. Source-bundle support: **partly**. Audit checked: **2026-10-19**.

**Audit citation:** Boris Motik, Peter F. Patel-Schneider and Bernardo Cuenca Grau, editors; Ian Horrocks, Bijan Parsia and Uli Sattler, contributors. *OWL 2 Web Ontology Language Direct Semantics (Second Edition)*. W3C Recommendation, 2012-12-11. [Official text](https://www.w3.org/TR/owl2-direct-semantics/); [dated version](https://www.w3.org/TR/2012/REC-owl2-direct-semantics-20121211/). Identity/URLs: verified. Claim-support verdict: **partly**.

- CL-ONTO-038 — **yes**: separate consistency and newly unsatisfiable-class checks are justified; unknown explicit values do not automatically mean inconsistency.
- CL-ONTO-039 — **partly**: the report's flat `entailed / compatible / owl_inconsistent / shacl_violation / unknown_due_to_open_world` status list mixes independent dimensions. A result may be OWL-consistent and SHACL-nonconformant. Open-world semantics and engine timeout/unsupported features also need different reasons.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Direct Semantics defines OWL 2 consistency, entailment and class-expression satisfiability. An ontology is consistent if it has a model; a class expression is satisfiable if some model gives it a nonempty extension. A consistent ontology can contain an unsatisfiable named class. These distinctions constrain what a deterministic validation endpoint may claim. Relevant evidence: §2.5, Inference Problems.

## For DMW

Design references: `P-11`, `D-9`, `D-15`, `V-8`. Topic: [[Ontology lookup]].

Direct Semantics defines OWL 2 consistency, entailment and class-expression satisfiability. An ontology is consistent if it has a model; a class expression is satisfiable if some model gives it a nonempty extension. A consistent ontology can contain an unsatisfiable named class. These distinctions constrain what a deterministic validation endpoint may claim. Relevant evidence: §2.5, Inference Problems.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-ONTO-09 — agrees with the design.** Johannes wants inconsistency blocked, while processes P-3 already puts SHACL, consistency, competency questions and unsatisfiable classes behind built-in checks. **Suggestion:** reuse that engine for proposed assertions and change sets instead of implementing reasoning inside an LLM (LIT-016, LIT-026).

- **REC-ONTO-11 — new idea not yet covered.** The report's single status loses independent results. **Suggestion:** return separate identifier, entailment, consistency, class-satisfiability and SHACL fields, plus `not_run`, timeout and unsupported-feature reasons; target selection must be explicit (LIT-016, LIT-026).

## Open questions

Evidence gap: Direct Semantics defines OWL 2 consistency, entailment and class-expression satisfiability. An ontology is consistent if it has a model; a class expression is satisfiable if some model gives it a nonempty extension. A consistent ontology can contain an unsatisfiable named class. These distinctions constrain what a deterministic validation endpoint may claim. Relevant evidence: §2.5, Inference Problems.

Reading status: **skimmed**. Coverage: §2.5 Inference Problems. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-026 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Reuse LIT-026: Boris Motik, Peter F. Patel-Schneider and Bernardo Cuenca Grau, editors; Ian Horrocks, Bijan Parsia and Uli Sattler, contributors. OWL 2 Direct Semantics (Second Edition). W3C Recommendation, 2012-12-11.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Domain/range infer types; missing explicit declarations do not by themselves mean forbidden use. Absence of an inferred disjointness proof does not establish compatibility. Consistency, class satisfiability and entailment are separate checks.

### Checks, version and read scope

Class/property axiom semantics and §2.5 reopened.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-010"></a>GEM-CL-ONTO-010 | **no** | One-to-one cross-ontology assignment does not justify forbidding several document mentions from mapping to the same class. This is an incompatible task transfer. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-026](https://www.w3.org/TR/owl2-direct-semantics/) |
| <a id="gem-cl-onto-024"></a>GEM-CL-ONTO-024 | **yes** | OWL inference and SHACL validation are different checks. Concrete candidate graphs need data, shapes, targets and inference configuration. | [LIT-016](https://www.w3.org/TR/shacl/), [LIT-026](https://www.w3.org/TR/owl2-direct-semantics/), [LIT-189](https://www.knowledgegraphnavigator.com/languages/shacl/), [LIT-238](https://github.com/RDFLib/pySHACL) |
| <a id="gem-cl-onto-025"></a>GEM-CL-ONTO-025 | **no** | Domain/range and inherited property relevance are not closed lists of permitted predicates. A domain/range mismatch need not be an OWL inconsistency. | [LIT-016](https://www.w3.org/TR/shacl/), [LIT-026](https://www.w3.org/TR/owl2-direct-semantics/) |
| <a id="gem-cl-onto-026"></a>GEM-CL-ONTO-026 | **no** | No explicit disjointness proof does not entail compatibility. A Boolean-only tool result loses unknown, unsupported, timeout and not-run states. | [LIT-026](https://www.w3.org/TR/owl2-direct-semantics/), [LIT-251](https://www.w3.org/TR/owl2-profiles/) |
| <a id="gem-cl-onto-093"></a>GEM-CL-ONTO-093 | **no** | A shortest asserted subclass path is not a general explanation of OWL entailment or consistency. Inherited properties, restrictions and shape targets need distinct evidence bases. | [LIT-026](https://www.w3.org/TR/owl2-direct-semantics/), [LIT-251](https://www.w3.org/TR/owl2-profiles/) |
| <a id="gem-cl-onto-103"></a>GEM-CL-ONTO-103 | **no** | Taxonomic cycles, missing domains or cosine similarity are not automatically logical inconsistencies. Pitfalls, policy checks, unsatisfiable classes and consistency require separate results. | [LIT-026](https://www.w3.org/TR/owl2-direct-semantics/), [LIT-239](https://oops.linkeddata.es/) |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Class/property axiom semantics and §2.5 reopened.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for OWL 2 Web Ontology Language Direct Semantics (Second Edition) evidence within [[Ontology lookup]]. Domain/range infer types; missing explicit declarations do not by themselves mean forbidden use.

### Ours vs theirs

Domain/range infer types; missing explicit declarations do not by themselves mean forbidden use. Absence of an inferred disjointness proof does not establish compatibility. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Domain/range infer types; missing explicit declarations do not by themselves mean forbidden use. Absence of an inferred disjointness proof does not establish compatibility.

Related source identities: [[w3c2017shaclcluster|LIT-016]], [[gem182-open-ontologies-preprint|LIT-182]], [[gem189-knowledge-graph-navigator-shacl-guide|LIT-189]], [[gem238-pyshacl|LIT-238]], [[gem239-oops|LIT-239]], [[gem251-owl-2-profiles|LIT-251]].
