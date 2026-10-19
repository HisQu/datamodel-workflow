# Historical text normalisation: verified literature

## Scope, date and counting rules

Checked on **2026-10-19 UTC**, also **2026-10-19 Europe/Berlin**. The original [vector-search report](../2026-10-20-gpt6-pro/vector-search.md) and several design documents are labelled 2026-10-20. Their later labels are not evidence that tomorrow's claims have been checked. The full report was read. The embedding and index sources are in [embeddings-and-vector-indexes.md](embeddings-and-vector-indexes.md).

This file covers historical spelling normalisation, abbreviation expansion, OCR errors and the limits of evidence for medieval Latin. They are separate problems. It resolves the report's three historical-normalisation references and adds primary Latin/OCR/encoding context. No original text, report, specification or implementation was changed. No corpus records were accessed and no normalisation or retrieval experiment was run.

Each source has one bounded claim bundle, C-055–C-059 or C-160–C-162. Added sources are labelled as context rather than retroactively attributed to the report. Engineering claims are C-NORM-01–08. Every claim bundle has one verdict; bibliography metadata and recommendations are not counted again. All working URLs below were opened and relevant text read. Identity verification and claim support are distinct.

**Counts for this file:** 8 entries; 8 verified source identities and working primary URLs; source-bundle verdicts: **yes 7, partly 1, no 0, not verifiable 0**. All 16 claim bundles: **yes 8, partly 3, no 0, not verifiable 5**.

**Combined counts for both assigned files:** 33 entries; 33 verified identities with working primary URLs; source-bundle verdicts: **yes 28, partly 5, no 0, not verifiable 0**. All 56 claim bundles: **yes 31, partly 13, no 0, not verifiable 12**. These are exhaustive, non-overlapping counts for the explicitly listed claim bundles, not counts of sentences or citation repetitions. Used IDs: LIT-030–059 and LIT-160–162.

## Verified source register

### LIT-055 · Large-scale historical normalisation comparison

**Citation:** Marcel Bollmann. “A Large-Scale Comparison of Historical Text Normalization Systems.” NAACL-HLT 2019, Volume 1: Long and Short Papers, ACL, pp. 3885–3898, June 2019. DOI: 10.18653/v1/N19-1389. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The [publisher record](https://aclanthology.org/N19-1389/) and [full paper](https://aclanthology.org/N19-1389.pdf) compare rule-based, distance-based, statistical translation and neural approaches, including effects of training-data size and evaluation method. Table 1 covers English, German, Hungarian, Icelandic, Spanish, Portuguese, Slovene and Swedish. Latin is absent. The study cautions against simple universal rankings drawn across different datasets. Its task is mapping historical word forms to normalised forms, not comparing sentence encoders on abbreviated Latin passages. This distinction limits transfer to DMW retrieval.

**C-055 — yes:** The report's claims that the study compares methods across eight languages and that normalisation has no simple universal winner are supported. It does not demonstrate that DMW's expansion stage improves retrieval, or that dictionary-first is always the most accurate method.

### LIT-056 · Contextual historical normalisation

**Citation:** Peter Makarov and Simon Clematide. “Semi-supervised Contextual Historical Text Normalization.” Proceedings of the 58th Annual Meeting of the Association for Computational Linguistics, ACL, pp. 7284–7295, July 2020. DOI: 10.18653/v1/2020.acl-main.650. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The [publisher record](https://aclanthology.org/2020.acl-main.650/) and [full paper](https://aclanthology.org/2020.acl-main.650.pdf) describe a generative normalisation model using a target-side language model for context and unlabeled historical text. Section 5 evaluates eight historical datasets. The paper addresses the limits of word-isolated, fully supervised normalisation and can reduce manual normalisation requirements at comparable accuracy. It is evidence for considering contextual ambiguity. It is not a validation of LLM expansion, a confidence score for Latin abbreviations, or a historical sentence-retrieval benchmark. “Recent” in the report should be replaced with the actual 2020 date.

**C-056 — yes:** The report correctly attributes context sensitivity and limitations of word-isolated normalisation to this work. Its suggested deterministic-rules-then-LLM production pipeline is an inference, not the method evaluated here.

### LIT-057 · Medieval-charter classification and normalisation

**Citation:** Florian Atzenhofer-Baumgartner and Tamás Kovács. “Is text normalization relevant for classifying medieval charters?” arXiv:2408.16446, v1 2024-08-29; v2 2025-07-23. Author-deposited preprint. The record identifies a version of record in LNCS 15178, DOI 10.1007/978-3-031-72440-4_12; publisher text could not be opened here. **Identity/URL:** verified through the preprint. **Checked:** 2026-10-19.

**Summary:** The [record](https://arxiv.org/abs/2408.16446) and [v2 full text](https://arxiv.org/html/2408.16446v2) study dating and locating Middle High German charters with traditional and transformer classifiers. The tested normalisation minimally improves locating and reduces dating accuracy. The study illustrates that normalisation can remove useful period/location signals. The arXiv notice distinguishes this deposit from the version of record. This is a classification result, not evidence about Early New High German or medieval Latin retrieval. The report names neither title nor authors at the relevant passage; this is a strong content match, not recovery of its hidden browsing marker.

**C-057 — yes:** The report's narrow claim that historical-German downstream classification has been tested with and without normalisation is supported. It gives a reason to measure downstream effects rather than equating normalisation accuracy with retrieval quality.

### LIT-058 · TEI abbreviation and editorial-choice encoding cluster

**Citation:** TEI Consortium. “choice,” “abbr” and “expan,” Guidelines for Electronic Text Encoding and Interchange, TEI P5 **4.12.0**, updated **2026-07-28**, revision **113e933e2**. Official specification pages. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The [choice](https://tei-c.org/release/doc/tei-p5-doc/en/html/ref-choice.html), [abbr](https://tei-c.org/release/doc/tei-p5-doc/en/html/ref-abbr.html) and [expan](https://tei-c.org/release/doc/tei-p5-doc/en/html/ref-expan.html) pages provide explicit representations of abbreviated and expanded readings. The expan examples include Latin and letters supplied within an expansion. The guidance requires documenting silent expansion as an editorial practice. This is relevant precedent for preserving alternative readings and recording editorial interventions. It is not a requirement to adopt TEI as DMW's internal data format and supplies no retrieval-performance measurement.

**C-058 — yes:** The report's original-plus-expanded, provenance-preserving proposal agrees with established editorial encoding practice. This is supplemental context, not an identifiable citation in the original report.

### LIT-059 · Post-OCR processing survey

**Citation:** Thi Tuyet Hai Nguyen, Adam Jatowt, Mickael Coustaty and Antoine Doucet. “Survey of Post-OCR Processing Approaches.” ACM Computing Surveys 54(6), Article 124, 37 pages, July 2021. DOI: 10.1145/3453476. Author spelling follows the opened paper. **Identity/URL:** verified through the author-hosted full paper. **Checked:** 2026-10-19.

**Summary:** The [author-hosted paper](https://adammo12.github.io/adamjatowt/cs21.pdf) reviews post-OCR correction and its effects on retrieval and NLP. It discusses correction approaches, resources, character/word error rates and downstream evaluation. Historical OCR can be difficult because of print quality, layout and fonts. These are recognition errors, which differ from legitimate historical orthography and deliberate abbreviations. The survey's cited numerical effects belong to their individual experiments; this audit does not transfer them as DMW forecasts. The publisher DOI failed in this tool, while the full primary paper was accessible.

**C-059 — yes:** The report's general advice to measure preprocessing effects downstream has additional support in post-OCR research. OCR evidence is added context; the original report supplies no named OCR study or DMW OCR benchmark.

### LIT-160 · Historical-language evaluation includes medieval Latin

**Citation:** SIGTYP 2024 shared-task organisers: Oksana Dereza, Priya Rani, Atul Kr. Ojha, Adrian Doyle, Pádraic Moran and John P. McCrae. “Shared Task on Word Embedding Evaluation for Ancient and Historical Languages.” Official SIGTYP ST2024 repository, 2024 task; undated living README retrieved 2026-10-19. Names are the listed organisers, not a guessed paper author list. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The [official repository](https://github.com/sigtyp/ST2024) publishes historical-language evaluation data and procedures. Its table includes medieval Latin from 774 to the early fourteenth century. It distinguishes constrained and unconstrained settings and describes linguistic downstream evaluation. This shows that historical Latin embedding resources and evaluations do exist. Their word/linguistic tasks are not a direct ranking of the report's current sentence-retrieval shortlist on RG abbreviations. Availability does not establish that every dataset's licence or task is suitable for DMW reuse.

**C-160 — yes:** Supplemental check on the report's evidence-gap language: the narrow claim “no demonstrated winner for this DMW task” is defensible; the broader claim “historical Latin has no embedding evaluation” would be wrong.

### LIT-161 · Embeddings for semantic change in medieval Latin charters

**Citation:** Yifan Liu, Gelila Tilahun, Xinxiang Gao, Qianfeng Wen and Michael Gervers. “Comparative Analysis of Static and Contextual Embeddings for Analyzing Semantic Changes in Medieval Latin Charters.” arXiv:2410.09283v1, **2024-10-11**. Preprint; no publication venue is inferred. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The [record](https://arxiv.org/abs/2410.09283) and [v1 full text](https://arxiv.org/html/2410.09283v1) compare static and contextual embeddings using medieval Latin charters from DEEDS. The task is lexical semantic change across periods, not nearest-passage retrieval. Its methods and results show that historical context matters and that contextual representations can help the tested semantic-change analysis. The labelled-word evaluation is small and task-specific. It does not justify selecting a general sentence encoder, applying a fixed equivalence threshold, or assuming abbreviation expansion improves RG extraction.

**C-161 — yes:** Supplemental evidence narrows the report's claim of weak historical-Latin evidence: relevant empirical work exists, but it does not answer the proposed model/index decision directly.

### LIT-162 · Latin intertextuality retrieval, preliminary talk abstract

**Citation:** Martin Roček. “Intertextuality as a Retrieval Task: Benchmarking Text Reuse in Classical and Medieval Latin.” Second Exchange Meeting of SCOOP: International Network for Automated Text Recognition of Historical Sources, University of Vienna, **2026-09-08**, 12:00, 20-minute contribution. Official Indico programme and abstract. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The [official contribution page](https://indico.global/event/18380/contributions/160978/) describes comparisons of BM25, generic/Latin-specific embeddings, rank fusion and reranking on classical and medieval Latin text reuse. The speaker reports different winners across corpora and potential benefits of fusion and reranking. The page states that no presentation materials are available. The browser text-fetch tool failed, but a direct public HTTP retrieval returned 200 and the full programme/abstract was read in memory. This is primary evidence of a named research contribution and its claims, not a peer-reviewed or independently reproducible performance result.

**C-162 — partly:** The talk supplies directly relevant Latin retrieval activity before the actual check date and supports testing lexical/dense alternatives. Its claimed effectiveness cannot be verified from released runs or data here. It is new context, not an original report citation.

## Engineering claims, inferences and limits

All claim bundles below were checked on 2026-10-19. The source register supports general methods and cautions. It does not replace a DMW experiment.

| Claim ID | Exact report proposition or bounded claim bundle | Verdict | Evidence and limit |
|---|---|---|---|
| C-NORM-01 | Expansion plausibly helps historical Latin/German embeddings, but this exact setting lacks sufficient evidence to assume a benefit. | not verifiable | The report correctly calls its positive mechanism plausible. LIT-055–057 and 160–162 do not measure RG abbreviated/expanded retrieval with the proposed encoders. A DMW benefit remains a prediction. |
| C-NORM-02 | Dictionary/rules are the best first production stage for common unambiguous abbreviations; dictionary matches can carry confidence 1.0. | partly | Deterministic, versioned rules fit v1 reuse and V-3. Determinism is not correctness. A table entry can be wrong for a source, inflection or context; 1.0 is not an empirically calibrated confidence without validation. |
| C-NORM-03 | Context rules next and LLM only for remaining ambiguity is the best cost/quality ordering. | not verifiable | LIT-056 motivates context but tests a different method. No cited comparison establishes this pipeline's expansion accuracy, latency or economics on DMW. It is a reasonable staged experiment, not a mandate. |
| C-NORM-04 | Original readings should remain available beside expanded text and recorded transformations. | yes | LIT-058 supplies editorial precedent. V-3 already requires unchanged corpus text and source maps. This is a supported provenance practice, not proof of a retrieval gain. |
| C-NORM-05 | Compare original, deterministic-expanded, concatenated original+expanded, and optionally a normalised weighted combination of their vectors. | not verifiable | These are proposed variants. Concatenation changes token length/truncation; averaging vectors assumes a shared compatible space and changes ranking. Double encoding roughly doubles encoding input only under the stated accounting assumptions. |
| C-NORM-06 | A few thousand stratified gold cases suffice to determine the decisive normalisation/retrieval trade-off. | not verifiable | Useful starting scope, not a statistical guarantee. Sample size depends on ambiguity, rare forms, relevant-pair prevalence and the acceptable error margin. Evaluate unseen sources and avoid near-duplicate leakage. |
| C-NORM-07 | There is no robust historical-Latin evidence from which a clear current sentence-embedding winner follows. | not verifiable | No reviewed source establishes a winner for this DMW task, but literature absence cannot be proved by these searches. LIT-160–162 show why a general “no historical-Latin benchmarks” statement would be too broad. |
| C-NORM-08 | Fixed Unicode and line-ending normalisation can be treated as technically harmless source canonicalisation. | partly | Stable canonicalisation is useful for hashes, but code-point lengths and byte sequences can change. The original document version and offset mapping must remain authoritative. Compatibility or linguistic folding must not silently erase historical distinctions. This is an inference from DMW's code-point/source-reference contracts, not a result of the normalisation papers. |

### Could not verify

No named substantive source in the original report's historical-normalisation discussion remains unidentified. Bollmann and Makarov/Clematide are direct author matches. The unnamed medieval-charter classification reference is a strong content match to LIT-057. Opaque original citation markers do not reveal the exact version originally consulted. No source has been shown to be invented.

The LIT-057 publisher DOI and its direct Springer chapter URL failed to open; the author-deposited v2 text was read instead. The LIT-059 publisher DOI also failed; the author-hosted paper worked. One initial TEI choice-page fetch failed; a later exact-page fetch succeeded. LIT-161 has v1 only in the opened record; an attempted v2 HTML URL failed, so no v2 is asserted. The LIT-162 page failed twice in the text-fetch tool, then succeeded via direct public HTTP retrieval; there are no materials on that page with which to reproduce its results.

Exact failed endpoints: `https://doi.org/10.1007/978-3-031-72440-4_12`; `https://link.springer.com/chapter/10.1007/978-3-031-72440-4_12`; `https://doi.org/10.1145/3453476`; `https://arxiv.org/html/2410.09283v2`. Repaired retrievals: `https://tei-c.org/release/doc/tei-p5-doc/en/html/ref-choice.html` and `https://indico.global/event/18380/contributions/160978/`.

Targeted searches included “medieval Latin embeddings retrieval benchmark” and “historical Latin abbreviation sentence embeddings.” They found the primary resources now numbered LIT-160–162, among other leads. They did not yield a directly verified abbreviated-RG benchmark comparing the report's named current encoders. That is a bounded search result, not proof that none exists. No publication metadata was inferred for unopened leads.

Not verified: the proposed expansion dictionary's philological accuracy, a calibrated confidence of 1.0, the relative merits of LLM/context-rule expansion, the original-plus-expanded winner, fusion weights, adequate gold-set size, or any downstream DMW improvement. Report examples of Latin expansions illustrate a mechanism; they are not gold philological annotations. No model prediction was treated as an accepted reading.

## Report conclusions and DMW comparison notes

The report recommends explicit, versioned abbreviation expansion with dictionary rules first, context rules next, and optional LLM resolution of ambiguity. It preserves original text and suggests comparing original and transformed inputs using retrieval, equivalence and extraction metrics. The literature supports that cautious experimental framing. It does not establish an automatic normalisation default or a winning embedding model for RG. Related Latin evaluations exist; their tasks and evidence strength must be stated.

Comparison basis: [Johannes's intent, especially Q-80(a)](../../sources/johannes-intent-2026-10-20.md), [vector-search V-1/V-3/V-4/V-7/V-8](../../components/vector-search.md), [processes P-2/P-7/P-13/P-14](../../components/processes.md), [content D-2/D-6](../../components/content.md), [threads T-3/T-4](../../components/threads.md), [connector permissions and keys](../../components/connector.md), [MCP annotation anchoring](../../components/mcp-endpoint.md), [capabilities](../../components/capabilities.md), [ADR-0008](../../adr/0008-steps-and-workflows-as-pinned-definitions.md), [ADR-0015](../../adr/0015-tools-run-on-the-hosts-connector.md), [ADR-0016](../../adr/0016-skills-as-versioned-agent-skills.md), [ADR-0017](../../adr/0017-capabilities-as-discovered-facts.md), and [ADR-0018](../../adr/0018-curated-artifacts-and-local-derived-data.md). These are current repository proposals/records, not authorisation to revise the specification.

| Recommendation ID | Comparison | One-line suggestion |
|---|---|---|
| REC-VEC-NORM-01 | **agrees with the design:** Johannes wants v1's embedding/expansion flow reused; V-3 keeps its table and tool versioned. | Start with the carried-over deterministic table and Sentence Transformers flow, record exact compatibility/provenance, and make changed normalisation policies separate reviewed variants. |
| REC-VEC-NORM-02 | **agrees with the design:** V-3 already preserves the corpus and maps expanded spans to original code points. | Keep original readings and exact SegmentRefs authoritative, record every intervention, and test Unicode/combining marks and length-changing expansions against annotation/quote anchoring. |
| REC-VEC-NORM-03 | **new idea not yet covered:** the report adds original, expanded, concatenated and vector-fusion comparisons. | Propose these as optional process variants with fixed truncation and model settings; choose defaults only from downstream results, not normalisation accuracy alone. |
| REC-VEC-NORM-04 | **new idea not yet covered:** contextual rules and LLM ambiguity resolution extend V-3's omission of ambiguous solutions. | Preserve abstention and alternatives, version rules/prompts/context, cache outputs with full provenance, and never convert a model guess into a canonical reading automatically. |
| REC-VEC-NORM-05 | **new idea not yet covered:** OCR noise, period spelling and abbreviation ambiguity need separate evaluation strata. | Propose source-grouped gold cases with CER/WER or expansion accuracy plus retrieval recall/nDCG, false-equivalence rate and final extraction/invalid-span metrics; justify sample size from observed uncertainty. |
| REC-VEC-NORM-06 | **agrees with the design:** tools/skills and their input workflows are versioned and expandable in the main workflow view. | Keep expansion, table construction and any later OCR/Latin-specific methods as separate pinned tools with visible input provenance; consult LIT-160–162 as evaluation leads without treating them as a current-model ranking. |

Index/model/cache/few-shot recommendations are in the companion file under REC-VEC-MODEL, REC-VEC-EVAL, REC-VEC-SCOPE, REC-VEC-INDEX, REC-VEC-CACHE, REC-VEC-LOCAL, REC-VEC-FEWSHOT, REC-VEC-EQUIV and REC-VEC-TOOLS. All recommendations are advice for Johannes. None changes an approved or proposed design automatically.
