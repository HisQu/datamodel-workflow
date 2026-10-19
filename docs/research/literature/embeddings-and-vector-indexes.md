# Embeddings and vector indexes: verified literature

## Scope, date and counting rules

Checked on **2026-10-19 UTC**, also **2026-10-19 Europe/Berlin**. The clock read 10:38 UTC / 12:38 CEST at the start. The report and some repository documents are labelled 2026-10-20. This audit does not verify events on that later date.

Report read in full: [Local-first vector search for hierarchical historical document corpora](../2026-10-20-gpt6-pro/vector-search.md). Historical preprocessing evidence is in [historical-text-normalisation.md](historical-text-normalisation.md). This file gives advice only. No specification, implementation or original report was changed. No benchmark was run and no corpus records were accessed.

Each LIT entry has one explicitly bounded source-claim bundle, C-030 through C-054. Its verdict concerns that bundle, not every possible use of the source. Additional engineering claims are C-VEC-01 through C-VEC-15. Each claim appears in exactly one verdict category. Recommendations and bibliography metadata are not counted again as claims. A verified identity means the primary page or paper was opened successfully. It does not mean that DMW performance was verified. Living documentation is undated unless stated otherwise; its retrieval date is 2026-10-19. Software versions were not installed or benchmarked.

**Counts for this file:** 25 source entries; 25 verified identities and working primary URLs; source-bundle verdicts: **yes 21, partly 4, no 0, not verifiable 0**. All 40 claim bundles, including engineering claims: **yes 23, partly 10, no 0, not verifiable 7**. Entries LIT-055–059 and overflow entries LIT-160–162 belong only to the companion file.

## Verified source register

### LIT-030 · Sentence-BERT

**Citation:** Nils Reimers and Iryna Gurevych. “Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks.” EMNLP-IJCNLP 2019, ACL, pp. 3982–3992, November 2019. DOI: 10.18653/v1/D19-1410. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** Sentence-BERT uses siamese and triplet network training to produce sentence representations that can be compared by cosine similarity. The paper evaluates semantic similarity and transfer tasks. It establishes the architectural basis for independently embedding passages and later comparing their vectors. It does not establish quality for RG abbreviations or medieval Latin. The [publisher record](https://aclanthology.org/D19-1410/) and [paper](https://aclanthology.org/D19-1410.pdf) were opened; the abstract and method support this narrower description.

**C-030 — yes:** The report's use of Sentence Embeddings for reusable passage vectors has an established methodological basis. Supplemental foundation for the report's named Sentence Transformers flow; not evidence that its proposed model shortlist beats v1.

### LIT-031 · Sentence Transformers runtime documentation cluster

**Citation:** Sentence Transformers maintainers. “SentenceTransformer” API reference and Sentence Transformers documentation. Official project documentation, undated living documentation, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The official API exposes model revision selection, CPU device selection, prompts, output precision, normalisation and truncation options. These are controls whose values can affect cached embeddings. The library can run the existing local model flow without choosing a new provider. Its API options do not prove that arbitrary truncation preserves a model's retrieval quality. Opened [documentation](https://sbert.net/) and [current model API](https://sbert.net/docs/package_reference/sentence_transformer/model.html); the older SentenceTransformer API URL redirects to that page.

**C-031 — yes:** Local Sentence Transformers encoding and explicit embedding configuration are supported. This checks the framework underlying the report and Johannes's reuse request. A local adapter and an HTTP embedding route are separate integration choices.

### LIT-032 · sqlite-vec official project and query documentation cluster

**Citation:** Alex Garcia and sqlite-vec contributors. “sqlite-vec”; “KNN queries”; “vec0 Virtual Table.” Official repository and documentation, undated living documentation; documentation banner v0.1.10-alpha.4 when retrieved. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The [repository](https://github.com/asg017/sqlite-vec) documents pure C, float/int8/binary vectors, broad SQLite platforms and a pre-v1 warning. The [KNN page](https://alexgarcia.xyz/sqlite-vec/features/knn.html) documents virtual-table search and manual brute-force distance ordering. The [vec0 page](https://alexgarcia.xyz/sqlite-vec/features/vec0.html) separates metadata, partition and auxiliary columns. These have different filtering semantics. A SQL join after top-k selection does not by itself produce top-k within an arbitrary scope. The project is dual MIT/Apache-2.0 licensed. This evidence concerns the documented vec0 path; experimental files on the repository's moving main branch are not a released ANN guarantee.

**C-032 — yes:** The report's documented exact-search option, datatypes, metadata facilities, platforms, licence and pre-v1 caveat are supported. “Ideal” performance remains C-VEC-01/05. The current DMW spec's suggestion of sqlite-vec as an approximate index needs clarification; vec0 exact KNN is not HNSW.

### LIT-033 · USearch official project

**Citation:** USearch maintainers and contributors. “USearch.” Official unum-cloud repository, undated living README, retrieved 2026-10-19; no release pin claimed. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The [README](https://github.com/unum-cloud/USearch) documents HNSW, exact search, save/load, memory-mapped views, deletion, arbitrary filtering predicates and several lower precision vector formats. It shows both bf16 and f16 and distinguishes loading from viewing a file. Linux, macOS and Windows are listed; the licence is Apache-2.0. The advertised speed comparisons use specific hardware and configurations. They are not measurements on DMW's target laptops. Nor does a memory-mapped view establish the same mutation behaviour as a fully loaded mutable index.

**C-033 — yes:** The report's feature-level case for considering USearch is supported. Its assertion that this is DMW's best low-RAM complement to SQLite is a separate untested prediction, C-VEC-01.

### LIT-034 · Voyage embedding API documentation

**Citation:** Voyage AI. “Text Embeddings.” Official API documentation, undated living documentation, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The [official model table and parameters](https://docs.voyageai.com/docs/embeddings) list voyage-4-large, voyage-4 and voyage-4-lite with 32,000-token contexts and 256/512/1024/2048 output dimensions. It states that the 4-series embedding spaces are compatible, including the open nano model. Query/document input types prepend different prompts. “Best general-purpose and multilingual retrieval quality” is the vendor's own description of large. It is not a historical-language evaluation.

**C-034 — partly:** The report's dimensions, role-specific prompts and vendor-declared space compatibility are supported. Its quality preference is vendor positioning plus inference. Matching dimensions, representation and encoding settings still matter; DMW recall across mixed models remains untested.

### LIT-035 · voyage-4-nano model card

**Citation:** Voyage AI. “voyageai/voyage-4-nano.” Official Hugging Face model card, undated living model card, retrieved 2026-10-19. Model DOI shown: 10.57967/hf/9679. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The [model card](https://huggingface.co/voyageai/voyage-4-nano) lists multilingual support, 32k context, Apache-2.0, and 180M non-embedding plus 160M embedding parameters: 340M in total. It documents Matryoshka dimensions, quantised outputs, shared 4-series space, and encode_query/encode_document. Its Sentence Transformers examples specify a 2048-dimensional default; the API table lists 1024 for nano. These are genuinely different documented defaults. Examples use BF16 on GPU and custom model code; they are not CPU latency or peak-RAM measurements.

**C-035 — partly:** The report's approximate 0.3B size, licence, dimensions, quantisation and default-dimension discrepancy are supported. Calling nano particularly suitable for a small CPU-only laptop is not demonstrated. Persist explicit settings as data, not a hardcoded 512-dimensional rule.

### LIT-036 · Voyage pricing

**Citation:** Voyage AI. “Pricing.” Official pricing documentation, undated living page, retrieved 2026-10-19; page displays a relative update age, not a reliable fixed publication date. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The [pricing page](https://docs.voyageai.com/docs/pricing) lists standard embedding prices per million tokens of $0.12 for voyage-4-large, $0.06 for voyage-4, and $0.02 for voyage-4-lite. It advertises the first 200 million tokens free for the listed models per account. Batch pricing has different conditions; the page says free token credits do not apply to batch requests. This verifies advertised terms, not an individual account's eligibility, remaining quota or future invoice.

**C-036 — yes:** The report's stated standard list prices and advertised free allowance exist in the primary source on the check date. Do not interpret the wording as a verified permanent or pooled family-wide entitlement.

### LIT-037 · OpenAI embedding guide and model pages cluster

**Citation:** OpenAI. “Vector embeddings”; “text-embedding-3-small”; “text-embedding-3-large.” Official API documentation, undated living pages, retrieved 2026-10-19. **Identity/URL:** verified; old platform URLs redirect to the developer documentation. **Checked:** 2026-10-19.

**Summary:** The [guide](https://developers.openai.com/api/docs/guides/embeddings) documents default dimensions of 1536 and 3072 and the dimensions parameter. The [small model page](https://developers.openai.com/api/docs/models/text-embedding-3-small) lists $0.02 per million tokens; the [large page](https://developers.openai.com/api/docs/models/text-embedding-3-large) lists $0.13. Large's English/non-English quality description is attributed to OpenAI. None of these pages measures historical Latin, abbreviation expansion or DMW extraction.

**C-037 — yes:** The report accurately attributes these API defaults, dimension reduction, prices and vendor description. Its ranking of API candidates for DMW is not established by this documentation.

### LIT-038 · Multilingual E5 model card and technical report cluster

**Citation:** Liang Wang, Nan Yang, Xiaolong Huang, Linjun Yang, Rangan Majumder and Furu Wei. “Multilingual E5 Text Embeddings: A Technical Report.” arXiv:2402.05672, 2024. Official intfloat “multilingual-e5-small” model card, undated living card, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The [technical-report record](https://arxiv.org/abs/2402.05672) identifies the multilingual E5 family. The [official card](https://huggingface.co/intfloat/multilingual-e5-small/raw/main/README.md) specifies 12 layers and 384-dimensional embeddings for small. Its examples use query/passage prefixes, including for non-English text. The normal model-page URL failed in the retrieval tool; the official raw README worked. This is a plausible small local comparison model, not evidence of equal historical-language quality or a measured minimum-RAM winner.

**C-038 — yes:** The report's 384-dimensional local baseline is real. Preserve its prefix and truncation settings when comparing it; “good minimal-RAM baseline” is a proposed test role.

### LIT-039 · European dense-retriever study

**Citation:** Sławomir Dadas, Rafał Poświata, Małgorzata Grębowiec and Michał Perełkiewicz. “Parameter-Efficient Retrievers for Polish and European Languages.” arXiv:2609.12913, v1 2026-09-11; v2 2026-09-16. Preprint, no peer-reviewed venue asserted. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The [record](https://arxiv.org/abs/2609.12913) and [v2 full text](https://arxiv.org/html/2609.12913v2) describe PolDense and EuroDense and compare multilingual retrievers. Appendix C lists six modern German retrieval tasks. Appendix D says Voyage-4-Nano wins four German tasks, while EuroDense's aggregate is slightly better. This resolves the report's unnamed 2026 European-retriever reference. The evaluation is not about Early New High German, medieval Latin or RG. It comes from a competing model's authors, independent of Voyage but not a neutral replication of all vendor claims.

**C-039 — yes:** The narrow report claim of strong Voyage nano results on several modern German tasks is supported. Transfer to historical orthography is not claimed as established evidence.

### LIT-040 · Jina nano comparison paper

**Citation:** Mohammad Kalim Akram, Saba Sturua, Nastia Havriushenko, Quentin Herreros, Michael Günther, Maximilian Werk and Han Xiao. “jina-embeddings-v5-text: Task-Targeted Embedding Distillation.” arXiv:2602.15547, v1 2026-02-17; v2 2026-04-28. Preprint. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The [record](https://arxiv.org/abs/2602.15547) and [v2 full text](https://arxiv.org/html/2602.15547v2) compare small multilingual embedding models. Tables show voyage-4-nano at 340M parameters and 2048 dimensions, against Jina nano at 239M and 768. Results differ by benchmark; Jina nano's listed multilingual retrieval score exceeds Voyage nano's, while other aggregates are close. Some values are marked as externally reported. This resolves the report's unnamed Jina comparison. It does not select a universal small-model winner.

**C-040 — partly:** The relative output dimensions and evidence that Voyage nano is competitive are supported. Describing it as a particularly strong sub-500M choice is selective unless the benchmark and competing results are named. No historical-language result is supplied.

### LIT-041 · LanceDB repository and Python API cluster

**Citation:** LanceDB contributors. “LanceDB”; “Python” SDK reference. Official repository and living documentation, undated, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The [repository](https://github.com/lancedb/lancedb) presents an embedded retrieval library under Apache-2.0. The [Python reference](https://lancedb.github.io/lancedb/python/python/) documents vector-index variants, scalar indexes, where(..., prefilter=True), update, delete and maintenance operations. Its scalar-index and query sections distinguish prefiltering from filtering a search result afterwards. These are relevant capabilities for dynamic scopes. They do not establish that all DMW hierarchy operations are cheap or that LanceDB is the best single-store alternative on the target hardware.

**C-041 — yes:** The report's API and licence claims are supported. Its relative product ranking is assessed separately in C-VEC-01.

### LIT-042 · hnswlib repository and licence cluster

**Citation:** hnswlib contributors. “hnswlib.” Official nmslib repository and LICENSE, undated living source, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The [README](https://github.com/nmslib/hnswlib) documents add/update, mark_deleted, replacement of deleted elements, save/load and a label filter in knn_query. It warns that Python filters are slow with multithreading and recommends one thread for that mode. The [licence text](https://raw.githubusercontent.com/nmslib/hnswlib/master/LICENSE) is Apache-2.0. Its ordinary loading API provides no documented memory-mapped serving equivalent to USearch's view path. That difference is a feature comparison, not a measured DMW RAM comparison.

**C-042 — yes:** The report's HNSW, Python, persistence, updates, filtering and licence claims are supported. Low-RAM suitability still needs measurements.

### LIT-043 · FAISS official project

**Citation:** Meta FAIR and FAISS contributors. “Faiss.” Official facebookresearch repository, undated living README, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The [official project](https://github.com/facebookresearch/faiss) provides dense-vector search and clustering with exact and approximate indexes, compressed representations and CPU/GPU implementations. Its repository licence is MIT. The library indexes vectors; it is not DMW's versioned document or hierarchy store. Different index types have different training, update and filtering constraints. This supports benchmarking FAISS while keeping source references outside it. Windows packaging and performance were not tested in this audit.

**C-043 — yes:** The report's vector-search toolkit and MIT-licence characterization is supported. “Most flexible” is comparative judgement, covered by C-VEC-01 rather than a measured fact.

### LIT-044 · DuckDB VSS documentation and repository cluster

**Citation:** DuckDB contributors and DuckDB Foundation. “Vector Similarity Search Extension”; DuckDB repository. Official living documentation and source, undated, retrieved 2026-10-19. **Identity/URL:** verified after following the official redirect. **Checked:** 2026-10-19.

**Summary:** The [current VSS documentation](https://duckdb.org/docs/current/core_extensions/vss) warns that HNSW persistence is experimental because WAL recovery is incomplete. It states that the index is not buffer managed, must fit in RAM, and is outside memory_limit. It documents float32 vectors, full-index serialisation at checkpoints, live inserts/updates/deletes and re-compaction. Index-option sections explain construction/search trade-offs. The [DuckDB repository](https://github.com/duckdb/duckdb) uses MIT. The older separate hnsw_indexes URLs failed; the consolidated current page contains the relevant evidence.

**C-044 — yes:** The report's specific RAM, persistence, datatype, checkpoint and mutation caveats are supported on the check date. Rejecting it for DMW is advice, not a generally proved prohibition.

### LIT-045 · Qdrant Python local mode

**Citation:** Qdrant contributors. “Python Qdrant Client,” Local mode section. Official qdrant-client repository, undated living README, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The [client README](https://github.com/qdrant/qdrant-client) explicitly documents in-memory local mode and QdrantClient(path=...) for persistent local storage without a Qdrant server. It describes this mode as useful for development, prototyping and testing and directs scaling deployments to server mode. This supports the report's distinction between local Python mode and the full engine. It does not provide a one-million-vector DMW benchmark.

**C-045 — yes:** The report accurately describes persistent in-process local mode and the maintainers' intended use. “Unnecessarily heavy” is an architectural preference, not demonstrated performance evidence.

### LIT-046 · Qdrant engine, indexing and quantisation cluster

**Citation:** Qdrant contributors. “Indexing”; “Quantization”; Qdrant repository. Official living documentation and source, undated, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The [indexing guide](https://qdrant.tech/documentation/manage-data/indexing/) describes payload indexes, filter-cardinality estimates and vector/payload query planning. The [quantisation guide](https://qdrant.tech/documentation/manage-data/quantization/) documents compressed representations and memory/storage choices. The [engine repository](https://github.com/qdrant/qdrant) is Apache-2.0. These are properties of the engine, not automatically the Python local implementation. Filter-aware indexing is relevant evidence for treating scope selectivity as a first-class query-planning concern.

**C-046 — yes:** The report's engine-side payload filtering, quantisation/on-disk facilities and licence are supported. Its recommendation to accept a daemon only later is DMW-specific advice.

### LIT-047 · Original HNSW method

**Citation:** Yu. A. Malkov and D. A. Yashunin. “Efficient and robust approximate nearest neighbor search using Hierarchical Navigable Small World graphs.” arXiv:1603.09320, 2016 preprint. Author initials follow the primary record; no expanded names or later journal metadata are guessed here. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The [primary preprint record](https://arxiv.org/abs/1603.09320) describes a multilayer proximity graph for approximate nearest-neighbour search. This establishes the meaning of HNSW in the report. It does not establish hierarchical document semantics: graph levels organise search, whereas DMW's parent/child paths organise documents. They are different hierarchies. Nor does the original method guarantee recall under arbitrary metadata filters or specific laptop memory budgets.

**C-047 — yes:** HNSW is an approximate graph-search method, as the report assumes. Supplemental method identity; the report's exact/ANN crossover and filtered-recall predictions remain unverified.

### LIT-048 · MTEB

**Citation:** Niklas Muennighoff, Nouamane Tazi, Loic Magne and Nils Reimers. “MTEB: Massive Text Embedding Benchmark.” EACL 2023, ACL, pp. 2014–2037, May 2023. DOI: 10.18653/v1/2023.eacl-main.148. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The [publisher record](https://aclanthology.org/2023.eacl-main.148/) describes eight task types, 58 datasets and 112 languages in the original benchmark. It finds no embedding method dominates every task. The numbers describe this paper, not the changing current leaderboard. This supports comparing tasks and domains rather than selecting by one aggregate. It cannot establish the absence of all relevant historical-language benchmarks worldwide.

**C-048 — partly:** The report's warning against treating an MTEB aggregate as the DMW model decision is well supported. Its broad absence-of-evidence claim about historical Latin is limited to the reviewed sources, not an exhaustive negative finding.

### LIT-049 · Similarity-based in-context example selection

**Citation:** Jiachang Liu, Dinghan Shen, Yizhe Zhang, Bill Dolan, Lawrence Carin and Weizhu Chen. “What Makes Good In-Context Examples for GPT-3?” DeeLIO 2022, ACL, pp. 100–114, May 2022. DOI: 10.18653/v1/2022.deelio-1.10. Earlier preprint: arXiv:2101.06804, 2021. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The [publisher record](https://aclanthology.org/2022.deelio-1.10/) and [paper](https://aclanthology.org/2022.deelio-1.10.pdf) compare semantically retrieved demonstrations with random examples across several understanding and generation tasks. Retrieval improves the tested GPT-3 results; task-related encoder fine-tuning can help further. The algorithm selects nearest examples before constructing the prompt. Results depend on tasks, encoders and example pools. They do not prove a fixed improvement for modern models extracting historical regests.

**C-049 — yes:** The report's attribution that similarity retrieval beat random selection in these experiments is supported. A universal “similarity always beats random” claim would exceed the evidence.

### LIT-050 · Learned demonstration retrieval

**Citation:** Ohad Rubin, Jonathan Herzig and Jonathan Berant. “Learning To Retrieve Prompts for In-Context Learning.” NAACL-HLT 2022, ACL, pp. 2655–2671, July 2022. DOI: 10.18653/v1/2022.naacl-main.191. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The [publisher record](https://aclanthology.org/2022.naacl-main.191/) and [paper](https://aclanthology.org/2022.naacl-main.191.pdf) describe training a dense retriever from the language model's probability of a correct output given a candidate demonstration. Evaluation covers three sequence-to-sequence meaning-representation tasks and beats the compared baselines. This is evidence that demonstration utility can differ from generic textual similarity. It is not evidence that DMW needs to train such a retriever for its MVP.

**C-050 — yes:** The report correctly attributes learned utility-based retrieval and the three-task comparison. Its proposed separate, measurable selection stage is a reasonable inference.

### LIT-051 · Structural diversity in demonstrations

**Citation:** Itay Levy, Ben Bogin and Jonathan Berant. “Diverse Demonstrations Improve In-context Compositional Generalization.” ACL 2023, Volume 1: Long Papers, pp. 1401–1422, July 2023. DOI: 10.18653/v1/2023.acl-long.78. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The [publisher record](https://aclanthology.org/2023.acl-long.78/) and [paper](https://aclanthology.org/2023.acl-long.78.pdf) study three compositional semantic-parsing datasets. Demonstrations selected to cover output-program structures improve compositional generalisation. This supports testing collective coverage. Structural coverage in semantic parsing is not identical to label coverage in entity extraction, and the paper does not validate the report's exact coverage-plus-MMR algorithm for DMW.

**C-051 — yes:** The report's description of the original structural-diversity finding is supported and its transfer caveat is necessary. DMW's expected improvement remains C-VEC-15.

### LIT-052 · Maximal Marginal Relevance

**Citation:** Jaime Carbonell and Jade Goldstein. “The Use of MMR, Diversity-Based Reranking for Reordering Documents and Producing Summaries.” SIGIR 1998, ACM, pp. 335–336. DOI: 10.1145/290941.291025. **Identity/URL:** verified through the authors' publication page and full paper; publisher DOI access failed. **Checked:** 2026-10-19.

**Summary:** The [author publication page](https://www.cs.cmu.edu/~jade/) identifies the work. The [author-hosted full paper](https://www.cs.cmu.edu/~jgc/publication/The_Use_MMR_Diversity_Based_LTMIR_1998.pdf) defines a tunable balance of query relevance and redundancy against already selected material. This is the foundation for the report's greedy MMR equation. The original setting is document reranking and summarisation. It neither specifies 0.7 as a universal weight nor tests DMW few-shot extraction.

**C-052 — yes:** The report's MMR relevance-minus-redundancy form is supported. Its chosen weight and demonstration counts are expressly proposed starting settings, assessed in C-VEC-15.

### LIT-053 · BEIR, supplemental evaluation foundation

**Citation:** Nandan Thakur, Nils Reimers, Andreas Rücklé, Abhishek Srivastava and Iryna Gurevych. “BEIR: A Heterogenous Benchmark for Zero-shot Evaluation of Information Retrieval Models.” arXiv:2104.08663, v4 2021-10-21. Citation follows the primary preprint title. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The [primary record](https://arxiv.org/abs/2104.08663) compares retrieval methods across 18 diverse datasets. It finds BM25 a robust baseline and identifies domain-generalisation limits in dense retrieval. This adds an evaluation control to the report's dense-model shortlist: preserve a lexical baseline instead of assuming dense similarity is always best. It does not establish which method wins on DMW data.

**C-053 — yes:** The report's contextual premise that general embedding performance needs domain evaluation is consistent with this supplemental evidence. BEIR was added by this audit, not presented as an identifiable original report citation.

### LIT-054 · SQLite hierarchy queries, supplemental official source

**Citation:** SQLite developers. “The WITH Clause.” Official SQLite language documentation, undated living documentation, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

**Summary:** The [official documentation](https://www.sqlite.org/lang_with.html) demonstrates recursive common table expressions for trees and graphs. This supports the feasibility of resolving parent/child scopes in a local relational projection. It does not prove a specific schema, materialised path design, one-million-entry latency or low-RAM behaviour. A local SQLite projection also does not replace the canonical versioned corpus store specified by DMW.

**C-054 — yes:** The report's relational treatment of hierarchy has an official implementation basis. Keeping SQLite as a local derived projection is an architectural inference, not a change of DMW's source of truth.

## Engineering claims, inferences and limits

These complete the audit of substantive recommendations and numerical assertions outside the source bundles. They are not additional publications. All were checked on 2026-10-19 against the report, sources above and linked design. “Not verifiable” means no DMW experiment was supplied; it does not mean false.

| Claim ID | Exact report proposition or bounded claim bundle | Verdict | Evidence and limit |
|---|---|---|---|
| C-VEC-01 | SQLite + USearch is the most robust/best stack; LanceDB is the best single-store alternative; FAISS/hnswlib/Qdrant rank below it for this product. | not verifiable | LIT-032–046 verify features. No shared hardware, corpus, filter distribution or measured comparison establishes this ranking. |
| C-VEC-02 | Raw vector and bitset sizes follow N × dimension × bytes and N / 8. | yes | Independently recalculated. 160k × 512 × 4 = 312.5 MiB; 1M = 1.907 GiB. Two-byte and one-byte values halve/quarter this. 256d halves it again. Dense bitsets are 19.531/122.070 KiB. These omit containers, alignment, IDs and metadata. |
| C-VEC-03 | mmap makes the proposed index fit a low-RAM laptop; encoder residency can be separated from search. | not verifiable | mmap avoids eager deserialisation, but resident file pages, cache pressure, page faults and inference working memory must be measured. Process separation is a possible design, not a benchmark result. |
| C-VEC-04 | HNSW overhead is 0.15–0.30 GiB/1M and a 512d BF16 ANN artifact is roughly 1.1–1.3 GiB. | not verifiable | The raw 0.954 GiB vector term is arithmetic. Graph overhead depends on engine/build, IDs, connectivity, deletions and capacity. The report labels its allowance an estimate. BF16 weights for 340M parameters alone are about 0.633 GiB; that is not process RAM. |
| C-VEC-05 | Exact search should switch to ANN near 20k–50k allowed candidates; restrictive filters often favour exact search. | not verifiable | Cardinality-aware planning is plausible and supported in principle by LIT-046. Neither crossover nor speed under DMW scopes was measured. Postfiltering a global top-k is not scoped top-k. |
| C-VEC-06 | 500 representative exact queries and an approximately 98% ANN recall target are appropriate. | not verifiable | These are proposed experiment size and product target, not literature constants. Compare scoped ANN neighbours with exact neighbours; evaluate relevance separately. Exact reranking cannot recover candidates ANN never returned. |
| C-VEC-07 | 1,000–3,000 gold cases and document-level splits can decide the model; pick the cheapest statistically similar winner. | not verifiable | Grouped splits are sound leakage control, but shared formularies or duplicate documents can cross document boundaries. Sample sufficiency, uncertainty and an acceptable loss margin must be defined before interpreting “no significant difference” as equivalence. |
| C-VEC-08 | 1M segments at 50/100/200 tokens cost the amounts in the report's list-price table. | yes | Recalculated as 50/100/200M × standard per-token rate. At 100M, small/lite = $2, OpenAI large = $13, Voyage 4 = $6, Voyage large = $12, before free credits and other conditions. LIT-036/037 verify the rates. |
| C-VEC-09 | API cost is unlikely to justify a worse local encoder for this corpus. | partly | The arithmetic is correct under its assumptions. Actual tokenisation, retries, expansion length, refresh frequency, optional double encoding, network limits and reuse of existing embeddings change the decision. No evidence establishes that the existing local model is worse. |
| C-VEC-10 | PC-based calls keep provider keys off the server; a server receiving only vectors is an optional sharing/search profile. | partly | This matches the proposed local execution boundary in ADR-0015/0018. An API request from the PC still sends text to the API provider. Vectors are derived from text and are not automatically anonymous. Server vector storage/search is later Q-83, not the current default. |
| C-VEC-11 | Text + preprocessing + model fingerprints make embeddings safely content-addressable; query/document mode belongs in the key. | partly | LIT-031/034/035 support role/configuration sensitivity. Include runtime/model/tokenizer revisions when known, prompts, normalisation, truncation and precision. A provider can change weights behind an unchanged ID; a hash of reported identity cannot detect that. |
| C-VEC-12 | Merkle-style document/corpus hashes permit changed-text-only embedding, moving unchanged text without recomputation, and deduplicating vectors while retaining occurrences. | partly | This is feasible when the complete embedding input is identical. Header/context inclusion or segment-boundary changes can alter it. Git blob/collection identities already supply canonical versions; local hashes should supplement them, not create a competing corpus truth. |
| C-VEC-13 | Append-only shards, streaming 1k–10k segments, two-to-three-times disk reserve, and staged atomic generation updates make builds bounded and crash-safe. | partly | Useful engineering proposals, not measured budgets or a durability proof. Model batch sizes and token limits differ. An atomic rename alone does not guarantee crash durability or safe Windows mapped-file replacement. Validate manifests, checksums, recovery and old-reader lifetime. |
| C-VEC-14 | Dense candidates plus exact cosine and lexical signals suffice for useful equivalence checks; thresholds must be model/version-specific. | partly | Sensible candidate-generation advice consistent with V-8. High cosine is not semantic identity. Exact rerank means exact only relative to the retained vectors; quantised vectors do not recover original float32 rankings. Human/curated review remains necessary. |
| C-VEC-15 | Top 50–100, a relevance threshold, label/structure coverage, MMR λ≈0.7 and 4–12 examples should improve extraction. | not verifiable | LIT-049–052 motivate a controlled comparison, not these settings or a DMW gain. Compare random, current v1 selection, similarity, MMR and coverage variants with identical token budgets and frozen downstream settings. |

### Could not verify

No identifiable named source family in this scope was shown to be invented. The original report's opaque citation markers cannot be independently resolved to its original browsing session. The primary sources above are evidence-based matches; the two unnamed 2026 embedding papers match the described content especially closely. Their identities are resolved, while DMW transfer claims remain untested.

Failed retrievals were repaired where possible. The normal E5 model page failed; its official raw README worked (LIT-038). Old DuckDB VSS URLs redirected or failed; the current consolidated official page worked (LIT-044). The old Sentence Transformers semantic-search URL failed; the current API worked (LIT-031). The MMR DOI returned 403 and the ACM landing page failed; the author-hosted full paper worked (LIT-052). An exploratory ACL 2021.fever-1.16 URL did not resolve and is not used as evidence. An initial search for the unnamed European paper by generic “European dense retrievers” wording was inconclusive; EuroDense/PolDense searches resolved LIT-039. None of these access failures is evidence of invention.

Exact failed endpoints, retained for audit rather than cited as working evidence: `https://huggingface.co/intfloat/multilingual-e5-small`; `https://duckdb.org/docs/stable/core_extensions/vss/hnsw_indexes.html`; `https://duckdb.org/docs/stable/core_extensions/vss/hnsw_indexes`; `https://sbert.net/docs/sentence_transformer/usage/semantic_search.html`; `https://doi.org/10.1145/290941.291025`; `https://dl.acm.org/doi/10.1145/290941.291025`; `https://aclanthology.org/2021.fever-1.16/`.

Not verified: a uniquely best model for historical Latin, historical-German DMW quality, CPU throughput, RAM/RSS limits, build minutes, battery impact, mixed-Voyage recall, threshold adequacy, statistical sample sufficiency, or the report's preferred stack ranking. These are precisely the predictions separated above. No claims from 2026-10-20 or later are treated as checked.

## Report conclusions and DMW comparison notes

The report proposes local preprocessing and embeddings, a reusable vector cache, relational scope resolution, exact search for small scopes, USearch ANN for large scopes, and a separate few-shot diversification stage. The feature documentation largely supports feasibility. It does not establish the ranking, hardware budgets or historical-language gains. Carry the existing flow forward first. Consider new models or engines only through explicit, measured comparisons.

Comparison basis: [Johannes's recorded intent](../../sources/johannes-intent-2026-10-20.md), [vector-search V-1–V-8](../../components/vector-search.md), [processes P-2/P-4/P-7/P-15](../../components/processes.md), [capabilities CAP-1–CAP-5](../../components/capabilities.md), [threads T-3–T-5](../../components/threads.md), [connector CN-6–CN-9](../../components/connector.md), [MCP tools and recording](../../components/mcp-endpoint.md), and [content D-2/D-6](../../components/content.md). Relevant ADRs: [0007](../../adr/0007-thread-log-and-agent-sessions.md), [0008](../../adr/0008-steps-and-workflows-as-pinned-definitions.md), [0015](../../adr/0015-tools-run-on-the-hosts-connector.md), [0016](../../adr/0016-skills-as-versioned-agent-skills.md), [0017](../../adr/0017-capabilities-as-discovered-facts.md), [0018](../../adr/0018-curated-artifacts-and-local-derived-data.md). ADR-0007 says accepted; the others listed say proposed. Dates on these files are repository labels, not independently verified chronology.

The report assumes an embedded Python tool. The proposed DMW MVP uses restricted Node tool scripts and an embedding endpoint; Python tools are second wave. A Python library recommendation is therefore not a drop-in implementation plan. Reusing local Sentence Transformers needs an explicit integration proposal within the connector boundary. Existing versioned source references and recorded hits remain authoritative regardless of that adapter choice.

| Recommendation ID | Comparison | One-line suggestion |
|---|---|---|
| REC-VEC-MODEL-01 | **design differs (how):** Johannes asks to reuse existing embeddings; V-4 currently describes HTTP /embeddings routes and P-2 defers Python. | Make the Sentence Transformers carry-over and existing-vector manifest compatibility the first reviewable integration proposal; do not silently replace it with a Voyage bake-off. |
| REC-VEC-MODEL-02 | **agrees with the design:** CAP-1–CAP-5 and ADR-0017 reject model facts embedded in application code. | Keep dimensions, roles, compatibility assertions and prices as sourced configuration/observations; probe only when explicitly requested and record unknowns. |
| REC-VEC-MODEL-03 | **new idea not yet covered:** mixed Voyage encoders share a vendor-declared space. | Offer a later opt-in test with matched dimension/dtype and separate query/document fingerprints; compare recall with a single-encoder baseline before reuse. |
| REC-VEC-EVAL-01 | **new idea not yet covered:** the component's fake-route tests verify contracts, not retrieval quality. | Propose a small versioned, non-personal or explicitly approved evaluation set spanning language, era, abbreviation/OCR noise and scope; retain v1, exact and lexical baselines. |
| REC-VEC-EVAL-02 | **new idea not yet covered:** equivalence and retrieval need different error measures. | Report nDCG/recall/MRR for relevance, PR-AUC and false merges for equivalence, and extraction F1/invalid-span rates downstream; predefine acceptable losses and uncertainty. |
| REC-VEC-SCOPE-01 | **agrees with the design:** V-1 already resolves composable scopes to exact frozen references. | Reuse that resolver and source versions; a local SQL projection may accelerate it but must not become a second canonical hierarchy. |
| REC-VEC-INDEX-01 | **agrees with the design:** V-5 bounds exact search and leaves ANN in Q-84. | Keep exact search as the correctness baseline, benchmark USearch behind the proposed port when needed, and describe sqlite-vec vec0 as exact rather than assumed ANN. |
| REC-VEC-INDEX-02 | **new idea not yet covered:** filtered ANN can miss scoped neighbours despite exact reranking. | Measure recall and latency by allowed-scope cardinality, use a measured exact fallback, and verify no returned reference lies outside the frozen scope. |
| REC-VEC-INDEX-03 | **new idea not yet covered:** mmap, quantisation and mutable views have different working-set and update costs. | Measure cold/warm latency, resident memory, build peaks, deletion/compaction, disk growth and crash recovery on target Windows hardware before selecting an engine or budget. |
| REC-VEC-CACHE-01 | **agrees with the design:** V-3–V-6 and ADR-0018 already separate source versions, preprocessing, vector manifests and recorded hits. | Extend fingerprints only where needed for complete encoding input, preserve occurrence references, and retain existing Git version identities instead of adding parallel corpus-version authority. |
| REC-VEC-CACHE-02 | **design differs (how):** the report proposes portable shards/generations beyond V-5's simple float32 set. | Treat quantised shards and atomic generations as later storage proposals, including a canonical rerank representation, free-space checks and a tested Windows recovery procedure. |
| REC-VEC-LOCAL-01 | **agrees with the design:** ADR-0015/0018 keep calls, keys and derived vectors on the PC. | Retain the current key boundary and lazy fetch/memoisation; leave server vector upload/search as the explicit Q-83 option. |
| REC-VEC-FEWSHOT-01 | **new idea not yet covered:** V-7 has similarity selection but no coverage/MMR policy. | Add an optional versioned selection tool for comparison with v1, keeping label/ontology eligibility, self-exclusion, token budget, scores, ties and final selected references recorded. |
| REC-VEC-EQUIV-01 | **agrees with the design:** V-8 treats similarity as candidate evidence for review. | Calibrate thresholds per model/preprocessing version, compare cheap lexical signals, and keep semantic equivalence a reviewed conclusion rather than a cosine cutoff. |
| REC-VEC-TOOLS-01 | **agrees with the design:** searches are reviewed tool items and skills use recorded DMW calls. | Expose alternatives as pinned tool/process variants through the existing runtime and MCP boundaries; preserve the main workflow with expandable input steps and make no automatic spec changes. |

Historical-text recommendations REC-VEC-NORM-01–06 are in the companion file. Together these tables cover the report's actionable advice; each is a suggestion for Johannes, not a decision.
