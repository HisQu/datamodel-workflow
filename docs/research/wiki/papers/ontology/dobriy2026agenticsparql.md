---
key: dobriy2026agenticsparql
aliases: ["LIT-006"]
lit_ids: ["LIT-006"]
status: skimmed
relevance: useful
dmw: ["P-11", "D-9", "D-15", "V-8"]
read: "§§3, 5–6; conclusion"
evidence_scope: "§§3, 5–6; conclusion; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: paper
tags: ["ontology"]
---
<!-- meta -->
# Agentic SPARQL: Evaluating SPARQL-MCP-powered Intelligent Agents on the Federated KGQA Benchmark

**Daniel Dobriy, Frederik Bauer, Amr Azzam, Debayan Banerjee, Axel Polleres** · arXiv preprint · 2026

**Full citation:** Daniel Dobriy, Frederik Bauer, Amr Azzam, Debayan Banerjee and Axel Polleres. *Agentic SPARQL: Evaluating SPARQL-MCP-powered Intelligent Agents on the Federated KGQA Benchmark*. arXiv:2603.06582, v2 dated 2026-04-09. The opened record lists initial submission 2026-01-20; retain that displayed metadata rather than infer a submission date from the identifier. No conference venue was verified. [Identity](https://arxiv.org/abs/2603.06582); [full text](https://arxiv.org/html/2603.06582v2). Identity/URLs: verified. Claim-support verdict: **yes**.

Primary evidence: [source 1](https://arxiv.org/abs/2603.06582) · [source 2](https://arxiv.org/html/2603.06582v2)

Stable key: `dobriy2026agenticsparql` · LIT aliases: LIT-006 · Area: `ontology`
<!-- /meta -->

## Claims

Origin: [LIT-006 in the completed audit](../../../literature/kg-agents-and-ontology-retrieval.md#lit-006--agentic-sparql). Report: [supplied original](../../../2026-10-20-gpt6-pro/ontology-lookup.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Daniel Dobriy, Frederik Bauer, Amr Azzam, Debayan Banerjee and Axel Polleres. *Agentic SPARQL: Evaluating SPARQL-MCP-powered Intelligent Agents on the Federated KGQA Benchmark*. arXiv:2603.06582, v2 dated 2026-04-09. The opened record lists initial submission 2026-01-20; retain that displayed metadata rather than infer a submission date from the identifier. No conference venue was verified. [Identity](https://arxiv.org/abs/2603.06582); [full text](https://arxiv.org/html/2603.06582v2). Identity/URLs: verified. Claim-support verdict: **yes**.

- CL-ONTO-013 — **yes**: endpoint discovery, schema exploration, federated querying, 5,814 runs and the non-monotonic benefit of schema detail are supported by §§3, 5–6 and the conclusion.

## Numbers

5,814 agent runs in the federated KGQA study; not DMW annotation experiments.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The study evaluates agents that discover endpoints, inspect schemas and formulate federated queries. It reports 5,814 runs. Detailed schema metadata did not consistently improve accuracy over higher-level descriptions. This supports selective metadata exposure in this benchmark. It does not show that detailed ontology axioms are unnecessary for DMW. The paper's protocol description is not a substitute for the MCP specification in LIT-021.

## For DMW

Design references: `P-11`, `D-9`, `D-15`, `V-8`. Topic: [[Ontology lookup]].

Detailed schema metadata did not consistently improve accuracy over higher-level descriptions. It does not show that detailed ontology axioms are unnecessary for DMW. The paper's protocol description is not a substitute for the MCP specification in LIT-021.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-ONTO-01 — agrees with the design.** Processes P-11 already defines iterative lookup as a versioned skill using search, term cards, bounded slices and usage reads. **Suggestion:** test and refine that skill before adding a separate ontology-agent subsystem (LIT-001–007).

## Open questions

Evidence gap: Detailed schema metadata did not consistently improve accuracy over higher-level descriptions. It does not show that detailed ontology axioms are unnecessary for DMW. The paper's protocol description is not a substitute for the MCP specification in LIT-021.

Reading status: **skimmed**. Coverage: §§3, 5–6; conclusion. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
