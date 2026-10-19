# Original Embeddings and vector indexes

[[00 Index]] · [[Embeddings and vector indexes]] · [[Gemini Embeddings and vector indexes]]

[Supplied original report](../../2026-10-20-gpt6-pro/vector-search.md)

Checked 2026-10-19. The 2026-10-20 directory is a supplied source label. These authored audits independently resolve original attributions; opaque original citation markers do not recover an original browser snapshot.

## Conclusions

Preserve the existing Sentence Transformers flow and raw historical evidence. SQLite/USearch is a proposal to evaluate, not a demonstrated DMW winner. Historical normalization, OCR correction and abbreviation expansion need separate evaluation.

## Audits and corrections

[Completed authored audit: embeddings-and-vector-indexes](../../literature/embeddings-and-vector-indexes.md)

No identifiable named source family in this scope was shown to be invented. The original report's opaque citation markers cannot be independently resolved to its original browsing session. The primary sources above are evidence-based matches; the two unnamed 2026 embedding papers match the described content especially closely. Their identities are resolved, while DMW transfer claims remain untested.

Failed retrievals were repaired where possible. The normal E5 model page failed; its official raw README worked (LIT-038). Old DuckDB VSS URLs redirected or failed; the current consolidated official page worked (LIT-044). The old Sentence Transformers semantic-search URL failed; the current API worked (LIT-031). The MMR DOI returned 403 and the ACM landing page failed; the author-hosted full paper worked (LIT-052). An exploratory ACL 2021.fever-1.16 URL did not resolve and is not used as evidence. An initial search for the unnamed European paper by generic “European dense retrievers” wording was inconclusive; EuroDense/PolDense searches resolved LIT-039. None of these access failures is evidence of invention.

Exact failed endpoints, retained for audit rather than cited as working evidence: `https://huggingface.co/intfloat/multilingual-e5-small`; `https://duckdb.org/docs/stable/core_extensions/vss/hnsw_indexes.html`; `https://duckdb.org/docs/stable/core_extensions/vss/hnsw_indexes`; `https://sbert.net/docs/sentence_transformer/usage/semantic_search.html`; `https://doi.org/10.1145/290941.291025`; `https://dl.acm.org/doi/10.1145/290941.291025`; `https://aclanthology.org/2021.fever-1.16/`.

Not verified: a uniquely best model for historical Latin, historical-German DMW quality, CPU throughput, RAM/RSS limits, build minutes, battery impact, mixed-Voyage recall, threshold adequacy, statistical sample sufficiency, or the report's preferred stack ranking. These are precisely the predictions separated above. No claims from 2026-10-20 or later are treated as checked.

[Completed authored audit: historical-text-normalisation](../../literature/historical-text-normalisation.md)

No named substantive source in the original report's historical-normalisation discussion remains unidentified. Bollmann and Makarov/Clematide are direct author matches. The unnamed medieval-charter classification reference is a strong content match to LIT-057. Opaque original citation markers do not reveal the exact version originally consulted. No source has been shown to be invented.

The LIT-057 publisher DOI and its direct Springer chapter URL failed to open; the author-deposited v2 text was read instead. The LIT-059 publisher DOI also failed; the author-hosted paper worked. One initial TEI choice-page fetch failed; a later exact-page fetch succeeded. LIT-161 has v1 only in the opened record; an attempted v2 HTML URL failed, so no v2 is asserted. The LIT-162 page failed twice in the text-fetch tool, then succeeded via direct public HTTP retrieval; there are no materials on that page with which to reproduce its results.

Exact failed endpoints: `https://doi.org/10.1007/978-3-031-72440-4_12`; `https://link.springer.com/chapter/10.1007/978-3-031-72440-4_12`; `https://doi.org/10.1145/3453476`; `https://arxiv.org/html/2410.09283v2`. Repaired retrievals: `https://tei-c.org/release/doc/tei-p5-doc/en/html/ref-choice.html` and `https://indico.global/event/18380/contributions/160978/`.

Targeted searches included “medieval Latin embeddings retrieval benchmark” and “historical Latin abbreviation sentence embeddings.” They found the primary resources now numbered LIT-160–162, among other leads. They did not yield a directly verified abbreviated-RG benchmark comparing the report's named current encoders. That is a bounded search result, not proof that none exists. No publication metadata was inferred for unopened leads.

Not verified: the proposed expansion dictionary's philological accuracy, a calibrated confidence of 1.0, the relative merits of LLM/context-rule expansion, the original-plus-expanded winner, fusion weights, adequate gold-set size, or any downstream DMW improvement. Report examples of Latin expansions illustrate a mechanism; they are not gold philological annotations. No model prediction was treated as an accepted reading.

## Counting and source provenance

33 original source records. Independent report-claim denominator: 56; yes 31, partly 13, no 0, not verifiable 12. The vector report combines 40 embedding/index claims and 16 normalization claims from its two non-overlapping audits. These claim units are separate from source-bundle verdicts.

[[reimers2019sbert|LIT-030]], [[sbertndruntime|LIT-031]], [[garciandsqlitevec|LIT-032]], [[usearchndproject|LIT-033]], [[voyagendembeddings|LIT-034]], [[voyagendnano|LIT-035]], [[voyagendpricing|LIT-036]], [[openaindembeddings|LIT-037]], [[wang2024e5cluster|LIT-038]], [[dadas2026eurodense|LIT-039]], [[akram2026jina|LIT-040]], [[lancedbndpython|LIT-041]], [[hnswlibndproject|LIT-042]], [[metandfaiss|LIT-043]], [[duckdbndvss|LIT-044]], [[qdrantndlocal|LIT-045]], [[qdrantndindexing|LIT-046]], [[malkov2016hnsw|LIT-047]], [[muennighoff2023mteb|LIT-048]], [[liu2022examples|LIT-049]], [[rubin2022prompts|LIT-050]], [[levy2023diverse|LIT-051]], [[carbonell1998mmr|LIT-052]], [[thakur2021beir|LIT-053]], [[sqlitendwith|LIT-054]], [[bollmann2019normalization|LIT-055]], [[makarov2020contextual|LIT-056]], [[atzenhoferbaumgartner2024charters|LIT-057]], [[tei2026abbreviations|LIT-058]], [[nguyen2021postocr|LIT-059]], [[sigtyp2024historicalevaluation|LIT-160]], [[liu2024latinchange|LIT-161]], [[rocek2026intertextuality|LIT-162]]

Later claim attributions and corrections are preserved in the linked Gemini note and appended source-note sections. They do not replace these original claims.

[Research index](../../index.md) · [Implications for DMW](../../implications-for-dmw.md)
