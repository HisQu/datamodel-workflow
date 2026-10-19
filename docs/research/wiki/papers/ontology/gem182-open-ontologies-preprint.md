---
key: "gem182-open-ontologies-preprint"
aliases: ["LIT-182"]
lit_ids: ["LIT-182"]
status: "skimmed"
read: "Full HTML, §§3–7, Tables 1–6, especially limitations; abstract and PDF opened separately."
evidence_scope: "Full HTML, §§3–7, Tables 1–6, especially limitations; abstract and PDF opened separately.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "paper"
tags: ["ontology"]
---
<!-- meta -->
# Open Ontologies: Tool-Augmented Ontology Engineering with Stable Matching Alignment

**Fabio Rovai** | arXiv preprint | 2026

**Full citation:** Fabio Rovai. Open Ontologies: Tool-Augmented Ontology Engineering with Stable Matching Alignment. arXiv:2605.09184v1, 2026-05-09; preprint, no publisher venue verified.

No local open-access PDF recorded; this may be a document or software source. | https://arxiv.org/html/2605.09184v1

Key: `gem182-open-ontologies-preprint` | Area: `ontology` | Type: `paper`

LIT IDs: LIT-182

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2026-05-09",
  "identity_verified": true,
  "summary": "The preprint reports an ontology-tool experiment and lexical alignment ablations. Its raw-file condition uses file-reading subagents, one model and single runs. The alignment ablation has mostly zero structural signals. Reasoning comparisons use unequal profiles. Its matching procedure is described as score sorting and mutual top selection, not a demonstrated Gale–Shapley implementation.",
  "claims": "| <a id=\"gem-cl-onto-002\"></a>GEM-CL-ONTO-002 | **yes** | Rovai reports F1 0.431 without a file, 0.323 with raw-file access and 0.717 through tools. These are author-reported single runs. | [LIT-182](https://arxiv.org/html/2605.09184v1) |\n| <a id=\"gem-cl-onto-003\"></a>GEM-CL-ONTO-003 | **partly** | Nine ontologies/five types agree. The original benchmark has 2,771 axioms; Rovai says 3,042. Dataset/version reconciliation is absent. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-183](https://arxiv.org/html/2512.05594v1) |\n| <a id=\"gem-cl-onto-004\"></a>GEM-CL-ONTO-004 | **partly** | The 7.5–1,633× timing ratios are printed. They compare different inference profiles and outputs, so are not equivalent-work DL speedups. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-242](https://www.cs.ox.ac.uk/isg/tools/HermiT/) |\n| <a id=\"gem-cl-onto-005\"></a>GEM-CL-ONTO-005 | **partly** | Rust/Oxigraph and the historical tool counts are documented. Current tools depend on revision and optional build features; complete DL support is not established by those counts. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-187](https://news.ycombinator.com/item?id=47356390), [LIT-201](https://skillsllm.com/skill/open-ontologies), [LIT-228](https://github.com/fabio-rovai/open-ontologies) |\n| <a id=\"gem-cl-onto-006\"></a>GEM-CL-ONTO-006 | **yes** | Rovai’s Anatomy P/R/F1 is 0.963/0.733/0.832. This is alignment, not mention annotation. | [LIT-182](https://arxiv.org/html/2605.09184v1) |\n| <a id=\"gem-cl-onto-007\"></a>GEM-CL-ONTO-007 | **yes** | Rovai’s Conference R/F1 is 0.320/0.438. Low lexical overlap is a stated limitation. | [LIT-182](https://arxiv.org/html/2605.09184v1) |\n| <a id=\"gem-cl-onto-008\"></a>GEM-CL-ONTO-008 | **partly** | The under-0.004 weight effect is an Anatomy ablation with mostly zero structural signals; it is not a general structural-retrieval result. | [LIT-182](https://arxiv.org/html/2605.09184v1) |\n| <a id=\"gem-cl-onto-009\"></a>GEM-CL-ONTO-009 | **no** | Calling the described matching implementation Gale–Shapley is unsupported by its score-sorting/mutual-top description. | [LIT-182](https://arxiv.org/html/2605.09184v1) |\n| <a id=\"gem-cl-onto-010\"></a>GEM-CL-ONTO-010 | **no** | One-to-one cross-ontology assignment does not justify forbidding several document mentions from mapping to the same class. This is an incompatible task transfer. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-026](https://www.w3.org/TR/owl2-direct-semantics/) |\n| <a id=\"gem-cl-onto-011\"></a>GEM-CL-ONTO-011 | **not verifiable** | Thresholds 0.75–0.80 and a 0.85 label penalty are not calibrated for DMW annotation or duplicate rejection. | [LIT-182](https://arxiv.org/html/2605.09184v1) |\n| <a id=\"gem-cl-onto-012\"></a>GEM-CL-ONTO-012 | **partly** | The study reports raw-syntax errors. It does not measure attention overload causally; the raw condition used file-reading subagents rather than a controlled prompt. | [LIT-182](https://arxiv.org/html/2605.09184v1) |\n| <a id=\"gem-cl-onto-052\"></a>GEM-CL-ONTO-052 | **no** | Oxigraph, OWL RL, partial tableaux and full DL reasoners cannot be interchanged as one complete consistency gate. Profile/feature coverage must be explicit. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-228](https://github.com/fabio-rovai/open-ontologies), [LIT-236](https://github.com/oxigraph/oxigraph), [LIT-242](https://www.cs.ox.ac.uk/isg/tools/HermiT/), [LIT-251](https://www.w3.org/TR/owl2-profiles/) |\n| <a id=\"gem-cl-onto-089\"></a>GEM-CL-ONTO-089 | **partly** | BERTMap uses tuned text representations; LogMap is lexical/logic-based. The quoted Conference scores are derivative comparisons in Rovai, not independently checked benchmark results. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-240](https://ernestojimenezruiz.github.io/publications/), [LIT-241](https://cdn.aaai.org/ojs/20510/20510-13-24523-1-2-20220628.pdf) |\n| <a id=\"gem-cl-onto-099\"></a>GEM-CL-ONTO-099 | **not verifiable** | Targets P≥0.92/0.96, MTR≤0.10, abstention≥0.85, F1≥0.70, CQ≥90%, LER≥0.40 and 100% after four repairs are unvalidated DMW goals. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-198](https://ceur-ws.org/Vol-4246/llms4kgoe-6.pdf), [LIT-223](https://github.com/bio-ontology-research-group/aberowl2), [LIT-224](https://d-nb.info/1382528000/34) |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Full HTML, §§3–7, Tables 1–6, especially limitations; abstract and PDF opened separately.",
  "evidence_scope": "Full HTML, §§3–7, Tables 1–6, especially limitations; abstract and PDF opened separately.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-182 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Fabio Rovai. Open Ontologies: Tool-Augmented Ontology Engineering with Stable Matching Alignment. arXiv:2605.09184v1, 2026-05-09; preprint, no publisher venue verified.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The preprint reports an ontology-tool experiment and lexical alignment ablations. Its raw-file condition uses file-reading subagents, one model and single runs. The alignment ablation has mostly zero structural signals. Reasoning comparisons use unequal profiles. Its matching procedure is described as score sorting and mutual top selection, not a demonstrated Gale–Shapley implementation.

### Checks, version and read scope

Full HTML, §§3–7, Tables 1–6, especially limitations; abstract and PDF opened separately.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-002"></a>GEM-CL-ONTO-002 | **yes** | Rovai reports F1 0.431 without a file, 0.323 with raw-file access and 0.717 through tools. These are author-reported single runs. | [LIT-182](https://arxiv.org/html/2605.09184v1) |
| <a id="gem-cl-onto-003"></a>GEM-CL-ONTO-003 | **partly** | Nine ontologies/five types agree. The original benchmark has 2,771 axioms; Rovai says 3,042. Dataset/version reconciliation is absent. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-183](https://arxiv.org/html/2512.05594v1) |
| <a id="gem-cl-onto-004"></a>GEM-CL-ONTO-004 | **partly** | The 7.5–1,633× timing ratios are printed. They compare different inference profiles and outputs, so are not equivalent-work DL speedups. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-242](https://www.cs.ox.ac.uk/isg/tools/HermiT/) |
| <a id="gem-cl-onto-005"></a>GEM-CL-ONTO-005 | **partly** | Rust/Oxigraph and the historical tool counts are documented. Current tools depend on revision and optional build features; complete DL support is not established by those counts. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-187](https://news.ycombinator.com/item?id=47356390), [LIT-201](https://skillsllm.com/skill/open-ontologies), [LIT-228](https://github.com/fabio-rovai/open-ontologies) |
| <a id="gem-cl-onto-006"></a>GEM-CL-ONTO-006 | **yes** | Rovai’s Anatomy P/R/F1 is 0.963/0.733/0.832. This is alignment, not mention annotation. | [LIT-182](https://arxiv.org/html/2605.09184v1) |
| <a id="gem-cl-onto-007"></a>GEM-CL-ONTO-007 | **yes** | Rovai’s Conference R/F1 is 0.320/0.438. Low lexical overlap is a stated limitation. | [LIT-182](https://arxiv.org/html/2605.09184v1) |
| <a id="gem-cl-onto-008"></a>GEM-CL-ONTO-008 | **partly** | The under-0.004 weight effect is an Anatomy ablation with mostly zero structural signals; it is not a general structural-retrieval result. | [LIT-182](https://arxiv.org/html/2605.09184v1) |
| <a id="gem-cl-onto-009"></a>GEM-CL-ONTO-009 | **no** | Calling the described matching implementation Gale–Shapley is unsupported by its score-sorting/mutual-top description. | [LIT-182](https://arxiv.org/html/2605.09184v1) |
| <a id="gem-cl-onto-010"></a>GEM-CL-ONTO-010 | **no** | One-to-one cross-ontology assignment does not justify forbidding several document mentions from mapping to the same class. This is an incompatible task transfer. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-026](https://www.w3.org/TR/owl2-direct-semantics/) |
| <a id="gem-cl-onto-011"></a>GEM-CL-ONTO-011 | **not verifiable** | Thresholds 0.75–0.80 and a 0.85 label penalty are not calibrated for DMW annotation or duplicate rejection. | [LIT-182](https://arxiv.org/html/2605.09184v1) |
| <a id="gem-cl-onto-012"></a>GEM-CL-ONTO-012 | **partly** | The study reports raw-syntax errors. It does not measure attention overload causally; the raw condition used file-reading subagents rather than a controlled prompt. | [LIT-182](https://arxiv.org/html/2605.09184v1) |
| <a id="gem-cl-onto-052"></a>GEM-CL-ONTO-052 | **no** | Oxigraph, OWL RL, partial tableaux and full DL reasoners cannot be interchanged as one complete consistency gate. Profile/feature coverage must be explicit. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-228](https://github.com/fabio-rovai/open-ontologies), [LIT-236](https://github.com/oxigraph/oxigraph), [LIT-242](https://www.cs.ox.ac.uk/isg/tools/HermiT/), [LIT-251](https://www.w3.org/TR/owl2-profiles/) |
| <a id="gem-cl-onto-089"></a>GEM-CL-ONTO-089 | **partly** | BERTMap uses tuned text representations; LogMap is lexical/logic-based. The quoted Conference scores are derivative comparisons in Rovai, not independently checked benchmark results. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-240](https://ernestojimenezruiz.github.io/publications/), [LIT-241](https://cdn.aaai.org/ojs/20510/20510-13-24523-1-2-20220628.pdf) |
| <a id="gem-cl-onto-099"></a>GEM-CL-ONTO-099 | **not verifiable** | Targets P≥0.92/0.96, MTR≤0.10, abstention≥0.85, F1≥0.70, CQ≥90%, LER≥0.40 and 100% after four repairs are unvalidated DMW goals. | [LIT-182](https://arxiv.org/html/2605.09184v1), [LIT-198](https://ceur-ws.org/Vol-4246/llms4kgoe-6.pdf), [LIT-223](https://github.com/bio-ontology-research-group/aberowl2), [LIT-224](https://d-nb.info/1382528000/34) |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Full HTML, §§3–7, Tables 1–6, especially limitations; abstract and PDF opened separately.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Open Ontologies: Tool-Augmented Ontology Engineering with Stable Matching Alignment evidence within [[Ontology lookup]]. The preprint reports an ontology-tool experiment and lexical alignment ablations.

### Ours vs theirs

Its matching procedure is described as score sorting and mutual top selection, not a demonstrated Gale–Shapley implementation. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Its matching procedure is described as score sorting and mutual top selection, not a demonstrated Gale–Shapley implementation.

Related source identities: [[w3c2012directsemantics|LIT-026]], [[gem183-ontoaxiom|LIT-183]], [[gem187-open-ontologies-launch-post|LIT-187]], [[gem198-og-nsd|LIT-198]], [[gem201-skillsllm-listing|LIT-201]], [[gem223-aber-owl-2|LIT-223]], [[gem224-llms4ol-2025-overview|LIT-224]], [[gem228-open-ontologies-official-implementation|LIT-228]], [[gem236-oxigraph|LIT-236]], [[gem240-logmap|LIT-240]], [[gem241-bertmap|LIT-241]], [[gem242-hermit|LIT-242]], [[gem251-owl-2-profiles|LIT-251]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
