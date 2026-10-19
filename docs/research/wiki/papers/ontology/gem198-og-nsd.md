---
key: "gem198-og-nsd"
aliases: ["LIT-198"]
lit_ids: ["LIT-198"]
status: "skimmed"
read: "Architecture, repair-policy Tables 3–7 and limitations."
evidence_scope: "Architecture, repair-policy Tables 3–7 and limitations.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "paper"
tags: ["ontology"]
---
<!-- meta -->
# OG-NSD: Neuro-Symbolic Ontology Drafting from Natural-Language Requirements

**Efstratios Skaperdas, Kristi Cami, Nick Bassiliades** | LLMs4KGOE at ESWC 2026, CEUR-WS 4246, paper 6 | 2026

**Full citation:** Efstratios Skaperdas, Kristi Cami and Nick Bassiliades. OG-NSD: Neuro-Symbolic Ontology Drafting from Natural-Language Requirements. LLMs4KGOE at ESWC 2026, CEUR-WS 4246, paper 6; workshop 2026-05-11, PDF publication stamp 2026-08-26.

No local open-access PDF recorded; this may be a document or software source. | https://ceur-ws.org/Vol-4246/llms4kgoe-6.pdf

Key: `gem198-og-nsd` | Area: `ontology` | Type: `paper`

LIT IDs: LIT-198

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "This pilot combines drafting with SHACL, optional DL reasoning and competency queries. Repair is not uniformly beneficial. The low-temperature baseline has higher F1 than the best iterative configuration; aggressive policies cause graph growth and failures. Operational token totals are reconstructed estimates, not complete API measurements.",
  "claims": "| <a id=\"gem-cl-onto-046\"></a>GEM-CL-ONTO-046 | **yes** | OG-NSD combines drafting, SHACL, optional DL checks, competency questions and structured repair feedback. | [LIT-198](https://ceur-ws.org/Vol-4246/llms4kgoe-6.pdf) |\n| <a id=\"gem-cl-onto-047\"></a>GEM-CL-ONTO-047 | **no** | OG-NSD does not show repair uniformly beating one-shot drafting: baseline F1 0.4769 exceeds the best iterative 0.3427; aggressive repair can collapse quality. | [LIT-198](https://ceur-ws.org/Vol-4246/llms4kgoe-6.pdf) |\n| <a id=\"gem-cl-onto-048\"></a>GEM-CL-ONTO-048 | **no** | The claimed universal zero-critical-before-stop gate is not OG-NSD’s only stop policy; it explicitly tests max-iteration and unstable repair exits. | [LIT-198](https://ceur-ws.org/Vol-4246/llms4kgoe-6.pdf) |\n| <a id=\"gem-cl-onto-096\"></a>GEM-CL-ONTO-096 | **not verifiable** | Two empty searches and t−2 oscillation are proposed heuristics. No cited study calibrates those rules for DMW. | [LIT-198](https://ceur-ws.org/Vol-4246/llms4kgoe-6.pdf), [LIT-217](https://journals.sagepub.com/doi/10.3233/FAIA251009) |\n| <a id=\"gem-cl-onto-099\"></a>GEM-CL-ONTO-099 | **not verifiable** | Targets P≥0.92/0.96, MTR≤0.10, abstention≥0.85, F1≥0.70, CQ≥90%, LER≥0.40 and 100% after four repairs are unvalidated DMW goals. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-198](https://ceur-ws.org/Vol-4246/llms4kgoe-6.pdf), [LIT-223](https://github.com/bio-ontology-research-group/aberowl2), [LIT-224](https://d-nb.info/1382528000/34) |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Architecture, repair-policy Tables 3–7 and limitations.",
  "evidence_scope": "Architecture, repair-policy Tables 3–7 and limitations.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-198 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Efstratios Skaperdas, Kristi Cami and Nick Bassiliades. OG-NSD: Neuro-Symbolic Ontology Drafting from Natural-Language Requirements. LLMs4KGOE at ESWC 2026, CEUR-WS 4246, paper 6; workshop 2026-05-11, PDF publication stamp 2026-08-26.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

This pilot combines drafting with SHACL, optional DL reasoning and competency queries. Repair is not uniformly beneficial. The low-temperature baseline has higher F1 than the best iterative configuration; aggressive policies cause graph growth and failures. Operational token totals are reconstructed estimates, not complete API measurements.

### Checks, version and read scope

Architecture, repair-policy Tables 3–7 and limitations.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-046"></a>GEM-CL-ONTO-046 | **yes** | OG-NSD combines drafting, SHACL, optional DL checks, competency questions and structured repair feedback. | [LIT-198](https://ceur-ws.org/Vol-4246/llms4kgoe-6.pdf) |
| <a id="gem-cl-onto-047"></a>GEM-CL-ONTO-047 | **no** | OG-NSD does not show repair uniformly beating one-shot drafting: baseline F1 0.4769 exceeds the best iterative 0.3427; aggressive repair can collapse quality. | [LIT-198](https://ceur-ws.org/Vol-4246/llms4kgoe-6.pdf) |
| <a id="gem-cl-onto-048"></a>GEM-CL-ONTO-048 | **no** | The claimed universal zero-critical-before-stop gate is not OG-NSD’s only stop policy; it explicitly tests max-iteration and unstable repair exits. | [LIT-198](https://ceur-ws.org/Vol-4246/llms4kgoe-6.pdf) |
| <a id="gem-cl-onto-096"></a>GEM-CL-ONTO-096 | **not verifiable** | Two empty searches and t−2 oscillation are proposed heuristics. No cited study calibrates those rules for DMW. | [LIT-198](https://ceur-ws.org/Vol-4246/llms4kgoe-6.pdf), [LIT-217](https://journals.sagepub.com/doi/10.3233/FAIA251009) |
| <a id="gem-cl-onto-099"></a>GEM-CL-ONTO-099 | **not verifiable** | Targets P≥0.92/0.96, MTR≤0.10, abstention≥0.85, F1≥0.70, CQ≥90%, LER≥0.40 and 100% after four repairs are unvalidated DMW goals. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-198](https://ceur-ws.org/Vol-4246/llms4kgoe-6.pdf), [LIT-223](https://github.com/bio-ontology-research-group/aberowl2), [LIT-224](https://d-nb.info/1382528000/34) |

### Numbers and setup limits

The low-temperature baseline has higher F1 than the best iterative configuration; aggressive policies cause graph growth and failures. Operational token totals are reconstructed estimates, not complete API measurements.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for OG-NSD: Neuro-Symbolic Ontology Drafting from Natural-Language Requirements evidence within [[Ontology lookup]]. The low-temperature baseline has higher F1 than the best iterative configuration; aggressive policies cause graph growth and failures.

### Ours vs theirs

Repair is not uniformly beneficial. Operational token totals are reconstructed estimates, not complete API measurements. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Repair is not uniformly beneficial. Operational token totals are reconstructed estimates, not complete API measurements.

Related source identities: [[gem182-open-ontologies-preprint|LIT-182]], [[gem217-active-learning-of-el-terminologies|LIT-217]], [[gem223-aber-owl-2|LIT-223]], [[gem224-llms4ol-2025-overview|LIT-224]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
