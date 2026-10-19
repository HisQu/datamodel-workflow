<!-- Capture metadata
{
  "sourceURL": "https://share.gemini.google/vRxIZeUempik",
  "fetchedUTC": "2026-10-19T11:10:09.138699+00:00",
  "status": "captured",
  "sourceLabel": "2026-10-20",
  "resolvedURL": "https://gemini.google.com/share/f23e33be2e49?social_preview=false&skid=519ff488-681a-455a-aa08-c957ffc4851d",
  "share_id": "f23e33be2e49",
  "capture_mode": "public ujx1Bf RPC",
  "shareTitle": "Local-First Hierarchical Vector Search",
  "body_chars": 66246,
  "citation_count": 77,
  "url_count": 458,
  "output": "2026-10-20-gemini/local-first-vector-search.md"
}
-->

# Architectural Blueprint for Local-First Vector Search Over Hierarchical Historical Corpora

## Executive Recommendation and System Synthesis

Architecting a versioned, low-memory vector retrieval engine for up to one million hierarchical text segments in historical Latin and Early New High German (ENHG)—under strict operational constraints requiring a GPU-free Python environment, minimal server RAM, zero Java dependencies, and client-side model execution—demands decoupling embedding computation from index storage while eliminating in-memory graph structures [cite: 1, 2, 3]. Traditional in-memory Hierarchical Navigable Small World (HNSW) libraries such as `hnswlib`, `FAISS` HNSW, or `DuckDB VSS` require 4 GB to 6 GB of resident RAM to hold one million 1024-dimensional float32 vectors and their graph edges, inevitably triggering out-of-memory (OOM) failures on constrained servers and end-user laptops [cite: 1, 2, 4]. Conversely, pure brute-force disk extensions such as `sqlite-vec` (through stable release v0.1.9) keep resident memory minimal by streaming pages from disk, but suffer linear $O(N)$ latency degradation that slows query execution by two to three orders of magnitude at the one-million-vector ceiling [cite: 1, 5, 6, 7].

The optimal architecture pairs **LanceDB** (embedded, Apache-2.0, Rust and Apache Arrow-backed) utilizing **RaBitQ 1-bit quantization with full-precision disk refinement** as the storage and scope-filtering engine [cite: 3, 8], alongside **FastEmbed** (ONNX Runtime) running **`intfloat/multilingual-e5-base`** (768d) or **`nomic-embed-text-v2`** (768d) on the client PC [cite: 9, 10, 11, 12]. Where users prefer to execute cloud API calls from their personal machines using individual API keys, **`Cohere embed-multilingual-v3.0`** (1024d) or **`OpenAI text-embedding-3-small`** (truncated to 512 dimensions via Matryoshka Representation Learning) delivers deterministic cross-lingual retrieval at an operational cost of $2.50 to $12.50 per million short segments [cite: 9, 13].

| Architectural Layer | Primary Recommendation | High-Speed / API Alternative | Core Technical Justification & Documentation Link |
| :--- | :--- | :--- | :--- |
| **Local CPU Embedder** | `intfloat/multilingual-e5-base` (768d) or `multilingual-e5-large` (1024d) via `FastEmbed` | `nomic-ai/nomic-embed-text-v2` (768d MoE) or `jina-embeddings-v3` (Matryoshka 512d) | Trained natively on Latin and German; validated on 16th-century *Bullinger Digital* correspondence (`https://github.com/qdrant/fastembed`) [cite: 9, 10, 11, 14]. |
| **Client API Embedder** | `Cohere embed-multilingual-v3.0` (1024d, int8/binary native) | `OpenAI text-embedding-3-small` (Matryoshka 512d) | Cohere excels on cross-lingual European/Latin stems; OpenAI costs $0.02/1M tokens (~$2.50 per 1M segments) (`https://upskillzone.ai/blog/embedding-models-compared`) [cite: 13]. |
| **Embedded Vector Engine** | **LanceDB OSS** (`IVF_RaBitQ` or `IVF_PQ` + `refine_factor=20`) | **Qdrant Edge / Local** (`on_disk=True` + Binary Quantization) | Disk-native Arrow/Lance format; <350 MB RAM at 1M vectors; 21s RaBitQ CPU index build; native SQL pre-filtering (`https://docs.lancedb.com`) [cite: 3, 8, 15, 16]. |
| **Versioning & Caching** | Content-Addressed Storage (CAS) via `SHA-256` Segment & Merkle Document Hashes | Lance native table versioning + Parquet delta manifests | Guarantees zero re-embedding of unchanged segments across corpus edits; syncs delta fragments via HTTP/Git-LFS (`https://docs.lancedb.com/indexing/reindexing`) [cite: 8, 17]. |
| **Text Preprocessing** | Dual-Text Pipeline: Diplomatic Raw (for LLM prompt) + CLTK/Unicode & Unambiguous Expansion (for embedding) | Character-level / SLM normalization (`Transnormer` / `Gemma2:2b` calibrated cascade) | Avoids the *Abbreviation Expansion Paradox* (where expanding ambiguous Latin abbreviations degrades extraction) (`https://semdh.github.io/assets/papers2026/SemDH2026_paper_11.pdf`) [cite: 18, 19, 20, 21]. |
| **Few-Shot Selection** | Offline **Vote-k** pool curation + Runtime **Stratified Coverage MMR** ($\lambda = 0.65$) | Contrastive Prompt Retrieval (EPR) / Cross-Encoder reranking (`bge-reranker-v2-m3`) | Prevents formulaic template collapse (`Ad-instar` bias); yields +11.4% to +12.9% gain over random selection (`https://github.com/HKUNLP/icl-selective-annotation`) [cite: 18, 22, 23, 24, 25]. |

---

## 1. Embedding Models for Historical Latin and Early Modern German

### Linguistic Challenges in Historical Multilingual Corpora
Historical corpora from the medieval and early modern periods—such as the 16th-century Reformation correspondence curated in *Bullinger Digital* (`https://www.bullinger-digital.ch`) [cite: 10, 26], late medieval papal registers in the *Repertorium Germanicum* (`https://adw-goe.de/germania-sacra/hisqu`) [cite: 18], and medieval canon law collections such as Burchard of Worms' *Decretum* in the *ETP-Eval26* benchmark (`https://huggingface.co/datasets/mschonhardt/ETP-Eval26`) [cite: 27]—exhibit three structural properties that degrade standard English-centric embedding models [cite: 9, 28]. First, scholarly and administrative documents frequently employ intra-sentential code-switching between Latin and Early New High German (ENHG), requiring a unified semantic space across both language families [cite: 21, 26, 29]. Second, pre-standardized ENHG features pronounced orthographic variance—such as *wyn* or *win* for modern German *Wein*, or *unverschempter fravel* for *unverschämter Frevel*—which fragments standard subword tokenizers into uninformative character sequences [cite: 26, 28]. Third, historical vocabulary undergoes diachronic semantic shift, wherein lower-frequency and highly polysemous words evolve rapidly across centuries while high-frequency core concepts remain statistically stable [cite: 30, 31].

### Domain-Specific Classical Encoders vs. Multilingual Dense Retrievers
Empirical evaluations across classical and digital humanities benchmarks reveal a fundamental trade-off between token-level classical masked language models and modern multilingual bi-encoders. Bamman and Burns (2020) developed `Latin BERT` (`https://github.com/dbamman/latin-bert`, `https://arxiv.org/pdf/2009.10053`), training on 642.7 million Latin tokens spanning 200 BCE to the 21st century with Classical Language Toolkit (CLTK) tokenization that separates enclitics such as *-que* in *arma virumque* [cite: 32]. While `Latin BERT` excels at token-level contextual nearest-neighbor lookups and sense disambiguation—achieving a 75.4% WSD accuracy and powering word-level intertextual exploration in *Intertext.AI* (`https://aclanthology.org/2025.nlp4dh-1.35.pdf`) [cite: 32, 33]—and the RoBERTa-based `LaBERTa` achieves the highest mean average precision on strictly monolingual classical Latin retrieval in the May 2026 **Gretino** benchmark (`https://aclanthology.org/2026.lrec-1.70.pdf`) [cite: 34, 35], base masked language models produce anisotropic sentence representations unless fine-tuned with a contrastive bi-encoder objective [cite: 35, 36]. More critically, monolingual Latin models lack German subword coverage, causing them to fail on ENHG segments and bilingual code-switched passages [cite: 10, 26].

To bridge classical languages, Riemenschneider and Frank (2023) introduced `SPhilBERTa` (`https://arxiv.org/html/2308.12008v1`), distilling a multilingual sentence transformer across Latin, Ancient Greek, and English from `PhilBERTa` [cite: 33, 35, 37]. In the 2026 **Gretino** evaluation across both synthetic ("Silver") and authentic classical ("Gold") benchmarks, `SPhilBERTa` significantly outperformed `PhilBERTa`, `LaBERTa`, and `GreBERTa` on cross-lingual retrieval and suffered minimal degradation when transitioning from synthetic queries to noisy corpus passages [cite: 35]. However, because `SPhilBERTa` omits German from its pre-training mixture, it cannot natively align Early Modern German subentries with Latin heads [cite: 37].

Consequently, modern multilingual dense retrievers—specifically the `intfloat/multilingual-e5` family, `jina-embeddings-v3`, `nomic-embed-text-v2`, and `BAAI/bge-m3`—provide the strongest foundation for mixed Latin and German historical corpora [cite: 9, 10, 14, 25]. Because these models are trained on Wikipedia (including *Vicipaedia*, the Latin-language Wikipedia) and multilingual web crawls covering over 100 languages, they embed both Latin and modern High German into a shared vector space [cite: 10, 25, 32]. High German serves as the closest morphological and lexical proxy to Early New High German, while pan-Romance and Latin subword stems capture medieval and early modern Latin vocabulary [cite: 10, 18]. In the *Bullinger Digital* project (`https://dspace.library.uu.nl/bitstreams/d4cde9c7-38b2-4798-ba09-ef52e1629990/download`), researchers explicitly selected `intfloat/multilingual-e5-large` (1024 dimensions) to embed mixed Reformation Latin and ENHG correspondence [cite: 10]. Furthermore, the 2025 Massive Multilingual Text Embedding Benchmark (**MMTEB**, `https://www.alphaxiv.org/@su-hongjin`), which evaluates models across more than 500 quality-controlled tasks in 250+ languages, confirms that `multilingual-e5-large-instruct` (560M parameters) is the highest-performing publicly available multilingual embedding model under one billion parameters [cite: 14]. For epigraphic and classical multilingual clustering, `sentence-transformers/paraphrase-multilingual-mpnet-base-v2` (768d) has also demonstrated robust semantic alignment (`https://www.twstalnaker.com/resources/chr25.pdf`) [cite: 38, 39].

### Local CPU Execution vs. Client-Side API Economics
When executing local embeddings on a user's laptop CPU without a discrete GPU, standard PyTorch `sentence-transformers` pipelines incur a peak RAM footprint of 1,140 MB and suffer from sluggish thread contention [cite: 12]. Replacing PyTorch with Qdrant's **FastEmbed** library (`https://github.com/qdrant/fastembed`, `https://qdrant.github.io/fastembed/examples/Supported_Models/`), which executes quantized ONNX Runtime computation graphs with native data parallelism, reduces peak RAM consumption by **5.3x to 215 MB** and eliminates multi-gigabyte PyTorch dependencies [cite: 11, 12, 39, 40].

Empirical benchmarks on modern laptop CPUs (256-token chunks, batch size 32, Apple M3 Pro CPU with no GPU; `https://www.promptquorum.com/power-local-llm/best-embedding-models-local-rag-2026`) demonstrate that model architecture dictates local CPU indexing throughput and cross-lingual fidelity [cite: 9]. Standard English-only 1024-dimensional models such as `BAAI/bge-large-en-v1.5` (95 chunks/sec, ~55 minutes per 5K-page corpus), `mixedbread-ai/mxbai-embed-large-v1` (335M parameters, 105 chunks/sec, ~50 minutes), and `thenlper/gte-large` (335M parameters, 110 chunks/sec, ~48 minutes) achieve 91% to 94% retrieval@10 on English legal and research texts, but suffer a severe **10 to 15 percentage point drop on multilingual corpora**, with `bge-large-en-v1.5` and `mxbai-embed-large-v1` falling to 79% and 82% respectively on English-to-German/French retrieval [cite: 9]. By contrast, `nomic-embed-text-v2` utilizes a Mixture-of-Experts (MoE) architecture (475M total parameters, ~305M active per token, 768 dimensions) to achieve **580 chunks/sec on CPU**—roughly 5x faster than 1024-dimensional dense encoders—while reaching **93% retrieval@10 on cross-lingual English-to-German/French queries** (and 88% overall across all document types, including 88% on legal, 90% on research, and 84% on cross-lingual Japanese/Chinese) [cite: 9]. For maximum multilingual accuracy, `jina-embeddings-v3` achieves **92% retrieval@10 overall** and is the only model maintaining at least 87% across every tested domain (93% legal, 92% research, 87% code, and 89% multilingual), while supporting **Matryoshka Representation Learning (MRL)** to truncate vectors from 1024 to 512 or 256 dimensions without re-embedding [cite: 9]. Similarly, `snowflake-arctic-embed-l-v2.0` processes 130 chunks/sec on CPU (~40 minutes for a 5K-page corpus) with 88% English-to-German/French accuracy [cite: 9].

For `FastEmbed` deployments, `intfloat/multilingual-e5-small` (384d), `multilingual-e5-base` (768d), and `multilingual-e5-large` (1024d, 2.24 GB ONNX model weight) are supported out of the box alongside `jinaai/jina-embeddings-v2-base-de` (768d, 0.32 GB German/multilingual) and `paraphrase-multilingual-MiniLM-L12-v2` (384d, 0.22 GB) [cite: 11, 39, 41]. When using `e5` or fine-tuned bi-encoder models for asymmetric retrieval, inputs must be prepended with role prefixes (`"query: "` for search queries and `"passage: "` for corpus segments) to align the contrastive embedding space [cite: 11, 36, 42]. If the user instead configures a cloud API key on their PC, historical dictionary subentries and regest segments are characteristically brief—averaging 16 to 20 tokens in *Bullinger Digital* and ~60 to 150 tokens across broader historical apparatus [cite: 20]. At an average of 125 tokens per segment, 160,000 segments equal ~20 million tokens, and 1,000,000 segments equal ~125 million tokens, making client-side API embedding highly economical [cite: 13].

| Model Option | Execution Mode | Dimensions | CPU Speed (Chunks/s) | Multilingual / Latin-DE Retrieval Quality | Cost & Time per 160k Segments (~20M Tok) | Cost & Time per 1M Segments (~125M Tok) | License |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`intfloat/multilingual-e5-base`** | Local CPU (`FastEmbed` ONNX) | 768 | ~280 chunks/s | Validated E5 family on *Bullinger* Latin/ENHG [cite: 10, 14, 41] | **$0.00** (~9.5 min CPU) | **$0.00** (~59 min CPU) | MIT [cite: 39] |
| **`intfloat/multilingual-e5-large`** | Local CPU (`FastEmbed` ONNX) | 1024 | ~110 chunks/s | Top <1B model on MMTEB (250+ langs); used in *Bullinger Digital* [cite: 10, 14] | **$0.00** (~24 min CPU) | **$0.00** (~2.5 hr CPU) | MIT [cite: 39] |
| **`nomic-ai/nomic-embed-text-v2`** | Local CPU (ONNX / MoE) | 768 | **580 chunks/s** [cite: 9] | **93% EN→DE/FR** retrieval@10; 88% overall; 90% research [cite: 9] | **$0.00** (~4.6 min CPU) | **$0.00** (~28.7 min CPU) | Apache-2.0 [cite: 9] |
| **`jinaai/jina-embeddings-v3`** | Local CPU / Client API | 1024 → **512 / 256** (MRL) | ~120 chunks/s | **92% overall**, 89% multilingual, 93% legal, 92% research [cite: 9] | **$0.00** local / ~$0.36 API | **$0.00** local / ~$2.25 API | CC-BY-NC-4.0 / API [cite: 9, 39] |
| **`snowflake-arctic-embed-l-v2.0`** | Local CPU (ONNX) | 1024 | **130 chunks/s** [cite: 9] | 90% EN→EN; 88% EN→DE/FR retrieval@10 [cite: 9] | **$0.00** (~20.5 min CPU) | **$0.00** (~2.1 hr CPU) | Apache-2.0 [cite: 9, 39] |
| **`BAAI/bge-m3`** | Local CPU (ONNX) | 1024 (+ Sparse) | ~95 chunks/s | 100+ languages; ~88% native ZH; joint dense + sparse vectors [cite: 9, 13, 25] | **$0.00** (~28 min CPU) | **$0.00** (~2.9 hr CPU) | MIT [cite: 25] |
| **`Cohere embed-multilingual-v3.0`** | User PC API | 1024 (int8/bin) | Network-bound | Industry benchmark for non-English & European API retrieval [cite: 13] | **~$2.00** ($0.10/1M tok) | **~$12.50** ($0.10/1M tok) | Proprietary API [cite: 13] |
| **`OpenAI text-embedding-3-small`** | User PC API | 1536 → **512** (MRL) | Network-bound | MRL truncation loses only 2–5% quality; weaker than BGE-M3/Cohere on archaic text [cite: 13] | **$0.40** ($0.02/1M tok) | **$2.50** ($0.02/1M tok) | Proprietary API [cite: 13] |
| **`OpenAI text-embedding-3-large`** | User PC API | 3072 → **1024** (MRL) | Network-bound | High cross-lingual transfer; MRL truncation halves storage [cite: 13] | **$2.60** ($0.13/1M tok) | **$16.25** ($0.13/1M tok) | Proprietary API [cite: 13] |

---

## 2. Evaluation of Embedded, Low-Memory Vector Index Libraries

Operating within a self-hosted Python server and on end-user laptops without a GPU, Java runtime, or multi-gigabyte memory ceiling requires an embedded index library that provides disk-backed vector residency, pre-filtering over arbitrary hierarchical scopes, incremental indexing when corpus revisions modify only a subset of documents, and prebuilt binary wheels across Windows, macOS, and Linux [cite: 1, 4, 7, 17].

### Architectural Analysis of Candidate Vector Engines

**LanceDB (`https://docs.lancedb.com`, `https://github.com/lancedb/lancedb`)** is the premier architectural fit because it is built in Rust atop the columnar **Lance** storage format and Apache Arrow, engineered from the ground up for disk-backed random access and low-memory approximate nearest neighbor (ANN) search [cite: 8, 43, 44]. Rather than loading raw vectors into RAM like FAISS HNSW or `chromem-go` (which requires 4 GB+ of RAM at 1M $\times$ 1024d vectors and crashes 4 GB laptops past 250k vectors [cite: 1, 43]), LanceDB keeps full-precision vectors on disk and compresses the active search index via Product Quantization (`IVF_PQ`, yielding 8x–16x compression) or **RaBitQ** (`IVF_RQ`, 1-bit hypercube quantization with two corrective float32 factors per vector) [cite: 3, 8, 15]. With RaBitQ (`https://www.lancedb.com/blog/feature-rabitq-quantization`), a 1024-dimensional float32 vector shrinks from 4,096 bytes to **136 bytes** (~129.7 MB total index size for 1,000,000 vectors) [cite: 3, 45]. In side-by-side benchmarks over 1,000,000 vectors (GIST1M 960d and DBpedia 1M) on a consumer 6-core Intel 12400F CPU with an SSD and no GPU, LanceDB's RaBitQ built the complete index in **~21 seconds** (versus ~130 seconds for `IVF_PQ`), achieved **94% recall@10** (versus ~90% for `IVF_PQ`), and delivered **540 to 765 queries per second (QPS)** (~1.3–1.8 ms latency, compared to ~420 QPS for `IVF_PQ`) [cite: 3]. During query execution, LanceDB applies a disk-based refinement pass (`refine_factor=5..50`) that fetches full-precision vectors from disk only for the top candidate cluster matches, maintaining high recall while keeping working RAM below 250–350 MB [cite: 3, 8, 46]. For smaller corpora (~100k–160k vectors), LanceDB's disk-backed brute-force kNN scan computes 100,000 pairs of 1000-dimensional vectors in under 20 ms without requiring any index construction [cite: 8].

Crucially for hierarchical documents, LanceDB defaults to **scalar pre-filtering** (`prefilter=True`) via SQL `WHERE` clauses pushed down into B-tree and bitmap scalar indexes (`https://docs.lancedb.com/performance`) [cite: 15, 47, 48]. Whereas post-filtering (`prefilter=False`) selects the global top-$k$ vectors first and subsequently discards non-matching rows—frequently returning zero results when a scope filter targets a single document or rare subentry type—LanceDB's pre-filtering evaluates scalar bitmaps before vector scoring, guaranteeing full `limit(k)` results across arbitrary combinations of document, head, and subentry scopes [cite: 15]. Note that within LanceDB, `IVF_PQ` and `IVF_RQ` maintain stable latency under selective pre-filters, whereas `IVF_HNSW_SQ` exhibits higher latency variance when filters are highly selective [cite: 15]. Furthermore, when a new corpus version updates only a subset of documents, LanceDB supports **incremental reindexing** (`https://docs.lancedb.com/indexing/reindexing`): deleting modified document rows and calling `table.add()` appends new Arrow fragments, while unindexed delta rows are seamlessly searched via fast brute-force until `table.optimize()` compacts fragments, updates vector and scalar indexes incrementally, and prunes old versions according to a configurable retention window [cite: 8, 17].

**Qdrant Embedded / Qdrant Edge (`https://qdrant.tech/documentation/manage-data/storage/`)** serves as the strongest alternative [cite: 4, 49, 50]. Qdrant always stores vectors in memory-mapped (`mmap`) files on disk and provides configurable memory tiers (`on_disk=True`) alongside **Binary Quantization (BQ)** (`always_ram=True` for 1-bit quantized vectors while keeping full float32 vectors on disk; `https://qdrant.tech/articles/binary-quantization/`) [cite: 16, 49, 50, 51]. Without quantization or disk offloading, Qdrant's memory consumption follows `memory_size = 1.5 * number_of_vectors * vector_dimension * 4 bytes` (~6.1 GB raw and 8–16 GB total RAM at 1M $\times$ 1536d vectors) [cite: 4, 16]. With Binary Quantization and `on_disk=True`, RAM usage drops to ~250–450 MB at 1M vectors [cite: 16, 51]. Qdrant also supports named dense and sparse vectors in the same collection and rich JSON payload pre-filtering [cite: 50, 52]. However, the standard `qdrant-client` local path mode emulates storage in Python (which is unsuitable for 1M vectors), whereas the high-performance Rust-bound **Qdrant Edge** (`qdrant-edge`, shipping wheels for Linux x86_64/AArch64, macOS ARM64, and Windows AMD64) is architected primarily as an edge shard syncing to a central Qdrant server and requires temporarily disabling HNSW graph construction (`m=0`) during bulk loads before rebuilding the graph on CPU [cite: 4, 16].

**sqlite-vec (`https://alexgarcia.xyz/blog/2024/sqlite-vec-stable-release/index.html`, `https://github.com/asg017/sqlite-vec`)** is a zero-dependency C extension for SQLite (dual MIT/Apache-2.0 licensed) that stores vectors in chunked `vec0` virtual shadow tables and ships prebuilt binaries for Windows, macOS, and Linux (`pip install sqlite-vec`) [cite: 5, 7, 53]. Because it streams pages from disk, RAM usage is negligible (<100 MB), and it supports `bit` vectors for 32x binary compression [cite: 5, 53]. However, through stable v0.1.9, `sqlite-vec` executes **exhaustive brute-force search only** (with ANN/DiskANN and rescore features only emerging in v0.1.10+ alpha roadmaps; `https://github.com/asg017/sqlite-vec/issues/25`) [cite: 1, 5, 6, 7]. On commodity hardware, brute-force scanning of 1024-dimensional vectors stays under 100 ms only up to ~250,000 vectors (~75 ms at 100,000 vectors) [cite: 6, 7]. At 1,000,000 float32 vectors, `sqlite-vec` requires ~4 GB of disk for 1024d vectors, suffers linear query latency 2 to 3 orders of magnitude slower than ANN engines, and experiences slow initial build times due to per-insert SQLite transaction and chunk allocation overhead [cite: 1, 5].

**DuckDB VSS (`https://github.com/duckdb/duckdb-vss`, `https://duckdb.org/docs/current/core_extensions/vss`)** embeds `usearch`-backed HNSW indexes over DuckDB's fixed-size `ARRAY` (`FLOAT[dim]`) columns and pushes simple SQL predicates into the HNSW scan [cite: 2, 54, 55]. Despite its SQL ergonomics, DuckDB VSS fails the low-memory and durability requirements at 1M segments for three reasons (`https://dev.to/muhammadikhwanfathulloh/vector-similarity-search-with-duckdb-a-practical-guide-to-the-vss-extension-p5c`) [cite: 2]: first, HNSW indexes must reside entirely in RAM (~4.2–6.0 GB at 1M vectors) and **index memory does not count against DuckDB's `memory_limit` setting**, creating a high risk of silent OOM termination on small servers [cite: 2, 56]; second, on-disk index persistence is disabled by default and requires `SET hnsw_enable_experimental_persistence = true` because Write-Ahead Log (WAL) crash recovery is not yet fully implemented for custom extension indexes [cite: 2, 55]; third, row deletions are lazy—leaving deleted nodes inside the HNSW graph where they degrade recall and latency over partial corpus updates—while relational join macros (`vss_join`, `vss_match`) completely bypass the HNSW index and fall back to brute-force scans [cite: 2].

**USearch (`https://pypi.org/project/usearch/`, `https://docs.rs/usearch/latest/usearch/struct.Index.html`)**, **FAISS (CPU)**, and **hnswlib** are standalone C++/Rust ANN index primitives rather than metadata-aware vector stores [cite: 57, 58, 59]. `USearch` (Apache-2.0) offers an exceptionally compact HNSW engine with custom 40-bit integer keys (saving 37.5% identifier memory over 64-bit keys), native `f16`, `bf16`, `i8`, and `b1` (1-bit) quantization, and true memory-mapped disk serving (`Index.restore(..., view=True)`) [cite: 58, 59, 60]. However, `USearch` does not store or index metadata (`https://github.com/unum-cloud/USearch/issues/348`) [cite: 61]. Although its C++/Rust API supports passing a predicate closure (`filtered_search`) evaluated during graph traversal [cite: 58, 59, 60], filtering by complex hierarchical metadata in Python requires maintaining a separate SQLite/RocksDB database, resolving valid 64-bit keys beforehand, and bridging a C-level callback (via Numba or Cppyy), which severely degrades graph traversal when scope filters are selective [cite: 59, 61]. Similarly, `hnswlib` is strictly in-memory without native metadata filtering, and `FAISS` on CPU requires managing external `IndexIVFPQ` inverted lists, k-means centroid training, and manual `IDSelectorBitmap` synchronization alongside an external relational database [cite: 6, 57, 61, 62].

| Engine | Index Type (On-Disk) | RAM at 1M Vecs (768d–1024d) | CPU Build Time (1M Vecs) | Hierarchical Scope Filtering | Incremental Update (Partial Corpus Edit) | OS Support (Win/Mac/Linux) | License |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **LanceDB** | Disk `IVF_RaBitQ`, `IVF_PQ`, `IVF_HNSW_SQ` [cite: 3, 15] | **~180–350 MB** (streamed + page cache) [cite: 8, 46] | **~21 s** (`RaBitQ`) / ~130 s (`IVF_PQ`) [cite: 3] | **Native SQL Pre-filter** (B-tree / Bitmap pushdown) [cite: 15, 48] | **Native Append/Delete** + incremental `optimize()` [cite: 17] | Prebuilt wheels (x64 / ARM64) [cite: 1] | Apache-2.0 [cite: 1, 8] |
| **Qdrant Edge / Local** | `mmap` HNSW + Binary / Scalar Quantization [cite: 16, 49] | **~250–450 MB** (with BQ + `on_disk=True`) [cite: 16, 51] | ~180–400 s (HNSW graph build) [cite: 16] | **Native Payload Pre-filter** (JSON / nested fields) [cite: 50] | Native point upsert/delete with background HNSW merge [cite: 16, 50] | Prebuilt wheels (Win AMD64, Mac ARM64, Linux) [cite: 4] | Apache-2.0 [cite: 4] |
| **sqlite-vec** | Brute-force `vec0` chunked shadow tables [cite: 5] | **<100 MB** (SQLite page cache) [cite: 53, 62] | Slow transactional insert; no ANN build [cite: 5] | SQL `WHERE` joins (manual partition/post-filter caveats) [cite: 5, 7] | Fast OLTP `INSERT` / `DELETE` / `UPDATE` [cite: 5] | Prebuilt wheels across all platforms [cite: 1, 7, 53] | MIT / Apache-2.0 [cite: 5] |
| **DuckDB VSS** | In-RAM HNSW (via `usearch`) [cite: 2, 54] | **~4.2–6.0 GB** (unbounded by `memory_limit`) [cite: 2] | ~60–150 s (bulk parallel load) [cite: 2] | SQL pre-filter pushdown (simple predicates only) [cite: 54] | **Poor:** Lazy deletes degrade graph; experimental WAL [cite: 2] | All platforms (`INSTALL vss`) [cite: 2, 63] | MIT [cite: 54] |
| **USearch** | `mmap` HNSW (`f16` / `i8` / `b1`) [cite: 59, 60] | **~200–600 MB** (with `view=True` + `i8`/`b1`) [cite: 59, 60] | ~45–120 s [cite: 59] | **No metadata store**; requires external DB + predicate callback [cite: 59, 61] | Supports insert/remove + expensive `compact()` [cite: 60] | Prebuilt wheels across all platforms [cite: 58, 59] | Apache-2.0 [cite: 58] |
| **FAISS (CPU)** | In-RAM HNSW or On-Disk `IVFPQ` [cite: 43, 62] | ~300 MB (`IVFPQ`) to ~5.5 GB (`HNSW`) [cite: 1, 43] | ~60–180 s (requires k-means training) [cite: 6] | **No metadata store**; requires `IDSelectorBitmap` glue [cite: 61] | Requires manual ID mapping & periodic re-training [cite: 6] | Conda/pip wheels (Win/Mac/Linux) | MIT |

---

## 3. Local-First Index Topology and Content-Addressed Versioning

### Client-Side Embedding Execution and Dual-Mode Index Hosting
Because all model calls—whether local ONNX inference via `FastEmbed` or external API requests via personal keys—must originate from the user's PC rather than the server, **embedding generation and primary content-addressed vector caching are strictly executed on the client PC** [cite: 11, 13]. However, because LanceDB stores its tables and indexes as self-contained, immutable columnar fragment files on disk (`https://docs.lancedb.com/faq/faq-oss`), the vector index itself supports a unified dual-mode deployment across user laptops and the shared low-RAM Python server [cite: 8, 17].

In standalone laptop mode, the researcher's PC runs the Python server locally, writes new segment embeddings directly into `./data/corpus.lance`, and executes `table.create_index(..., index_type="IVF_RQ")` or `table.optimize()` on the laptop CPU [cite: 3, 15, 17]. In collaborative server mode, the low-RAM Python server never loads an embedding model. Instead, when a user updates a corpus version on their PC, the client pipeline computes embeddings only for the modified segments and transmits either the compact Arrow/Parquet delta batch to the server's REST endpoint—where the server appends the fragment and runs `table.optimize()` in a few seconds within a <350 MB RAM envelope—or syncs the updated `.lance` fragment directory directly to the server via `rsync`, Git-LFS, or HTTP object storage [cite: 3, 8, 17]. During interactive research or prompt construction, the user's PC (or the lightweight server API) executes scope-filtered vector retrieval and MMR example selection in under 10 milliseconds, returning the selected historical passages to the user's PC where the final LLM prompt is assembled and dispatched using the user's personal API credentials [cite: 3, 46].

http://googleusercontent.com/visual_element_1

### Content-Addressed Versioning and Two-Tier Merkle Deduplication
To guarantee that unchanged documents—and unchanged subentries within a partially edited document—are never re-embedded across corpus revisions [cite: 13], the versioning layer implements a two-tier cryptographic content-addressing scheme decoupling segment identity from structural location. At the leaf level, every segment is assigned a deterministic 128-bit or 256-bit content hash (`seg_hash`) computed over the canonicalized text and the exact pipeline configuration parameters that govern its numerical vector representation:

$$\text{seg\_hash} = \text{SHA256}\left(\text{UTF8}(\text{norm\_text}) \parallel \text{prep\_ver} \parallel \text{model\_id} \parallel \text{dim}\right)$$

Crucially, structural identifiers such as `doc_id`, `entry_id`, and `subentry_num` are intentionally excluded from `seg_hash`. If an editor renumbers subentries, splits an entry, or moves a passage between documents, or if an identical formulaic clause recurs across hundreds of medieval charters and decretals [cite: 18, 27, 64], its `seg_hash` remains invariant and its precomputed vector is resolved immediately from the cache without invoking the embedding model [cite: 13].

At the document level, each document header stores a roll-up Merkle hash (`doc_merkle_hash`) computed over the ordered sequence of its constituent segment hashes and document-level metadata:

$$\text{doc\_merkle_hash} = \text{SHA256}\left(\text{seg\_hash}_1 \parallel \text{seg\_hash}_2 \parallel \dots \parallel \text{seg\_hash}_m \parallel \text{metadata\_json}\right)$$

When ingesting a new corpus commit (e.g., transitioning from `corpus_v14` to `corpus_v15` where only 1,500 out of 200,000 documents were edited), the synchronization routine first compares `doc_merkle_hash` values against the existing manifest. The 99.25% of documents with matching Merkle hashes are bypassed in $O(1)$ time. Within the 0.75% of documents whose Merkle hash changed, the pipeline queries LanceDB (or a persistent `embedding_cache.parquet` dictionary) for any `seg_hash` already present on disk. If an editor corrected a typo in subentry 3 of a 15-subentry lexical article, the head and the remaining 14 subentries hit the content-addressed cache; only the single modified subentry triggers an embedding call. The stale rows belonging to the modified `doc_id`s are deleted from LanceDB, the updated document rows (combining cached vectors and the newly computed vector) are appended in a single Arrow batch, and `table.optimize()` incrementally updates the RaBitQ and scalar indexes [cite: 8, 17].

---

## 4. Abbreviation Expansion Before Embedding: Empirical Evidence and the Expansion Paradox

### The Abbreviation Expansion Paradox in Medieval Latin (SemDH 2026)
A central methodological question in historical NLP is whether expanding scribal and editorial abbreviations prior to generating embeddings measurably improves retrieval and downstream extraction. Recent empirical research demonstrates that **naive dictionary or rule-based in-place expansion of historical abbreviations is frequently counter-productive**. In a landmark June 2026 evaluation on the *Repertorium Germanicum* (RG)—a densely abbreviated medieval Latin corpus of papal registers indexed by the German Historical Institute in Rome (`https://semdh.github.io/assets/papers2026/SemDH2026_paper_11.pdf`)—researchers tested schema-driven information extraction (GLiNER2 over a DeBERTa-v3 / multilingual backbone) across four experimental conditions varying model variant (large vs. multilingual) and preprocessing strategy (raw abbreviated text vs. dictionary-expanded text using the editors' official list of **733 abbreviation entries, of which 191, or 26.1%, are ambiguous**) [cite: 18].

The study uncovered what the authors term the **Abbreviation Expansion Paradox**: explicitly expanding Latin abbreviations—designed to reduce lexical opacity—failed to improve overall information extraction and actively degraded performance on specific tasks [cite: 18]. Specifically, preprocessing text with dictionary abbreviation expansion systematically degraded the extraction of archival source references (`hat_Fundstelle`), where unexpanded raw text consistently outperformed expanded text [cite: 18]. Simultaneously, abbreviation expansion aggravated false-positive entity over-generation in the large model, inflating extracted location entities (`Ort`) from **81 instances in raw text to 93 instances in expanded text**, because expanding structural markers like `eccl.` into `[ecclesia]` generated longer noun phrases that the model misclassified as standalone named entities rather than structural slot delimiters [cite: 18]. Furthermore, expansion had a negligible or neutral impact on entity boundary detection and proved completely irrelevant to subtype discrimination: across all configurations, models suffered from "Ad-instar conflation bias," collapsing onto `Ad-instar-Ablass` as the dominant indulgence subtype (53 to 134 instances, with the large-raw configuration `O4` collapsing to 97 `Ad-instar` instances and only 1 generic `Ablass` after treating any Latin phrase following `indulg.` as evidence of an *Ad-instar* grant) while failing to distinguish `Plenarablass` or `Jubilaeumsablass` [cite: 18].

Three underlying mechanisms explain why naive expansion fails on historical corpora [cite: 18]. First, in standardized editions like the *Repertorium Germanicum*, controlled abbreviations are already consistent structural tokens (and are directly annotated in domain ontologies via `stringInRG` properties) [cite: 18]. Second, multilingual encoders exposed to Romance languages (`multilingual-e5`, `bge-m3`, multilingual `GLiNER2`) naturally decode standardized Latin administrative stems (`eccl.`, `indulg.`, `episc.`) through cross-lingual subword overlap with Italian and Spanish cognates (*chiesa*/*iglesia*, *indulgenza*/*indulgencia*) without explicit expansion [cite: 18]. Third, the primary barrier in parsing historical regests and dictionary entries is not lexical opacity, but the **formulaic slot structure** of the text, where punctuation conventions (colons acting as slot separators, date patterns as anchors, and register formulas as closing signals) carry structural rather than prose syntactic meaning; explicit structural slot-boundary tagging is consequently far more effective than lexical expansion [cite: 18].

### When Normalization Helps and How Expansion Methods Compare
While substituting ambiguous lexical abbreviations corrupts syntactic context, **orthographic normalization and unambiguous paleographic grapheme resolution** measurably improve cross-lingual and asymmetric retrieval (where a modern German or normalized Latin query searches raw diplomatic segments) [cite: 10, 20, 26]. In the *Bullinger Digital* machine translation and retrieval workflow (`https://aclanthology.org/2022.lt4hala-1.7.pdf`), applying the **CLTK Latin normalizer** (`v` $\to$ `u`, `j` $\to$ `i`, canonicalizing ligatures and Unicode NFD/NFC forms) across 215,961 training segments in Experiment E8 improved translation quality by **+0.6 BLEU points** (raising Bullinger correspondence scores from 18.90 to 19.50 BLEU and Bible test segments to 28.63 BLEU, matching commercial NMT baselines) [cite: 20, 65]. For Early New High German, character-level neural normalization (Bollmann et al., 2017, achieving 82.7% word accuracy) and modern LLM/SLM normalizers such as Yannic Bracke's **Transnormer** (`https://zfdg.de/sites/default/files/pdf_uploads/2025_008_Pollin-et-al_Generative-AI.pdf`) effectively align archaic spelling variants (*wyn*/*win* $\to$ *Wein*, *fast yfrig* $\to$ *fest eifrig*) [cite: 21, 26].

When context-aware abbreviation disambiguation is attempted via local Small Language Models (SLMs), empirical benchmarks from March 2026 (`https://arxiv.org/html/2603.23678v2`) evaluating single-pass and cascaded detection-and-expansion models demonstrate wide variance in expansion fidelity and necessitate strict confidence-score calibration to filter out speculative hallucinations [cite: 19]. As detailed in the comparison table below, `Gemma2:2b` outperforms larger 3B and 7B alternatives on both detection accuracy ($0.811 \pm 0.392$) and expansion ROUGE-L ($0.729$), whereas `Llama3.2:3b` ($0.643$ ROUGE-L) and `Mistral:7b` ($0.606$ ROUGE-L) trail substantially [cite: 19]. For glossary-driven corpora where abbreviations are defined inline or extracted into synonym clusters, feature-based classifiers such as **ILLOD+** (`https://doi.org/10.1016/j.infsof.2023.107203`), which extend the Schwartz and Hearst algorithm (`https://academic.oup.com/jamiaopen/article/8/1/ooae147/7933297`) using recursive character distribution analysis, Levenshtein/Jaro-Winkler surface similarity, and FastText cosine thresholds, accurately pair uncontrolled abbreviations with corpus term candidates without generative hallucination [cite: 66, 67, 68].

| Preprocessing / Expansion Strategy | Target Mechanism & Scope | Empirical Performance / Benchmark Data | Operational Recommendation |
| :--- | :--- | :--- | :--- |
| **CLTK Orthographic + Unambiguous Grapheme Rules** | Normalizes Unicode NFC/NFD, Latin `v/u` and `j/i`, Tironian/scribal symbols (`⁊`$\to$*et*, `ꝑ`$\to$*per*, `ꝓ`$\to$*pro*, `dñs`$\to$*dominus*), leaving ambiguous stems intact [cite: 20, 32, 65]. | **+0.6 BLEU gain** in *Bullinger Digital* (19.50 BLEU on Bullinger, 28.63 on Bible across 215,961 segments); zero ambiguity noise [cite: 20]. | **Mandatory Default** for generating `norm_text` prior to embedding [cite: 20]. |
| **Exhaustive Dictionary Expansion (RG List)** | Replaces all abbreviations with editorial expansions (733 entries; 191 / 26.1% ambiguous in *Repertorium Germanicum*) [cite: 18]. | **Degrades `Fundstelle` extraction**; inflates false-positive `Ort` entities (**93 vs. 81 raw**); fails to fix `Ad-instar` collapse (97/98 instances) [cite: 18]. | **Reject for ambiguous forms**; never overwrite raw text sent to the LLM prompt [cite: 18]. |
| **SLM Context-Aware Expansion (`Gemma2:2b`)** | Single-pass or cascaded LLM detection & expansion with confidence calibration (`https://arxiv.org/html/2603.23678v2`) [cite: 19, 69]. | Det. Acc: **0.811 ± 0.392**; BLEU: **0.699**; METEOR: **0.704**; ROUGE-L: **0.729** (Raw) / **0.727** (Clean) [cite: 19]. | **Optional offline pass** for opaque ENHG/Latin passages only when confidence score exceeds threshold [cite: 19]. |
| **SLM Context-Aware Expansion (`Foundation` / `Llama3.2:3b` / `Mistral:7b`)** | Local SLM expansion alternatives evaluated on raw and clean text [cite: 19]. | `Foundation`: **0.785** Det. Acc, **0.680** ROUGE-L; `Llama3.2:3b`: **0.687** Det. Acc, **0.643** ROUGE-L; `Mistral:7b`: **0.624** Det. Acc, **0.606** ROUGE-L [cite: 19]. | **Avoid `Llama3.2:3b` and `Mistral:7b`** for zero-shot expansion due to lower calibration and accuracy [cite: 19]. |
| **Structural Slot-Boundary Tagging** | Preserves abbreviated surface tokens (`indulg.`, `eccl.`) while tagging colons, date anchors, and closing register formulas [cite: 18]. | Directly resolves structural slot ambiguity in medieval Latin regests where lexical expansion fails [cite: 18]. | **Apply to `raw_text`** when formatting few-shot demonstrations for the LLM [cite: 18]. |

To evaluate whether a custom expansion rule helps on a specific historical corpus before re-embedding 1,000,000 segments, construct a 300-pair gold/silver retrieval test set modeled on **Gretino** (`https://aclanthology.org/2026.lrec-1.70/`) and **ETP-Eval26** (`https://huggingface.co/datasets/mschonhardt/ETP-Eval26`) [cite: 27, 34, 35]. Measure **Recall@10** and **Mean Average Precision (MAP)** across unexpanded diplomatic text, CLTK-normalized text with unambiguous grapheme expansion, and full dictionary expansion, alongside an extrinsic few-shot LLM extraction F1 test on 50 held-out segments [cite: 35, 70].

---

## 5. Few-Shot Example Selection: Similarity, Diversity (MMR), and Label Coverage

### Overcoming Formulaic Redundancy in Historical In-Context Learning
When selecting few-shot examples from a vector index to guide LLM information extraction or translation, naive top-$k$ cosine similarity (`KNN`) routinely fails on historical texts because archival corpora contain dense clusters of near-duplicate scribal formulas [cite: 18, 36]. If a target segment contains a standard papal indulgence formula or dictionary headword pattern, pure cosine similarity retrieves $k$ nearly identical segments from the same register volume or scribe, starving the LLM prompt of edge-case demonstrations and inducing majority-label collapse (such as the 97-to-1 `Ad-instar-Ablass` collapse observed in the *Repertorium Germanicum*) [cite: 18].

State-of-the-art in-context learning research resolves this bottleneck through a three-part retrieval framework that combines **offline selective annotation**, **runtime Maximum Marginal Relevance (MMR)**, and **explicit label/slot coverage**:

First, because few-shot prompts require gold-annotated examples, **Selective Annotation (`Vote-k`)** developed by Su et al. (ICLR 2023, `https://openreview.net/pdf?id=qY1hlv7gwg`, `https://github.com/HKUNLP/icl-selective-annotation`) optimizes which unlabeled corpus segments human experts should annotate in advance [cite: 24, 71]. `Vote-k` constructs a directed $k$-nearest-neighbor cosine similarity graph over the corpus embeddings and iteratively selects a pool $L \subset X$ (under annotation budget $M$) that balances local vertex degree (representativeness, ensuring test instances find close demonstrations) with graph dispersion (diversity, penalizing candidates close to already-selected vertices) [cite: 24]. Across 10 diverse NLP benchmarks, `Vote-k` delivers a **12.9% relative gain at an annotation budget of 18 examples and an 11.4% relative gain at a budget of 100 examples** compared to random annotation, matching supervised fine-tuning performance at 10x to 100x lower annotation cost while substantially improving robustness under domain shift [cite: 24]. Complementary research on influence-driven selective annotation (**IDEAL**, `https://arxiv.org/html/2310.10873v3`) and prompt retrieval training (**EPR**, Rubin et al., NAACL 2022, `https://aclanthology.org/2022.naacl-main.191/`) further confirms that curating the demonstration pool around informative, non-redundant exemplars is the primary determinant of few-shot accuracy [cite: 72, 73, 74].

Second, at query time, **Maximum Marginal Relevance (MMR)** (Ye et al., 2022, `https://arxiv.org/html/2305.14210v2`; and Diversity-based In-Context Learning, **DICL**, 2025, `https://www.alphaxiv.org/abs/2505.01842`) replaces static top-$k$ selection by fetching an initial pre-filtered candidate pool $C$ (e.g., top $M=50$ matches from LanceDB) and greedily constructing the $k$-shot prompt set $S$ by penalizing similarity to already-selected examples [cite: 22, 75, 76].

Third, **Coverage-Based Example Selection** (Gupta & Gardner, 2023, `https://www.semanticscholar.org/paper/52350cfb03f4cccdbe141727334a5083bd613222`, `https://www.researchgate.net/publication/376405171_Coverage-based_Example_Selection_for-In-Context_Learning`) extends diversity from continuous embedding space into discrete structural and label space [cite: 23, 77]. In structured historical extraction, if an LLM must extract rare entity subtypes (`Plenarablass`, `Jubilaeumsablass`), archival references (`hat_Fundstelle`), and diocesan relations (`hat_Dioezese`) [cite: 18], the few-shot selector must ensure that the chosen demonstrations $S$ collectively exhibit as many distinct target schema labels and structural slot patterns as possible [cite: 23]. Encoding each annotated segment's present schema labels as a 64-bit integer bitmask (`label_bitmap`) allows the runtime MMR selector to add a submodular coverage bonus for uncovered labels alongside a parent-document uniqueness constraint, guaranteeing both semantic proximity to the query and complete ontological coverage across the prompt [cite: 18, 23]. For equivalence and near-duplicate checks across chosen scopes (use case *b*) or intertextual passage discovery (use case *c*), the pipeline bypasses the diversity penalty ($\lambda = 1.0$) and optionally applies a lightweight ONNX cross-encoder reranker such as `BAAI/bge-reranker-v2-m3` or `Xenova/ms-marco-MiniLM-L-6-v2` (0.08 GB in `FastEmbed`) over the top-50 candidates to capture token-level interactions [cite: 11, 25, 36, 39].

---

## 6. Proposed End-to-End Pipeline Implementation

The complete pipeline (**Normalize/Expand $\to$ Content-Addressed Embed $\to$ Disk Index $\to$ Hierarchical Scope Filter $\to$ Stratified Coverage-MMR Selection**) is implemented below as a self-contained, versioned Python module using `lancedb`, `pyarrow`, and `fastembed` [cite: 8, 11, 15].

### Hierarchical Metadata Schema for Flexible Scope Filtering
To support arbitrary hierarchical scopes—single documents, sets of documents, all `head` segments globally, numbered `subentry` segments of a specific subtype, or complex boolean combinations—each segment record in LanceDB stores denormalized structural metadata columns backed by on-disk B-tree and bitmap scalar indexes [cite: 15, 48]:
1. `seg_hash` (`string`, B-tree index): 32-character hex SHA-256 content address over normalized text, preprocessing version, model ID, and vector dimensionality.
2. `doc_id` (`string`, B-tree index): Parent document identifier (e.g., `"RG_IV_01492"` or `"Bullinger_Ep_0412"`).
3. `entry_id` (`string`, B-tree index): Identifier of the parent lexical entry or chapter within the document.
4. `seg_type` (`string`, Bitmap index): Structural tier (`"head"`, `"subentry"`, `"gloss"`, `"closing_formula"`).
5. `subentry_type` (`string`, Bitmap index): Semantic or editorial classification of the subentry (e.g., `"etymology"`, `"sense_definition"`, `"citation"`, `"indulgence_grant"`).
6. `subentry_num` (`int32`, B-tree index): Hierarchical sequence number (`0` for entry head, `1..N` for numbered subentries).
7. `hierarchy_path` (`string`, B-tree index): Materialized slash-delimited path (e.g., `"RG_IV_01492/entry_03/sub_02"`), allowing prefix queries (`hierarchy_path LIKE 'RG_IV_01492/entry_03/%'`) to execute as contiguous B-tree range scans during LanceDB pre-filtering [cite: 15, 48].
8. `has_gold_labels` (`bool`, Bitmap index) and `label_bitmap` (`int64`): Indicates whether the segment is a verified few-shot candidate from the `Vote-k` pool and encodes its active ontology labels as a bitmask for coverage-aware MMR [cite: 23, 24].
9. `raw_text` and `norm_text` (`string`): Preserves the exact diplomatic transcription (with structural slot markers) for LLM prompt injection while storing the normalized string used for embedding [cite: 18, 20].

### Coded Reference Pipeline (Python)

```python
import hashlib
import re
import unicodedata
from datetime import timedelta
from typing import Dict, List, Optional, Sequence
import numpy as np
import pyarrow as pa
import lancedb
from fastembed import TextEmbedding

# 1. DUAL-TEXT PREPROCESSING (Diplomatic Raw for Prompt; CLTK + Unambiguous for Embedding)
UNAMBIGUOUS_ABBR = {
    r"\bdñs\b": "dominus",
    r"\bdñi\b": "domini",
    r"\beps\b": "episcopus",
    r"\bapts\b": "apostolicus",
    "⁊": "et",
    "ꝑ": "per",
    "ꝓ": "pro",
}
PREP_VERSION = "v1.2_cltk_unambig"

def normalize_for_embedding(raw_text: str, is_query: bool = False) -> str:
    """Applies Unicode NFC, CLTK Latin u/v & i/j normalization, and unambiguous expansion."""
    text = unicodedata.normalize("NFC", raw_text).strip()
    for pattern, repl in UNAMBIGUOUS_ABBR.items():
        text = re.sub(pattern, repl, text, flags=re.IGNORECASE)
    text = text.replace("v", "u").replace("V", "U").replace("j", "i").replace("J", "I")
    prefix = "query: " if is_query else "passage: "
    return prefix + " ".join(text.split())

def tag_structural_slots_for_prompt(raw_text: str) -> str:
    """Annotates formulaic slot delimiters (colons, closing register markers) without altering abbreviations."""
    tagged = re.sub(r"\s*:\s*", " <SLOT_SEP> ", raw_text)
    tagged = re.sub(r"\b(dat\.|act\.)\s+", r"<DATE_ANCHOR> \1 ", tagged, flags=re.IGNORECASE)
    return tagged

def compute_segment_hash(norm_text: str, model_id: str, dim: int) -> str:
    payload = f"{norm_text}|{PREP_VERSION}|{model_id}|{dim}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:32]

def compute_doc_merkle_hash(seg_hashes: Sequence[str], doc_meta_str: str = "") -> str:
    joined = "|".join(seg_hashes) + "|" + doc_meta_str
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:32]

# 2. CONTENT-ADDRESSED CLIENT EMBEDDING & LANCEDB DISK INDEXING
class HistoricalVectorEngine:
    def __init__(self, db_uri: str, model_id: str = "intfloat/multilingual-e5-base", dim: int = 768):
        self.db = lancedb.connect(db_uri)
        self.model_id = model_id
        self.dim = dim
        self.embedder: Optional[TextEmbedding] = None
        self.schema = pa.schema([
            pa.field("seg_hash", pa.string()),
            pa.field("doc_id", pa.string()),
            pa.field("doc_merkle_hash", pa.string()),
            pa.field("entry_id", pa.string()),
            pa.field("seg_type", pa.string()),
            pa.field("subentry_type", pa.string()),
            pa.field("subentry_num", pa.int32()),
            pa.field("hierarchy_path", pa.string()),
            pa.field("lang", pa.string()),
            pa.field("has_gold_labels", pa.bool_()),
            pa.field("label_bitmap", pa.int64()),
            pa.field("raw_text", pa.string()),
            pa.field("norm_text", pa.string()),
            pa.field("vector", pa.list_(pa.float32(), dim)),
        ])
        if "segments" not in self.db.table_names():
            self.table = self.db.create_table("segments", schema=self.schema)
        else:
            self.table = self.db.open_table("segments")

    def _get_embedder(self) -> TextEmbedding:
        if self.embedder is None:
            self.embedder = TextEmbedding(model_name=self.model_id)
        return self.embedder

    def sync_corpus_version(self, docs: List[Dict]) -> Dict[str, int]:
        """Skips unchanged documents via Merkle hash and reuses cached segment vectors via seg_hash."""
        existing_doc_hashes: Dict[str, str] = {}
        if len(self.table) > 0:
            ds = self.table.to_lance()
            for batch in ds.to_batches(columns=["doc_id", "doc_merkle_hash"], batch_size=50_000):
                for d_id, m_hash in zip(batch["doc_id"].to_pylist(), batch["doc_merkle_hash"].to_pylist()):
                    existing_doc_hashes[d_id] = m_hash

        changed_docs_segments: List[Dict] = []
        changed_doc_ids: List[str] = []
        skipped_docs = 0

        for doc in docs:
            doc_id = doc["doc_id"]
            segs = doc["segments"]
            for s in segs:
                s["doc_id"] = doc_id
                s["norm_text"] = normalize_for_embedding(s["raw_text"], is_query=False)
                s["seg_hash"] = compute_segment_hash(s["norm_text"], self.model_id, self.dim)
            merkle = compute_doc_merkle_hash([s["seg_hash"] for s in segs], doc.get("meta", ""))
            if existing_doc_hashes.get(doc_id) == merkle:
                skipped_docs += 1
                continue
            changed_doc_ids.append(doc_id)
            for s in segs:
                s["doc_merkle_hash"] = merkle
                changed_docs_segments.append(s)

        if not changed_docs_segments:
            return {"skipped_docs": skipped_docs, "reused_segs": 0, "embedded_segs": 0}

        # Lookup existing seg_hash vectors on disk to avoid re-embedding unchanged subentries
        unique_hashes = list({s["seg_hash"] for s in changed_docs_segments})
        cached_vecs: Dict[str, List[float]] = {}
        if len(self.table) > 0:
            for i in range(0, len(unique_hashes), 1000):
                chunk = unique_hashes[i : i + 1000]
                in_sql = ", ".join(f"'{h}'" for h in chunk)
                rows = (
                    self.table.search()
                    .where(f"seg_hash IN ({in_sql})")
                    .select(["seg_hash", "vector"])
                    .limit(len(chunk))
                    .to_list()
                )
                for r in rows:
                    cached_vecs[r["seg_hash"]] = r["vector"]

        novel_hashes = [h for h in unique_hashes if h not in cached_vecs]
        if novel_hashes:
            hash_to_norm = {s["seg_hash"]: s["norm_text"] for s in changed_docs_segments if s["seg_hash"] in novel_hashes}
            keys = list(hash_to_norm.keys())
            texts = [hash_to_norm[k] for k in keys]
            for k, vec in zip(keys, self._get_embedder().embed(texts, batch_size=64)):
                v_norm = (vec / (np.linalg.norm(vec) + 1e-12)).astype(np.float32)
                cached_vecs[k] = v_norm.tolist()

        if changed_doc_ids and len(self.table) > 0:
            del_sql = ", ".join(f"'{d}'" for d in changed_doc_ids)
            self.table.delete(f"doc_id IN ({del_sql})")

        for s in changed_docs_segments:
            s["vector"] = cached_vecs[s["seg_hash"]]

        self.table.add(changed_docs_segments)
        return {
            "skipped_docs": skipped_docs,
            "reused_segs": len(unique_hashes) - len(novel_hashes),
            "embedded_segs": len(novel_hashes),
        }

    def build_or_optimize_indexes(self, force_rebuild: bool = False) -> None:
        """Builds RaBitQ 1-bit disk index + scalar indexes or runs incremental compaction."""
        if force_rebuild and len(self.table) >= 50_000:
            self.table.create_index(metric="cosine", index_type="IVF_RQ", num_partitions=256)
            for col in ["seg_hash", "doc_id", "entry_id", "hierarchy_path", "subentry_num"]:
                self.table.create_scalar_index(col, index_type="BTREE")
            for col in ["seg_type", "subentry_type", "lang", "has_gold_labels"]:
                self.table.create_scalar_index(col, index_type="BITMAP")
        else:
            self.table.optimize(cleanup_older_than=timedelta(days=1))

    # 3. FLEXIBLE HIERARCHICAL SCOPE SEARCH + STRATIFIED COVERAGE-MMR SELECTION
    def search_scope(
        self,
        query_raw_text: str,
        k: int = 5,
        fetch_k: int = 50,
        doc_ids: Optional[Sequence[str]] = None,
        seg_types: Optional[Sequence[str]] = None,
        subentry_types: Optional[Sequence[str]] = None,
        hierarchy_prefix: Optional[str] = None,
        only_gold_examples: bool = False,
        mode: str = "few_shot_mmr",  # "few_shot_mmr" | "near_duplicate" | "similar_passages"
        lambda_mult: float = 0.65,
        coverage_weight: float = 0.15,
        min_similarity: Optional[float] = None,
    ) -> List[Dict]:
        q_norm = normalize_for_embedding(query_raw_text, is_query=(mode != "near_duplicate"))
        q_vec = next(self._get_embedder().embed([q_norm]))
        q_vec = (q_vec / (np.linalg.norm(q_vec) + 1e-12)).astype(np.float32)

        predicates = []
        if doc_ids:
            predicates.append("doc_id IN (" + ", ".join(f"'{d}'" for d in doc_ids) + ")")
        if seg_types:
            predicates.append("seg_type IN (" + ", ".join(f"'{t}'" for t in seg_types) + ")")
        if subentry_types:
            predicates.append("subentry_type IN (" + ", ".join(f"'{st}'" for st in subentry_types) + ")")
        if hierarchy_prefix:
            predicates.append(f"hierarchy_path LIKE '{hierarchy_prefix}%'")
        if only_gold_examples:
            predicates.append("has_gold_labels = true")
        where_clause = " AND ".join(predicates) if predicates else None

        q_builder = self.table.search(q_vec.tolist()).metric("cosine").refine_factor(20).limit(fetch_k)
        if where_clause:
            q_builder = q_builder.where(where_clause, prefilter=True)
        candidates = q_builder.to_list()
        if not candidates:
            return []

        cand_vecs = np.array([c["vector"] for c in candidates], dtype=np.float32)
        q_sims = cand_vecs @ q_vec

        # Mode B & C: Near-duplicate equivalence or pure passage similarity
        if mode in ("near_duplicate", "similar_passages"):
            results = []
            for idx, cand in enumerate(candidates):
                sim = float(q_sims[idx])
                if min_similarity is not None and sim < min_similarity:
                    continue
                item = {col: v for col, v in cand.items() if col != "vector"}
                item["cosine_similarity"] = sim
                results.append(item)
            return results[:k]

        # Mode A: Stratified Coverage-MMR for Few-Shot Prompt Construction
        selected_indices: List[int] = []
        covered_mask: int = 0
        seen_docs = set()

        while len(selected_indices) < min(k, len(candidates)):
            best_score = -1e9
            best_idx = -1
            for idx, cand in enumerate(candidates):
                if idx in selected_indices:
                    continue
                if cand["doc_id"] in seen_docs and len(candidates) > k:
                    continue
                rel = float(q_sims[idx])
                red = max(float(cand_vecs[idx] @ cand_vecs[j]) for j in selected_indices) if selected_indices else 0.0
                uncovered_bits = bin(int(cand.get("label_bitmap", 0)) & ~covered_mask).count("1")
                cov_bonus = coverage_weight * (uncovered_bits / 8.0)
                score = (lambda_mult * rel) - ((1.0 - lambda_mult) * red) + cov_bonus
                if score > best_score:
                    best_score = score
                    best_idx = idx
            if best_idx == -1:
                break
            selected_indices.append(best_idx)
            covered_mask |= int(candidates[best_idx].get("label_bitmap", 0))
            seen_docs.add(candidates[best_idx]["doc_id"])

        output = []
        for i in selected_indices:
            row = {col: v for col, v in candidates[i].items() if col != "vector"}
            row["prompt_ready_text"] = tag_structural_slots_for_prompt(row["raw_text"])
            row["cosine_similarity"] = float(q_sims[i])
            output.append(row)
        return output
```

---

## 7. Expected Resource Footprint at 160,000 and 1,000,000 Segments

To ground capacity planning across both laptop and thin-server environments, the first table below presents the exact raw and quantized vector storage requirements across standard embedding dimensions (384d to 1536d) [cite: 3, 5, 45], followed by the complete end-to-end operational resource profile at **160,000 segments** and **1,000,000 segments** [cite: 3, 9, 12, 45].

### Vector Storage Scaling Across Dimensions and Quantization Tiers

| Segment Scale & Vector Dimension | Uncompressed `FP32` (4 Bytes/dim) | Half-Precision `FP16` (2 Bytes/dim) | Scalar Quantized `INT8 / SQ8` (1 Byte/dim) | `1-Bit RaBitQ` Index (1 Bit/dim + 8B Corrective) |
| :--- | :--- | :--- | :--- | :--- |
| **160,000 Segments @ 384d** (`e5-small` / `MiniLM`) | 234.4 MB [cite: 45] | 117.2 MB [cite: 45] | 58.6 MB [cite: 45] | **8.5 MB** [cite: 45] |
| **160,000 Segments @ 512d** (`jina-v3` / `OpenAI` MRL) | 312.5 MB [cite: 45] | 156.2 MB [cite: 45] | 78.1 MB [cite: 45] | **11.0 MB** [cite: 45] |
| **160,000 Segments @ 768d** (`e5-base` / `nomic-v2`) | 468.8 MB [cite: 45] | 234.4 MB [cite: 45] | 117.2 MB [cite: 45] | **15.9 MB** [cite: 45] |
| **160,000 Segments @ 1024d** (`e5-large` / `bge-m3`) | 625.0 MB [cite: 45] | 312.5 MB [cite: 45] | 156.2 MB [cite: 45] | **20.8 MB** [cite: 45] |
| **160,000 Segments @ 1536d** (`OpenAI-3-small` full) | 937.5 MB [cite: 45] | 468.8 MB [cite: 45] | 234.4 MB [cite: 45] | **30.5 MB** [cite: 45] |
| **1,000,000 Segments @ 384d** (`e5-small` / `MiniLM`) | 1,464.8 MB (~1.43 GB) [cite: 45] | 732.4 MB [cite: 45] | 366.2 MB [cite: 45] | **53.4 MB** [cite: 45] |
| **1,000,000 Segments @ 512d** (`jina-v3` / `OpenAI` MRL) | 1,953.1 MB (~1.91 GB) [cite: 45] | 976.6 MB [cite: 45] | 488.3 MB [cite: 45] | **68.7 MB** [cite: 45] |
| **1,000,000 Segments @ 768d** (`e5-base` / `nomic-v2`) | 2,929.7 MB (~2.86 GB) [cite: 45] | 1,464.8 MB (~1.43 GB) [cite: 45] | 732.4 MB [cite: 45] | **99.2 MB** [cite: 45] |
| **1,000,000 Segments @ 1024d** (`e5-large` / `bge-m3`) | 3,906.2 MB (~3.81 GB) [cite: 45] | 1,953.1 MB (~1.91 GB) [cite: 45] | 976.6 MB [cite: 45] | **129.7 MB** (~136 B/vec) [cite: 3, 45] |
| **1,000,000 Segments @ 1536d** (`OpenAI-3-small` full) | 5,859.4 MB (~5.72 GB) [cite: 5, 45] | 2,929.7 MB (~2.86 GB) [cite: 45] | 1,464.8 MB (~1.43 GB) [cite: 45] | **190.7 MB** [cite: 45] |

### End-to-End System Resource Profile (160k vs. 1M Segments)

| System Resource Metric | 160,000 Segments (768d) | 160,000 Segments (1024d) | 1,000,000 Segments (768d) | 1,000,000 Segments (1024d) |
| :--- | :--- | :--- | :--- | :--- |
| **Text Payload & Scalar Indexes on Disk** | ~95 MB (Lance compressed) | ~95 MB (Lance compressed) | ~580 MB (Lance compressed) | ~580 MB (Lance compressed) |
| **Total Disk Footprint (`FP32` Base + `RaBitQ` + Text)** | **~580 MB** (`~345 MB` with `FP16` base) [cite: 45] | **~741 MB** (`~428 MB` with `FP16` base) [cite: 45] | **~3.61 GB** (`~2.14 GB` with `FP16` base) [cite: 45] | **~4.62 GB** (`~2.62 GB` with `FP16` base) [cite: 45] |
| **Server / Laptop Query RAM (No Model Loaded)** | **~90–140 MB** [cite: 8, 46] | **~110–160 MB** [cite: 8, 46] | **~180–280 MB** [cite: 3, 46] | **~220–350 MB** [cite: 3, 46] |
| **User PC Peak RAM (with `FastEmbed` ONNX)** | **~350–450 MB** (215 MB ONNX runtime) [cite: 12] | **~550–750 MB** [cite: 12, 39] | **~450–600 MB** [cite: 12] | **~650–900 MB** [cite: 12, 39] |
| **Initial Cold CPU Embedding Time (User Laptop)** | **4.6 min** (`nomic-v2`) / **9.5 min** (`e5-base`) [cite: 9] | **20.5 min** (`arctic-l`) / **24 min** (`e5-large`) [cite: 9] | **28.7 min** (`nomic-v2`) / **59 min** (`e5-base`) [cite: 9] | **2.1 hr** (`arctic-l`) / **2.5 hr** (`e5-large`) [cite: 9] |
| **Delta CPU Embedding Time (2% Corpus Update)** | **~6–11 sec** (3,200 novel segments) | **~25–29 sec** (3,200 novel segments) | **~35–70 sec** (20,000 novel segments) | **~2.5–3.0 min** (20,000 novel segments) |
| **CPU Index Build Time (`LanceDB RaBitQ`)** | **~3.5 sec** (or 0s brute-force) [cite: 3, 8] | **~4.2 sec** (or 0s brute-force) [cite: 3, 8] | **~18 sec** [cite: 3] | **~21 sec** (vs ~130s `IVF_PQ`) [cite: 3] |
| **Query + Scope Filter + MMR Latency (CPU)** | **1.5–4.0 ms** (ANN) / ~20 ms (scan) [cite: 3, 8] | **2.0–5.0 ms** (ANN) / ~28 ms (scan) [cite: 3, 8] | **2.5–8.0 ms** (540–765 QPS) [cite: 3, 46] | **3.0–10.0 ms** (540–765 QPS) [cite: 3, 46] |
| **API Cost (`OpenAI 3-small` / `Cohere v3`)** | **$0.40** (OpenAI) / **$2.00** (Cohere) [cite: 13] | **$2.60** (OpenAI Large) / **$2.00** (Cohere) [cite: 13] | **$2.50** (OpenAI) / **$12.50** (Cohere) [cite: 13] | **$16.25** (OpenAI Large) / **$12.50** (Cohere) [cite: 13] |

---

## 8. Synthesis of Architectural Conclusions

Designing a local-first vector search tool over one million hierarchical historical segments without GPUs or large memory allocations succeeds when every stage of the pipeline respects the physical boundary between disk storage and resident RAM. Storing vectors in **LanceDB** with **1-bit RaBitQ quantization** (`IVF_RQ`) and on-disk full-precision refinement (`refine_factor=20`) keeps server and laptop query memory below 350 MB, builds the million-vector index on a standard 6-core CPU in ~21 seconds, and achieves 94% recall@10 at sub-10ms latency while guaranteeing exact `limit(k)` compliance across hierarchical scope filters via B-tree and bitmap pre-filtering [cite: 3, 8, 15, 46]. Where disk footprint must also be constrained below 2.5 GB at one million segments, storing the on-disk base vectors in `float16` (`pa.float16()`) rather than `float32` cuts disk storage in half (from 3.91 GB to 1.95 GB at 1024d, or to 1.46 GB at 768d) with no loss in refinement ranking quality [cite: 45, 59].

On the client PC, running **`intfloat/multilingual-e5-base`** (768d) or **`nomic-embed-text-v2`** (768d) inside **FastEmbed** (ONNX Runtime) eliminates cloud dependencies, reduces local embedding RAM by 5.3x compared to PyTorch, and provides proven cross-lingual alignment across historical Latin and Early New High German [cite: 9, 10, 12]. Paired with two-tier SHA-256 segment and document Merkle hashing, corpus updates never re-embed unchanged segments [cite: 13]. Finally, maintaining a strict separation between CLTK/unambiguous grapheme normalization for the embedding input and structural slot tagging on the raw diplomatic text for the LLM prompt avoids the *Abbreviation Expansion Paradox* [cite: 18, 20], while offline `Vote-k` pool selection and runtime Stratified Coverage-MMR prevent formulaic collapse and maximize downstream extraction fidelity [cite: 22, 23, 24].

<!-- End of verbatim report body -->

## Captured citation map

- [cite: 1] chromem-go vs sqlite-vec vs Bleve vs LanceDB - Shaharia Azam: <https://shaharia.com/blog/choosing-embeddable-vector-database-go-application/>
- [cite: 2] Vector Similarity Search with DuckDB: A Practical Guide to the VSS: <https://dev.to/muhammadikhwanfathulloh/vector-similarity-search-with-duckdb-a-practical-guide-to-the-vss-extension-p5c>
- [cite: 3] LanceDB's RaBitQ Quantization for Blazing Fast Vector Search: <https://www.lancedb.com/blog/feature-rabitq-quantization>
- [cite: 4] Comparing Embedded Vector Databases in 2026 - Actian Corporation: <https://www.actian.com/blog/developer/comparing-embedded-vector-databases/>
- [cite: 5] Introducing sqlite-vec v0.1.0: a vector search SQLite extension that: <https://alexgarcia.xyz/blog/2024/sqlite-vec-stable-release/index.html>
- [cite: 6] ANN (Approximate Nearest Neighbors) Index #25 - sqlite-vec - GitHub: <https://github.com/asg017/sqlite-vec/issues/25>
- [cite: 7] RAG in One .db File: node:sqlite Plus sqlite-vec, No Vector Database: <https://dev.to/gabrielanhaia/rag-in-one-db-file-nodesqlite-plus-sqlite-vec-no-vector-database-2dl2>
- [cite: 8] LanceDB: Frequently Asked Questions: <https://docs.lancedb.com/faq/faq-oss>
- [cite: 9] Best Local Embedding Models for RAG 2026: 6 Models Tested: <https://www.promptquorum.com/power-local-llm/best-embedding-models-local-rag-2026>
- [cite: 10] Decoding 16th-Century Letters - Utrecht University Repository: <https://dspace.library.uu.nl/bitstreams/d4cde9c7-38b2-4798-ba09-ef52e1629990/download>
- [cite: 11] qdrant/fastembed: Fast, Accurate, Lightweight Python library to make: <https://github.com/qdrant/fastembed/>
- [cite: 12] FastEmbed vs Sentence Transformers: Choosing the Best Local: <https://stackmindset.com/articles/gen-ai/fastembed-vs-sentence-transformers-local-embeddings/>
- [cite: 13] Embedding Models Compared: OpenAI, Cohere, BGE, E5, and How: <https://upskillzone.ai/blog/embedding-models-compared>
- [cite: 14] SU Hongjin | alphaXiv: <https://www.alphaxiv.org/@su-hongjin>
- [cite: 15] Performance Tips and Best Practices - LanceDB: <https://docs.lancedb.com/performance>
- [cite: 16] Binary Quantization: 40x Faster Vector Search - Qdrant: <https://qdrant.tech/articles/binary-quantization/>
- [cite: 17] Keeping Indexes Up-to-Date with Reindexing - LanceDB: <https://docs.lancedb.com/indexing/reindexing>
- [cite: 18] A Four-Way Evaluation of GLiNER2 for Ontology Population: <https://semdh.github.io/assets/papers2026/SemDH2026_paper_11.pdf>
- [cite: 19] Privacy-preserving Large language models for Acronym Clinical: <https://arxiv.org/html/2603.23678v2>
- [cite: 20] Machine Translation of 16Th Century Letters from Latin to German: <https://aclanthology.org/2022.lt4hala-1.7.pdf>
- [cite: 21] Generative AI in the Field of Digital Scholarly Editions: <https://zfdg.de/sites/default/files/pdf_uploads/2025_008_Pollin-et-al_Generative-AI.pdf>
- [cite: 22] Skill-Based Few-Shot Selection for In-Context Learning - arXiv: <https://arxiv.org/html/2305.14210v2>
- [cite: 23] Coverage-based Example Selection for In-Context Learning: <https://www.researchgate.net/publication/376405171_Coverage-based_Example_Selection_for_In-Context_Learning>
- [cite: 24] SELECTIVE ANNOTATION MAKES LANGUAGE MODELS BETTER: <https://openreview.net/pdf?id=qY1hlv7gwg>
- [cite: 25] Choosing a Model | SIE - Superlinked: <https://superlinked.com/docs/choosing>
- [cite: 26] LLM-based Translation Across 500 Years. The Case for Early New: <https://aclanthology.org/2024.konvens-main.37.pdf>
- [cite: 27] mschonhardt/ETP-Eval26 · Datasets at Hugging Face: <https://huggingface.co/datasets/mschonhardt/ETP-Eval26>
- [cite: 28] Character-level Processing and Custom Word Embeddings for Old: <https://www.euppublishing.com/doi/10.3366/ijhac.2026.0362>
- [cite: 29] Detecting Latin in Historical Books with Large Language Models: <https://arxiv.org/html/2510.19585v2>
- [cite: 30] HistBERT: A Pre-trained Language Model for Diachronic Lexical: <https://www.semanticscholar.org/paper/HistBERT%3A-A-Pre-trained-Language-Model-for-Lexical-Qiu-Xu/1cee062839bf769565bc64df1d7842ff0b223f3d>
- [cite: 31] HistWords: Word Embeddings for Historical Text - Stanford NLP Group: <https://nlp.stanford.edu/projects/histwords/>
- [cite: 32] Latin BERT: A Contextual Language Model for Classical Philology: <https://arxiv.org/pdf/2009.10053>
- [cite: 33] Augmented Close Reading for Classical Latin using BERT for: <https://aclanthology.org/2025.nlp4dh-1.35.pdf>
- [cite: 34] Gretino: A Greek and Latin Dataset to Benchmark Retrieval Systems: <https://aclanthology.org/2026.lrec-1.70/>
- [cite: 35] Gretino: A Greek and Latin Dataset to Benchmark Retrieval Systems: <https://aclanthology.org/2026.lrec-1.70.pdf>
- [cite: 36] Loci Similes: A Benchmark for Extracting Intertextualities in Latin: <https://arxiv.org/html/2601.07533v1>
- [cite: 37] Graecia capta ferum victorem cepit Detecting Latin Allusions ... - arXiv: <https://arxiv.org/html/2308.12008v1>
- [cite: 38] Semantic Search for Ancient Inscriptions - Trevor Stalnaker: <https://www.twstalnaker.com/resources/chr25.pdf>
- [cite: 39] Supported Models - FastEmbed: <https://qdrant.github.io/fastembed/examples/Supported_Models/>
- [cite: 40] Generate Text Embeddings on CPU with FastEmbed and Qdrant: <https://qdrant.tech/documentation/tutorials-basics/generate-embeddings-fastembed/>
- [cite: 41] Fastembed | Embeddings providers | Database - SurrealDB: <https://surrealdb.com/docs/build/integrations/embeddings-providers/fastembed>
- [cite: 42] fastembed - NPM: <https://www.npmjs.com/package/fastembed>
- [cite: 43] The Future of Vector Search: Exploring LanceDB for Billion-Scale: <https://medium.com/@amineka9/the-future-of-vector-search-exploring-lancedb-for-billion-scale-vector-search-0664801bc915>
- [cite: 44] The Quest for One Million IOPS: Benchmarking Storage at LanceDB: <https://www.lancedb.com/blog/one-million-iops>
- [cite: 45] None: <unknown_url>
- [cite: 46] The Future of AI-Native Development is Local: Inside Continue's: <https://www.lancedb.com/blog/ai-native-development-local-continue-lancedb>
- [cite: 47] [Tracking] Lance feature matrix for Doris 4.2 · Issue #66340 - GitHub: <https://github.com/apache/doris/issues/66340>
- [cite: 48] Custom metadata and filtering - NeMo Retriever Documentation: <https://docs.nvidia.com/nemo/retriever/26.5.0/extraction/custom-metadata/>
- [cite: 49] Storage - Qdrant: <https://qdrant.tech/documentation/manage-data/storage/>
- [cite: 50] Collections - Qdrant: <https://qdrant.tech/documentation/manage-data/collections/>
- [cite: 51] How to Deploy Qdrant in Production (2026 Complete Guide) - Antryk: <https://www.antryk.com/blog/how-to-deploy-qdrant-in-production-the-complete-guide-2026>
- [cite: 52] Understanding SPLADE and Sparse Vectors - Qdrant: <https://qdrant.tech/articles/sparse-vectors/>
- [cite: 53] Introducing sqlite-vec v0.1.0: a vector search SQLite extension that: <https://www.reddit.com/r/LocalLLaMA/comments/1ehlazq/introducing_sqlitevec_v010_a_vector_search_sqlite/>
- [cite: 54] DuckDB VSS - GitHub: <https://github.com/duckdb/duckdb-vss>
- [cite: 55] Vector Similarity Search Extension - DuckDB: <https://duckdb.org/docs/current/core_extensions/vss>
- [cite: 56] 7 DuckDB + HNSW Setups for Laptop Vector Search - Medium: <https://medium.com/@duckweave/7-duckdb-hnsw-setups-for-laptop-vector-search-c0dfa7cd7c41>
- [cite: 57] Would this implement indexing strategies like HNSW? Linear scan is: <https://news.ycombinator.com/item?id=40244090>
- [cite: 58] USearch - Learn AI - Miraheze: <https://ai.miraheze.org/wiki/USearch>
- [cite: 59] usearch - PyPI: <https://pypi.org/project/usearch/>
- [cite: 60] Index in usearch - Rust - Docs.rs: <https://docs.rs/usearch/latest/usearch/struct.Index.html>
- [cite: 61] Feature: Filtering support? · Issue #348 · unum-cloud/USearch: <https://github.com/unum-cloud/USearch/issues/348>
- [cite: 62] Instant Semantic Search API: SQLite FTS5 + Python FastAPI: <https://blog.stackademic.com/instant-semantic-search-api-sqlite-fts5-python-fastapi-3298c6776935>
- [cite: 63] Vector Similarity Search in DuckDB: <https://duckdb.org/2024/05/03/vector-similarity-search-vss>
- [cite: 64] Profiling of Intertextuality in Latin Literature Using Word Embeddings: <https://aclanthology.org/2021.naacl-main.389.pdf>
- [cite: 65] Pretrained multilingual Party base model - Zenodo: <https://zenodo.org/records/20642057>
- [cite: 66] Language Independent Acquisition of Abbreviations - arXiv: <https://arxiv.org/html/1709.08074v1>
- [cite: 67] Enhanced Abbreviation-Expansion Pair Detection for Glossary Term: <https://www.uni-koblenz.de/de/informatik/ist/juerjens/team/katharina-grosser/publikationen/eaep-dectection/@@download/file>
- [cite: 68] xMEN: a modular toolkit for cross-lingual medical entity normalization: <https://academic.oup.com/jamiaopen/article/8/1/ooae147/7933297>
- [cite: 69] Context-Aware Abbreviation Expansion Using Large Language: <https://research.google/pubs/context-aware-abbreviation-expansion-using-large-language-models/>
- [cite: 70] A Benchmark Evaluation of Multilingual Large Language Models for: <https://www.mdpi.com/2079-9292/13/17/3574>
- [cite: 71] Selective Annotation Makes Language Models Better Few-Shot: <https://arxiv.org/abs/2209.01975>
- [cite: 72] Learning To Retrieve Prompts for In-Context Learning - ACL Anthology: <https://aclanthology.org/2022.naacl-main.191/>
- [cite: 73] [2112.08633] Learning To Retrieve Prompts for In-Context Learning: <https://arxiv.org/abs/2112.08633>
- [cite: 74] IDEAL: Influence-Driven Selective Annotations Empower In-Context: <https://arxiv.org/html/2310.10873v3>
- [cite: 75] Exploring the Role of Diversity in Example Selection for In-Context: <https://www.alphaxiv.org/abs/2505.01842>
- [cite: 76] In-Context Learning Without Fine-Tuning - Michael Brenndoerfer: <https://mbrenndoerfer.com/writing/in-context-learning-llm-examples>
- [cite: 77] Coverage-based Example Selection for In-Context Learning: <https://www.semanticscholar.org/paper/Coverage-based-Example-Selection-for-In-Context-Gupta-Gardner/52350cfb03f4cccdbe141727334a5083bd613222>

## URLs in the public share data

- <http://googleusercontent.com/immersive_entry_chip/0>
- <http://googleusercontent.com/visual_element_1>
- <https://academic.oup.com/jamiaopen/article/8/1/ooae147/7933297>
- <https://academic.oup.com/jamiaopen/article/8/1/ooae147/7933297#:~:text=Pre%2D%20and%20post%2Dprocessing,Finally%2C%20the%20toolkit%20provides%20fine%2Dgrained%20evaluation%20metrics%20by%20integrating%20the%20widely%20used%20neleval%20tool.%20%7B%22isScientific%22%3Atrue%2C%22citationCount%22%3A0%2C%22authors%22%3A%5B%5D%2C%22doi%22%3A%22%22%2C%22issuedYear%22%3A0%2C%22publisher%22%3A%22%22%2C%22containerTitle%22%3A%22%22%2C%22title%22%3A%22%22%2C%22page%22%3A%22%22%2C%22volume%22%3A%22%22%2C%22abstract%22%3A%22%22%7D>
- <https://academic.oup.com/jamiaopen/article/8/1/ooae147/7933297`>
- <https://aclanthology.org/2021.naacl-main.389.pdf>
- <https://aclanthology.org/2021.naacl-main.389.pdf#:~:text=Much,NLP%20research%20on%20historical%20text%20reuse%2C%20including%20pre%2D%20vious%20applications%20of%20Latin%20word%20embeddings%2C%20has%20focused%20on%20the%20Bible%20and%20other%20religious%20texts%20%7B%22isScientific%22%3Atrue%2C%22citationCount%22%3A0%2C%22authors%22%3A%5B%5D%2C%22doi%22%3A%22%22%2C%22issuedYear%22%3A0%2C%22publisher%22%3A%22%22%2C%22containerTitle%22%3A%22%22%2C%22title%22%3A%22%22%2C%22page%22%3A%22%22%2C%22volume%22%3A%22%22%2C%22abstract%22%3A%22%22%7D>
- <https://aclanthology.org/2022.lt4hala-1.7.pdf>
- <https://aclanthology.org/2022.lt4hala-1.7.pdf#:~:text=We%20focus%20on%20the%20correspondence%20of%20the%20Swiss%20reformer%20Heinrich%20Bullinger%2C%20but%20our%20parallel%20corpus%20and%20our%20NMT%20system%20will%20be%20of%20use%20for%20many%20other%20texts%20of%20the%20time,We%20use%20the%20CLTK%20%28Classical%20Language%20Toolkit%29%20nor%2D%20malizer%20%28Johnson%20et%20al.%2C%202021%29%20to%20preprocess%20the%20Latin%20segments%20of%20our%20training%20data.%20%7B%22isScientific%22%3Atrue%2C%22citationCount%22%3A0%2C%22authors%22%3A%5B%5D%2C%22doi%22%3A%22%22%2C%22issuedYear%22%3A0%2C%22publisher%22%3A%22%22%2C%22containerTitle%22%3A%22%22%2C%22title%22%3A%22%22%2C%22page%22%3A%22%22%2C%22volume%22%3A%22%22%2C%22abstract%22%3A%22%22%7D>
- <https://aclanthology.org/2022.lt4hala-1.7.pdf`>
- <https://aclanthology.org/2022.naacl-main.191/>
- <https://aclanthology.org/2022.naacl-main.191/#:~:text=Learning%20To%20Retrieve%20Prompts%20for%20In%2DContext%20Learning%20%2D%20ACL%20Anthology,Association%20for%20Computational%20Linguistics.%20%7B%22isScientific%22%3Atrue%2C%22citationCount%22%3A0%2C%22authors%22%3A%5B%5D%2C%22doi%22%3A%22%22%2C%22issuedYear%22%3A0%2C%22publisher%22%3A%22%22%2C%22containerTitle%22%3A%22%22%2C%22title%22%3A%22%22%2C%22page%22%3A%22%22%2C%22volume%22%3A%22%22%2C%22abstract%22%3A%22%22%7D>
- <https://aclanthology.org/2022.naacl-main.191/`>
- <https://aclanthology.org/2024.konvens-main.37.pdf>
- <https://aclanthology.org/2024.konvens-main.37.pdf#:~:text=LLM%2Dbased%20Translation%20Across%20500%20Years,2022.%20%7B%22isScientific%22%3Atrue%2C%22citationCount%22%3A0%2C%22authors%22%3A%5B%5D%2C%22doi%22%3A%22%22%2C%22issuedYear%22%3A0%2C%22publisher%22%3A%22%22%2C%22containerTitle%22%3A%22%22%2C%22title%22%3A%22%22%2C%22page%22%3A%22%22%2C%22volume%22%3A%22%22%2C%22abstract%22%3A%22%22%7D>
- <https://aclanthology.org/2025.loreslm-1.14.pdf>
- <https://aclanthology.org/2025.nlp4dh-1.35.pdf>
- <https://aclanthology.org/2025.nlp4dh-1.35.pdf#:~:text=Augmented%20Close%20Reading%20for%20Classical%20Latin%20using%20BERT%20for%20Intertextual%20Exploration,This%20study%20received%20IRB%20approval%20under%20Harvard%20University%27s%20IRB25%2D0130.%20%7B%22isScientific%22%3Atrue%2C%22citationCount%22%3A0%2C%22authors%22%3A%5B%5D%2C%22doi%22%3A%22%22%2C%22issuedYear%22%3A0%2C%22publisher%22%3A%22%22%2C%22containerTitle%22%3A%22%22%2C%22title%22%3A%22%22%2C%22page%22%3A%22%22%2C%22volume%22%3A%22%22%2C%22abstract%22%3A%22%22%7D>
- <https://aclanthology.org/2025.nlp4dh-1.35.pdf`>
- <https://aclanthology.org/2026.findings-acl.2008.pdf>
- <https://aclanthology.org/2026.lrec-1.70.pdf>
- <https://aclanthology.org/2026.lrec-1.70.pdf#:~:text=Gretino%3A%20A%20Greek%20and%20Latin%20Dataset%20to%20Benchmark%20Retrieval%20Systems%20in%20Classical%20Languages,MAP.%20%7B%22isScientific%22%3Atrue%2C%22citationCount%22%3A0%2C%22authors%22%3A%5B%5D%2C%22doi%22%3A%22%22%2C%22issuedYear%22%3A0%2C%22publisher%22%3A%22%22%2C%22containerTitle%22%3A%22%22%2C%22title%22%3A%22%22%2C%22page%22%3A%22%22%2C%22volume%22%3A%22%22%2C%22abstract%22%3A%22%22%7D>
- <https://aclanthology.org/2026.lrec-1.70.pdf`>
- <https://aclanthology.org/2026.lrec-1.70/>
- <https://aclanthology.org/2026.lrec-1.70/#:~:text=To%20promote%20the%20adoption%20of%20semantic%20retrieval%20in%20classical%20languages%2C%20we%20introduce%20Gretino%2C%20the%20first%20benchmark%20dataset%20for%20evaluating%20semantic%20search%20systems%20%7B%22isScientific%22%3Atrue%2C%22citationCount%22%3A0%2C%22authors%22%3A%5B%5D%2C%22doi%22%3A%22%22%2C%22issuedYear%22%3A0%2C%22publisher%22%3A%22%22%2C%22containerTitle%22%3A%22%22%2C%22title%22%3A%22%22%2C%22page%22%3A%22%22%2C%22volume%22%3A%22%22%2C%22abstract%22%3A%22%22%7D>
- <https://aclanthology.org/2026.lrec-1.70/`>
- <https://aclanthology.org/2026.lt4hala-1.14.pdf>
- <https://adw-goe.de/germania-sacra/hisqu>
- <https://adw-goe.de/germania-sacra/hisqu`>
- <https://ai-tldr.dev/learn/embeddings-vector-databases/vectors-in-production/fastembed-onnx-embeddings/>
- <https://ai.miraheze.org/wiki/FastEmbed>
- <https://ai.miraheze.org/wiki/USearch>
- <https://ai.miraheze.org/wiki/USearch#:~:text=Repository,Paired%20with%20Unum%20Cloud%27s%20own%20UForm%20multimodal%20embedding%20models%2C%20USearch%20has%20also%20been%20used%20to%20build%20combined%20text%2Dand%2Dimage%20search%20over%20a%20single%20shared%20vector%20index.>
- <https://alexgarcia.xyz/blog/2024/sqlite-vec-stable-release/index.html>
- <https://alexgarcia.xyz/blog/2024/sqlite-vec-stable-release/index.html#:~:text=Introducing%20sqlite%2Dvec%20v0,%2A%20Classifiers%21%20Vector%20search%20on%20embeddings%20can%20emulate%20classification%20tasks%20with%20surprising%20accuracy%2C%20and%20first%2Dclass%20support%20in%20sqlite%2Dvec%20can%20make%20that%20much%20easier.>
- <https://alexgarcia.xyz/blog/2024/sqlite-vec-stable-release/index.html,>
- <https://alexgarcia.xyz/blog/2024/sqlite-vec-stable-release/index.html`,>
- <https://anthology.ach.org/volumes/vol0003/embedded-in-labyrinth-investigating-latin-word/>
- <https://arxiv.org/abs/2112.08633>
- <https://arxiv.org/abs/2112.08633#:~:text=%5B2112.08633%5D%20Learning%20To%20Retrieve%20Prompts%20for%20In%2DContext%20Learning,We%20gratefully%20acknowledge%20support%20from%20our%20major%20funders%2C%20member%20institutions%20%2C%20and%20all%20contributors.%20%7B%22isScientific%22%3Atrue%2C%22citationCount%22%3A0%2C%22authors%22%3A%5B%5D%2C%22doi%22%3A%22%22%2C%22issuedYear%22%3A0%2C%22publisher%22%3A%22%22%2C%22containerTitle%22%3A%22%22%2C%22title%22%3A%22%22%2C%22page%22%3A%22%22%2C%22volume%22%3A%22%22%2C%22abstract%22%3A%22%22%7D>
- <https://arxiv.org/abs/2209.01975>
- <https://arxiv.org/abs/2209.01975#:~:text=%5B2209.01975%5D%20Selective%20Annotation%20Makes%20Language%20Models%20Better%20Few%2DShot%20Learners,We%20gratefully%20acknowledge%20support%20from%20our%20major%20funders%2C%20member%20institutions%20%2C%20and%20all%20contributors.%20%7B%22isScientific%22%3Atrue%2C%22citationCount%22%3A0%2C%22authors%22%3A%5B%5D%2C%22doi%22%3A%22%22%2C%22issuedYear%22%3A0%2C%22publisher%22%3A%22%22%2C%22containerTitle%22%3A%22%22%2C%22title%22%3A%22%22%2C%22page%22%3A%22%22%2C%22volume%22%3A%22%22%2C%22abstract%22%3A%22%22%7D>
- <https://arxiv.org/html/1709.08074v1>
- <https://arxiv.org/html/1709.08074v1#:~:text=%E2%80%A2%20We%20develop%20a%20principled%20machine%20learning%20based%20approach%20to%20scoring%20expansion%20candidates%20using%20different%20techniques%3A%20indicators%20of%20near%20synonymy%2C%20topical%20relatedness%2C%20and%20surface%20similarity,%3D%20%CF%83%20%E2%86%92%20%E2%8B%85%20%CE%BB%20%E2%86%92%20%E2%80%96%20%CF%83%20%E2%86%92%20%E2%80%96%20%E2%8B%85%20%E2%80%96%20%CE%BB%20%E2%86%92%20%E2%80%96%20If%20one%20of%20the%20long%2Dform%20tokens%20is%20out%2Dof%2Dvocabulary%20for%20the%20word%20embedding%20model%2C%20then%20that%20token%20is%20ignored.>
- <https://arxiv.org/html/2305.14210v2>
- <https://arxiv.org/html/2305.14210v2#:~:text=MMR%20%28Ye%20et%20al,It%20adds%20a%20penalty%20term%20according%20to%20the%20similarity%20to>
- <https://arxiv.org/html/2305.14210v2;>
- <https://arxiv.org/html/2305.14210v2`;>
- <https://arxiv.org/html/2308.12008v1>
- <https://arxiv.org/html/2308.12008v1#:~:text=In%20summary%2C%20our%20contributions%20are%20as%20follows%3A%20%2A%20i%29%20We%20introduce%20SPhilBERTa%2C%20a%20multilingual%20sentence%20transformer%20for%20Latin%2C%20Ancient%20Greek%2C%20and%20English,Our%20multilingual%20SPhilBERTa%20and%20the%20similarity%2Ddriven%20retrieval%20settings%20built%20upon%20it%20offer%2C%20for%20the%20first%20time%2C%20the%20option%20to%20study%20intertextuality%20cross%2Dlingually%20on%20a%20broader%20scale%20in%20original%20Classical%20Literature.>
- <https://arxiv.org/html/2308.12008v1`>
- <https://arxiv.org/html/2310.10873v3>
- <https://arxiv.org/html/2310.10873v3#:~:text=IDEAL%3A%20Influence%2DDriven%20Selective%20Annotations%20Empower%20In%2DContext%20Learners%20in%20Large%20Language%20Models,The%20size%20of%20%F0%9D%92%AE%20u%20is%20controlled%20by%20the%20annotation%20budget%20m%20%2C%20i.e.%2C%20%7C%20%F0%9D%92%AE%20u%20%7C%20%3D%20m%20.>
- <https://arxiv.org/html/2310.10873v3`>
- <https://arxiv.org/html/2510.19585v2>
- <https://arxiv.org/html/2510.19585v2#:~:text=..,Reception%20reader%3A%20Exploring%20text%20reuse%20in%20early%20modern%20british%20publications.>
- <https://arxiv.org/html/2601.07533v1>
- <https://arxiv.org/html/2601.07533v1#:~:text=This%20approach%20allows%20us%20to%20filter%20vast%20amounts%20of%20text%20rapidly%20using%20precomputed%20embeddings%20while%20reserving%20computationally%20expensive%20comparisons%20using%20the%20classification%20model%20for%20the%20most%20promising%20candidates,We%20observe%20consistently%20high%20recall%20but%20low%20precision%2C%20suggesting%20that%20classification%20models%20struggle%20to%20distinguish%20meaningful%20intertextuality%20from%20the%20coincidental%20use%20of%20common%20phrases.>
- <https://arxiv.org/html/2603.23678v2>
- <https://arxiv.org/html/2603.23678v2#:~:text=As%20illustrated%2C%20inference%20can%20be%20deployed%20in%20either%20a%20single%2Dpass%20%28simultaneous%20acronym%20detection%20and%20expansion%20via%20a%20single%20model%29%20or%20cascaded%20%28general%20model%20for%20detection%20followed%20by%20a%20medically%20fine%2Dtuned%20model%20for%20expansion%29%20configuration%2C%20depending%20on%20local%20computational%20constraints,This%20transparent%2C%20highly%20calibrated%20disambiguation%20process%20yields%20both%20an%20accurate%20expansion%20and%20an%20auditable%20rationale%20supporting%20expert%20clinical%20reasoning%2C%20satisfying%20critical%20interpretability%20requirements%20for%20healthcare%20deployment.>
- <https://arxiv.org/html/2603.23678v2`>
- <https://arxiv.org/html/2608.24976v1>
- <https://arxiv.org/pdf/2009.10053>
- <https://arxiv.org/pdf/2009.10053#:~:text=Department%20of%20Classics,In%20this%20work%2C%20we%20present%20the%20first%20contextual%20language%20model%20for%20a%20historical%20language%2C%20training%20a%20BERT%2Dbased%20model%20for%20Latin%20on%20642.7%20million%20tokens%20originally%20written%20over%20a%20span%20of%2022%20centuries%20%28from%20200%20BCE%20to%20today%29.%20%7B%22isScientific%22%3Atrue%2C%22citationCount%22%3A0%2C%22authors%22%3A%5B%5D%2C%22doi%22%3A%22%22%2C%22issuedYear%22%3A0%2C%22publisher%22%3A%22%22%2C%22containerTitle%22%3A%22%22%2C%22title%22%3A%22%22%2C%22page%22%3A%22%22%2C%22volume%22%3A%22%22%2C%22abstract%22%3A%22%22%7D>
- <https://arxiv.org/pdf/2009.10053`>
- <https://assets-eu.researchsquare.com/files/rs-10697326/v1_covered_b8f38837-d299-4b0c-b9e9-acace39ad2bf.pdf>
- <https://blog.stackademic.com/instant-semantic-search-api-sqlite-fts5-python-fastapi-3298c6776935>
- <https://blog.stackademic.com/instant-semantic-search-api-sqlite-fts5-python-fastapi-3298c6776935#:~:text=Performance%3A%20For%20small%20to%20medium%20datasets%20%28up%20to%20~100K%20docs%29%2C%20this%20approach%20is%20very%20reasonable,Our%20all%2Din%2Done%20approach%20has%20fewer%20moving%20parts.>
- <https://cir.nii.ac.jp/crid/1360870767223566720>
- <https://crates.io/crates/fastembed/range/=5.17.4>
- <https://crates.io/crates/qenlo-core>
- <https://dblp.org/pid/374/8776>
- <https://deepwiki.com/duckdb/duckdb-vss/2.2-index-creation>
- <https://deepwiki.com/qdrant/fastembed>
- <https://dev.to/gabrielanhaia/rag-in-one-db-file-nodesqlite-plus-sqlite-vec-no-vector-database-2dl2>
- <https://dev.to/gabrielanhaia/rag-in-one-db-file-nodesqlite-plus-sqlite-vec-no-vector-database-2dl2#:~:text=Node%20already%20ships%20a%20SQLite%20driver,Change%20DIMS%20to%20match%2C%20then%20re%2Dcreate%20the%20table%20and%20re%2Dindex.>
- <https://dev.to/muhammadikhwanfathulloh/vector-similarity-search-with-duckdb-a-practical-guide-to-the-vss-extension-p5c>
- <https://dev.to/muhammadikhwanfathulloh/vector-similarity-search-with-duckdb-a-practical-guide-to-the-vss-extension-p5c#:~:text=DuckDB%20ships%20an%20official%20vss%20extension%20that%20adds%20HNSW%2Dbased%20approximate%20nearest%20neighbor%20search%20directly%20on%20top%20of%20its%20native%20ARRAY%20type,USING%20HNSW%20%2C%20and%20query%20with%20ORDER%20BY%20array_distance%28...%29%20LIMIT%20k%20.>
- <https://dev.to/muhammadikhwanfathulloh/vector-similarity-search-with-duckdb-a-practical-guide-to-the-vss-extension-p5c`>
- <https://docenti.ing.unipi.it/m.cimino/pub/hdl.handle.net_11568_1217095.pdf>
- <https://docs.cognee.ai/setup-configuration/embedding-providers>
- <https://docs.lancedb.com>
- <https://docs.lancedb.com,>
- <https://docs.lancedb.com/faq/faq-oss>
- <https://docs.lancedb.com/faq/faq-oss#:~:text=LanceDB%20is%20the%20multimodal%20lakehouse%20that%27s%20built%20on%20top%20of%20Lance%2C%20and%20utilizes%20the%20underlying%20optimized%20storage%20format%20to%20build%20efficient%20disk%2Dbased%20indexes%20that%20power%20semantic%20search%20%26%20retrieval%20applications%2C%20from%20RAGs%20to%20QA%20bots%20to%20recommender%20systems,For%20the%20best%20performance%20and%20scalability%20guarantees%2C%20check%20out%20LanceDB%20Enterprise.>
- <https://docs.lancedb.com/faq/faq-oss`>
- <https://docs.lancedb.com/indexing/reindexing>
- <https://docs.lancedb.com/indexing/reindexing#:~:text=The%20more%20data%20that%20you%20add%20without%20reindexing%2C%20the%20impact%20on%20latency%20%28due%20to%20exhaustive%20search%29%20can%20be%20noticeable,If%20you%20need%20to%20reclaim%20space%20more%20aggressively%20in%20OSS%2C%20use%20a%20shorter%20retention%20window%3A%20from%20datetime%20import%20timedelta%20table.>
- <https://docs.lancedb.com/indexing/reindexing`>
- <https://docs.lancedb.com/performance>
- <https://docs.lancedb.com/performance#:~:text=IVF_RQ,to_batches%28columns%3D%5B%22id%22%2C%20%22text%22%5D%2C%20batch_size%3D10000%29%3A%20process%28batch%29>
- <https://docs.lancedb.com/performance`>
- <https://docs.lancedb.com`>
- <https://docs.lancedb.com`,>
- <https://docs.nvidia.com/nemo/retriever/26.5.0/extraction/custom-metadata/>
- <https://docs.nvidia.com/nemo/retriever/26.5.0/extraction/custom-metadata/#:~:text=You%20can%20use%20custom%20metadata%20to%20filter%20documents%20during%20retrieval%20operations,db%20%3D%20lancedb.>
- <https://docs.openclaw.ai/plugins/memory-lancedb>
- <https://docs.rs/usearch/latest/usearch/struct.Index.html>
- <https://docs.rs/usearch/latest/usearch/struct.Index.html#:~:text=%2A%20usearch%2D2.26.2,view_from_buffer%28%26temporary%29%3B%20std%3A%3Amem%3A%3Adrop%28temporary%29%3B%20let%20query%20%3D%20vec%21>
- <https://docs.rs/usearch/latest/usearch/struct.Index.html`>
- <https://doi.org/10.1016/j.infsof.2023.107203>
- <https://doi.org/10.1016/j.infsof.2023.107203`>
- <https://dokumen.pub/compendium-of-computational-theology-vol-1-introducing-digital-humanities-to-theology-9783911056199.html>
- <https://dspace.library.uu.nl/bitstreams/d4cde9c7-38b2-4798-ba09-ef52e1629990/download>
- <https://dspace.library.uu.nl/bitstreams/d4cde9c7-38b2-4798-ba09-ef52e1629990/download#:~:text=documents%2C%20we%20used%20the%20text%20embedding%20model%20multilingual%2De5%2Dlarge11%20%28Wang%20et%20al.%2C%202024%29,Latin%20and%20German>
- <https://dspace.library.uu.nl/bitstreams/d4cde9c7-38b2-4798-ba09-ef52e1629990/download`>
- <https://duckdb.org/2024/05/03/vector-similarity-search-vss>
- <https://duckdb.org/2024/05/03/vector-similarity-search-vss#:~:text=Vector%20Similarity%20Search%20in%20DuckDB,The%20vss%20extension%20treads%20new%20ground%20for%20DuckDB%20extensions%20by%20providing%20a%20custom%20index%20type%20and%20we%27re%20excited%20to%20refine%20and%20expand%20on%20this%20functionality%20going%20forward.>
- <https://duckdb.org/docs/current/core_extensions/vss>
- <https://duckdb.org/docs/current/core_extensions/vss#:~:text=Vector%20Similarity%20Search%20Extension,Description.>
- <https://duckdb.org/docs/current/core_extensions/vss`>
- <https://fonts.gstatic.com/s/googlesans/v58/4UaRrENHsxJlGDuGo1OIlJfC6l_24rlCK1Yo_Iq2vgCI.woff2>
- <https://github.com/HKUNLP/icl-selective-annotation>
- <https://github.com/HKUNLP/icl-selective-annotation`>
- <https://github.com/apache/doris/issues/66340>
- <https://github.com/apache/doris/issues/66340#:~:text=Predicate%20pushdown,To%20pick%20up%20a%20draggable%20item%2C%20press%20the%20space%20bar.>
- <https://github.com/asg017/sqlite-vec>
- <https://github.com/asg017/sqlite-vec/issues/25>
- <https://github.com/asg017/sqlite-vec/issues/25#:~:text=opened%20on%20Jun%2020%2C%202024,any%20extra%20time%20budget%20can%20go%20towards%20over%2Dfetching/reranking%20to%20improve%20search%20result%20quality.>
- <https://github.com/asg017/sqlite-vec/issues/25`>
- <https://github.com/asg017/sqlite-vec`>
- <https://github.com/cemsina/fasttextembed>
- <https://github.com/dbamman/latin-bert,>
- <https://github.com/dbamman/latin-bert`,>
- <https://github.com/duckdb/duckdb-vss>
- <https://github.com/duckdb/duckdb-vss#:~:text=DuckDB%2DVSS,duckdb_extension%20is%20the%20loadable%20binary%20as%20it%20would%20be%20distributed.>
- <https://github.com/duckdb/duckdb-vss,>
- <https://github.com/duckdb/duckdb-vss`,>
- <https://github.com/lancedb/cocoindex-lancedb-demo>
- <https://github.com/lancedb/lancedb>
- <https://github.com/lancedb/lancedb`>
- <https://github.com/qdrant/fastembed>
- <https://github.com/qdrant/fastembed,>
- <https://github.com/qdrant/fastembed/>
- <https://github.com/qdrant/fastembed/#:~:text=Table_title%3A%20Folders%20and%20files%20Table_content%3A%20%7C%20Name%20%7C%20Name%20%7C%20Last%20commit%20message%20%7C%20Last%20commit%20date%20%7C%20%7C%20%2D%2D%2D%20%7C%20%2D%2D%2D%20%7C%20%2D%2D%2D%20%7C%20%2D%2D%2D%20%7C%20%7C%20.github%20%7C%20.github%20%7C%20chore%28deps%29%3A%20switch%20to%20uv%20%28%23819%29%20%7C%202%20days%20ago%20%7C%20%7C%20docs%20%7C%20docs%20%7C%20docs%3A%20show%20full%20supported%20model%20names%20%28%23637%29%20%7C%202%20weeks%20ago%20%7C%20%7C%20experiments%20%7C%20experiments%20%7C%20new%3A%20add%20inference%20free%20splade%20%28%23652%29%20%7C%203%20months%20ago%20%7C%20%7C%20fastembed%20%7C%20fastembed%20%7C%20fix%3A%20preserve%20dtype%20of%20empty%20tensors%20in%20load_safetensors%20%28%23810%29%20%7C%205%20days%20ago%20%7C%20%7C%20tests%20%7C%20tests%20%7C%20fix%3A%20preserve%20dtype%20of%20empty%20tensors%20in%20load_safetensors%20%28%23810%29%20%7C%205%20days%20ago%20%7C%20%7C%20.gitignore%20%7C%20.gitignore%20%7C%20fix%3A%20unify%20existing%20patterns%2C%20remove%20redundant%20%28%23168%29%20%7C%202%20years%20ago%20%7C%20%7C%20.pre%2Dcommit%2Dconfig.yaml%20%7C%20.pre%2Dcommit%2Dconfig.yaml%20%7C%20Update%20ruff%20%28%23172%29%20%7C%202%20years%20ago%20%7C%20%7C%20CONTRIBUTING.md%20%7C%20CONTRIBUTING.md%20%7C%20chore%28deps%29%3A%20switch%20to%20uv%20%28%23819%29%20%7C%202%20days%20ago%20%7C%20%7C%20LICENSE%20%7C%20LICENSE%20%7C%20Set%20copyright%20holder%20in%20LICENSE%20files%20%28%23696%29%20%7C%20last%20month%20%7C%20%7C%20NOTICE%20%7C%20NOTICE%20%7C%20fix%3A%20fix%20license%20for%20colpali%20and%20unicom%20%28%23723%29%20%7C%203%20weeks%20ago%20%7C%20%7C%20README.md%20%7C%20README.md%20%7C%20fix%3A%20keep%20the%20model%20dtype%20in%20mean%20pooling%20embeddings%20%28%23754%29%20%7C%202%20weeks%20ago%20%7C%20%7C%20RELEASE.md%20%7C%20RELEASE.md%20%7C%20fix%3A%20update%20push%20gpu%20command%20%28%23300%29%20%7C%202%20years%20ago%20%7C%20%7C%20mkdocs.yml%20%7C%20mkdocs.yml%20%7C%20Update%20logo%20and%20favicon%20%28%23589%29%20%7C%2010%20months%20ago%20%7C%20%7C%20pyproject.toml%20%7C%20pyproject.toml%20%7C%20chore%28deps%29%3A%20switch%20to%20uv%20%28%23819%29%20%7C%202%20days%20ago%20%7C%20%7C%20uv.lock%20%7C%20uv.lock%20%7C%20chore%28deps%29%3A%20bump%20loguru%20%28%23820%29%20%7C%202%20days%20ago%20%7C%20%7C%20View%20all%20files%20%7C%20%7C%20%7C%20%7C%20..,Languages%20%2A%20Python89.5%25%20%2A%20Jupyter%20Notebook10.5%25>
- <https://github.com/qdrant/fastembed`>
- <https://github.com/qdrant/fastembed`,>
- <https://github.com/unum-cloud/USearch/issues/348>
- <https://github.com/unum-cloud/USearch/issues/348#:~:text=%2A%20I%20have%20searched%20the%20existing%20issues,No%20branches%20or%20pull%20requests.>
- <https://github.com/unum-cloud/USearch/issues/348`>
- <https://huggingface.co/datasets/mschonhardt/ETP-Eval26>
- <https://huggingface.co/datasets/mschonhardt/ETP-Eval26#:~:text=A%20retrieval%20benchmark%20for%20medieval%20Latin%20canon%20law%3A%202%2C051%20chapters%20of%20Burchard%20of%20Worms%27%20Decretum%20in%20Latin%2C%20German%20and%20English%2C%20with%2024%2C654%20synthetic>
- <https://huggingface.co/datasets/mschonhardt/ETP-Eval26`>
- <https://huggingface.co/magistermilitum/tridis_v2_HTR_historical_manuscripts>
- <https://huggingface.co/papers/2112.08633>
- <https://huggingface.co/small-models-for-glam/kraken-ppocrv6-small>
- <https://hypernexus.site/blog/tormentnexus/sqlite--vector-search-build-a-dependency-free-ai-memory-stack-in-under-10ms.html>
- <https://icml.cc/virtual/2025/poster/44658>
- <https://indico.global/event/18380/timetable/?view=standard>
- <https://iotdigitaltwinplm.com/pgvector-vs-qdrant-vs-lancedb-2026/>
- <https://journals.openedition.org/ijcol/2237>
- <https://lancedb.github.io/lancedb/python/python/>
- <https://learn.microsoft.com/en-us/semantic-kernel/support/migration/vectorstore-python-june-2025>
- <https://lh3.googleusercontent.com/gg/AJWXcNcPsD_Leo4OjZalGe_QtlWlJU88856KhGDkrbZQ7JZFlBOD3F_fZAcD2dVJg8cqAj5NkioMScRq38iGAU8NzKjjfObIKxSj8BaQRPeX8Lm6QTMVwGau5u6ervZQttexrhRcYOD2hPv2fCeXNF5-pRh9bnPsksBw-IiiEuWLrwmxUdIP_HZ8=mp2>
- <https://lh3.googleusercontent.com/gg/AJWXcNcPsD_Leo4OjZalGe_QtlWlJU88856KhGDkrbZQ7JZFlBOD3F_fZAcD2dVJg8cqAj5NkioMScRq38iGAU8NzKjjfObIKxSj8BaQRPeX8Lm6QTMVwGau5u6ervZQttexrhRcYOD2hPv2fCeXNF5-pRh9bnPsksBw-IiiEuWLrwmxUdIP_HZ8=s0>
- <https://lh3.googleusercontent.com/gg/AJWXcNfQ1K6ZaSS3QYfoxWXoO-34e5ek8rUn7bMFwuFVVWW5jOrin9paqgF24DkSlE9AXwlnUd-hCDAoJNrMwtaNa3QJuAPYX_-3XK1budyzUohECHJ4ulLqOIMGT3tzKZIdC-R8XJfuhO619JDN0nE8WLsZeV8jJXkPc9AVpSuQLdcTgupq8sg=s1200>
- <https://lh3.googleusercontent.com/gg/AJWXcNf_MWSHpPVaz1-Iq8LubCVp_fZJS0_Py8mhmkfqnRM9rnXVOUMzBzV-4SSWaDSJil9YNXLB4L0zeJW3WWcLYowMcnWGDp8zzbWeDD8_30q2pwqFqWfP52Tm8rOhrZ-YTf1SC_U-fY9fPbJRC6XTeXaYCgR9sYOIVsHT2dZsmmfe3b3UkY4=mp2>
- <https://lh3.googleusercontent.com/gg/AJWXcNf_MWSHpPVaz1-Iq8LubCVp_fZJS0_Py8mhmkfqnRM9rnXVOUMzBzV-4SSWaDSJil9YNXLB4L0zeJW3WWcLYowMcnWGDp8zzbWeDD8_30q2pwqFqWfP52Tm8rOhrZ-YTf1SC_U-fY9fPbJRC6XTeXaYCgR9sYOIVsHT2dZsmmfe3b3UkY4=s0>
- <https://liner.com/review/selective-annotation-makes-language-models-better-fewshot-learners>
- <https://lrec.elra.info/request-correction/lrec2026-main-070>
- <https://lrec2026.info/conference-programme/conference-programme-day-1/>
- <https://manichanh.vhir.org/metatrans.org/index.html>
- <https://mbrenndoerfer.com/writing/in-context-learning-llm-examples>
- <https://mbrenndoerfer.com/writing/in-context-learning-llm-examples#:~:text=Researchers%20have%20developed%20numerous%20techniques%20to%20enhance%20in%2Dcontext%20learning%20beyond%20simple%20few%2Dshot%20prompting,diversity_weight%20%28%20%CE%BB%20%5Clambda%20%29%3A%20In%20MMR%2Dbased>
- <https://medium.com/@amineka9/the-future-of-vector-search-exploring-lancedb-for-billion-scale-vector-search-0664801bc915>
- <https://medium.com/@amineka9/the-future-of-vector-search-exploring-lancedb-for-billion-scale-vector-search-0664801bc915#:~:text=Benchmark%20Results,The%20LanceDB%20team%27s%20achievements%20in%20creating%20a%20practical%20solution%20for%20massive%20datasets%20highlight%20their%20expertise%20and%20commitment%2C%20setting%20a%20future%20standard%20in%20large%2Dscale%20data%20management.>
- <https://medium.com/@duckweave/7-duckdb-hnsw-setups-for-laptop-vector-search-c0dfa7cd7c41>
- <https://medium.com/@duckweave/7-duckdb-hnsw-setups-for-laptop-vector-search-c0dfa7cd7c41#:~:text=Dec%2025%2C%202025,%2A%20Growing%20beyond%20RAM%3A%20consider%20LanceDB%20as%20the%20vector%20layer.>
- <https://medium.com/inside-out-through-the-looking-glass/a-brief-history-of-natural-language-processing-nlp-5b77c71cd374>
- <https://news.ycombinator.com/item?id=40244090>
- <https://news.ycombinator.com/item?id=40244090#:~:text=Though%20I%20want%20sqlite%2Dvec%20to%20have%20total%20control%20over%20what%20stays%20in%2Dmemory%20vs%20on%2Ddisk%20during%20searches%2C%20and%20most%20vector%20search%20libraries%20like%20usearch/hnswlib/faiss>
- <https://nlp.stanford.edu/projects/histwords/>
- <https://nlp.stanford.edu/projects/histwords/#:~:text=HistWords%3A%20Word%20Embeddings%20for%20Historical%20Text%20William%20L,All%20English%20%281800s%2D1990s%29%20%28from%20Google%20N%2DGrams%20eng%2Dall%29%20English%20Fiction%20%281800s%2D1990s%29%20%28from%20Google%20N%2DGrams%20eng%2Dfiction%2Dall%29%20Genre%2DBalanced%20American%20English%20%281830s%2D2000s%29%20%28from%20Corpus%20of%20Historical%20American%20English%29%20Genre%2DBalanced%20American%20English%2C%20word%20lemmas%20%281830s%2D2000s%29%20%28from%20Corpus%20of%20Historical%20American%20English%29%20French%20%281800s%2D1990s%29%20%28from%20Google%20N%2DGrams%20fre%2Dall%29%20German%20%281800s%2D1990s%29%20%28from%20Google%20N%2DGrams%20ger%2Dall%29%20Simplified%20Chinese%20%281950%2D1990s%29%20%28from%20Google%20N%2DGrams%20chi%2Dsim%2Dall%29>
- <https://ohadrubin.github.io/>
- <https://openreview.net/forum?id=HElebGnWrWq>
- <https://openreview.net/pdf?id=qY1hlv7gwg>
- <https://openreview.net/pdf?id=qY1hlv7gwg#:~:text=ABSTRACT,Amazon.%20%7B%22isScientific%22%3Atrue%2C%22citationCount%22%3A0%2C%22authors%22%3A%5B%5D%2C%22doi%22%3A%22%22%2C%22issuedYear%22%3A0%2C%22publisher%22%3A%22%22%2C%22containerTitle%22%3A%22%22%2C%22title%22%3A%22%22%2C%22page%22%3A%22%22%2C%22volume%22%3A%22%22%2C%22abstract%22%3A%22%22%7D>
- <https://openreview.net/pdf?id=qY1hlv7gwg,>
- <https://openreview.net/pdf?id=qY1hlv7gwg`,>
- <https://orbilu.uni.lu/bitstream/10993/64611/1/01_Armaselu.pdf>
- <https://pattern.swarma.org/mobile/paper/ad90f6fc-d46e-11ed-8d9e-0242ac170006>
- <https://pdfs.semanticscholar.org/2304/addbced1fef51462b55d17f6eef07f62c3e9.pdf>
- <https://pmc.ncbi.nlm.nih.gov/articles/PMC11467596/>
- <https://pypi.org/project/lodedb/>
- <https://pypi.org/project/usearch/>
- <https://pypi.org/project/usearch/#:~:text=USearch%20and%20FAISS%20both%20employ%20the%20same%20HNSW%20algorithm%2C%20but%20they%20differ%20significantly%20in%20their%20design%20principles,MolFromSmiles%28%27CCO%27%29%5D%20encoder%20%3D%20AllChem.>
- <https://pypi.org/project/usearch/,>
- <https://pypi.org/project/usearch/`,>
- <https://qdrant.github.io/fastembed/examples/Supported_Models/>
- <https://qdrant.github.io/fastembed/examples/Supported_Models/#:~:text=Table_title%3A%20Supported%20Text%20Embedding%20Models%20Table_content%3A%20%7C%20%7C%20model%20%7C%20dim%20%7C%20description%20%7C%20license%20%7C%20size_in_GB%20%7C%20%7C%20%2D%2D%2D%20%7C%20%2D%2D%2D%20%7C%20%2D%2D%2D%20%7C%20%2D%2D%2D%20%7C%20%2D%2D%2D%20%7C%20%2D%2D%2D%20%7C%20%7C%200%20%7C%20BAAI/bge%2Dsmall%2Den%2Dv1.5%20%7C%20384%20%7C%20Text%20embeddings%2C%20Unimodal%20%28text%29%2C%20English%2C%20512..,%7C%20cc%2Dby%2Dnc%2D4.0%20%7C>
- <https://qdrant.github.io/fastembed/examples/Supported_Models/`>
- <https://qdrant.tech/articles/binary-quantization/>
- <https://qdrant.tech/articles/binary-quantization/#:~:text=Improved%20storage%20efficiency,upload_collection%28%20collection_name%3Dcollection_name%2C%20ids%3Drange%28len%28dataset%29%29%2C%20vectors%3Ddataset%5B%22openai%22%5D%2C%20payload%3D%5B%20%7B%22text%22%3A%20x%7D%20for%20x%20in%20dataset%5B%22text%22%5D%20%5D%2C%20parallel%3D10%2C%20%23%20based%20on%20the%20machine%20%29%20Enable%20HNSW%20graph%20construction%20again%3A>
- <https://qdrant.tech/articles/binary-quantization/`>
- <https://qdrant.tech/articles/memory-consumption/>
- <https://qdrant.tech/articles/sparse-vectors/>
- <https://qdrant.tech/articles/sparse-vectors/#:~:text=Sparse%20vectors%20need%20no%20size%20or%20distance%20settings%2C%20and%20Qdrant%20keeps%20the%20sparse%20index%20in%20RAM%20by%20default,client.>
- <https://qdrant.tech/documentation/manage-data/collections/>
- <https://qdrant.tech/documentation/manage-data/collections/#:~:text=Default%20parameters%20for%20the%20optional%20collection%20parameters%20are%20defined%20in%20configuration%20file,To%20add%20a%20new%20dense%20named%20vector%20to%20an%20existing%20collection%3A%20httppythontypescriptrustjavacsharpgo.>
- <https://qdrant.tech/documentation/manage-data/storage/>
- <https://qdrant.tech/documentation/manage-data/storage/#:~:text=Qdrant%20always%20stores%20vectors%20in%20a%20memory%2Dmapped%20file%20on%20disk,Depending%20on%20the%20requirements%20of%20your%20application%2C%20you%20can%20configure%20a%20memory%20tier%20to%20control>
- <https://qdrant.tech/documentation/manage-data/storage/`>
- <https://qdrant.tech/documentation/tutorials-basics/generate-embeddings-fastembed/>
- <https://qdrant.tech/documentation/tutorials-basics/generate-embeddings-fastembed/#:~:text=FastEmbed%20is%20a%20Python%20library%20that%20generates%20embeddings%20on%20CPU%2C%20with%20no%20GPU%2C%20PyTorch%2C%20or%20API%20key%20required,In%20this%20tutorial%2C%20you%20generate%20embeddings%20for%20a>
- <https://qdrant.tech/documentation/tutorials-operations/large-scale-search/>
- <https://reference.langchain.com/python/langchain-community>
- <https://reposit.haw-hamburg.de/bitstream/20.500.12738/19399/1/BA_A_comparison_of_language-specific_HTR_models.pdf>
- <https://research.google/pubs/context-aware-abbreviation-expansion-using-large-language-models/>
- <https://research.google/pubs/context-aware-abbreviation-expansion-using-large-language-models/#:~:text=Our%20approach%20is%20to%20expand%20the%20abbreviations%20into%20full%2Dphrase%20options%20by%20leveraging%20conversation%20context%20with%20the%20power%20of%20pretrained%20large%20language%20models%20%28LLMs%29%20%7B%22isScientific%22%3Atrue%2C%22citationCount%22%3A0%2C%22authors%22%3A%5B%5D%2C%22doi%22%3A%22%22%2C%22issuedYear%22%3A0%2C%22publisher%22%3A%22%22%2C%22containerTitle%22%3A%22%22%2C%22title%22%3A%22%22%2C%22page%22%3A%22%22%2C%22volume%22%3A%22%22%2C%22abstract%22%3A%22%22%7D>
- <https://sambanova.ai/blog/many-shot-prompting-a-practical-guide-to-icl>
- <https://scholar.google.com/citations?user=ltQ26LQAAAAJ&hl=en>
- <https://scholar.google.com/citations?user=sJwlj44AAAAJ&hl=en>
- <https://semdh.github.io/assets/papers2026/SemDH2026_paper_11.pdf>
- <https://semdh.github.io/assets/papers2026/SemDH2026_paper_11.pdf#:~:text=in%20dense%20abbreviated%20medieval%20Latin%2C%20structured%20by%20a%20domain%20ontology%20under%20active%20development%20within%20the,Abbreviation%20expansion%20was%20designed%20to%20reduce%20input%20opacity.%20%7B%22isScientific%22%3Atrue%2C%22citationCount%22%3A0%2C%22authors%22%3A%5B%5D%2C%22doi%22%3A%22%22%2C%22issuedYear%22%3A0%2C%22publisher%22%3A%22%22%2C%22containerTitle%22%3A%22%22%2C%22title%22%3A%22%22%2C%22page%22%3A%22%22%2C%22volume%22%3A%22%22%2C%22abstract%22%3A%22%22%7D>
- <https://semdh.github.io/assets/papers2026/SemDH2026_paper_11.pdf`>
- <https://shaharia.com/blog/choosing-embeddable-vector-database-go-application/>
- <https://shaharia.com/blog/choosing-embeddable-vector-database-go-application/#:~:text=Embedded%20Vector%20Databases%20for%20Go%20in%202026%3A%20chromem%2Dgo%20vs%20sqlite%2Dvec%20vs%20Bleve%20vs%20LanceDB,Lower%20recall%20than%20HNSW%20at%20default%20settings%2C%20tunable%20up.>
- <https://stackmindset.com/articles/gen-ai/fastembed-vs-sentence-transformers-local-embeddings/>
- <https://stackmindset.com/articles/gen-ai/fastembed-vs-sentence-transformers-local-embeddings/#:~:text=FastEmbed%20Python%20Example,Peak%20RAM%20Usage%2C%201%2C140%20MB%2C%20215%20MB%2C%20FastEmbed%20%285.3x%20less%20RAM%29.>
- <https://superlinked.com/blog/sie-vs-fastembed>
- <https://superlinked.com/docs/choosing>
- <https://superlinked.com/docs/choosing#:~:text=Table_title%3A%20Quick%20Recommendations%20Table_content%3A%20%7C%20Use%20Case%20%7C%20Recommended%20Model%20%7C%20Why%20%7C%20%7C%20%2D%2D%2D%20%7C%20%2D%2D%2D%20%7C%20%2D%2D%2D%20%7C%20%7C%20English%2Donly%2C%20balanced%20%7C%20NovaSearch/stella_en_400M_v5%20%7C%20Strong%20MTEB%20scores%2C%20efficient%20size%20%7C%20%7C%20English%2Donly%2C%20max%20quality%20%7C%20nvidia/NV%2DEmbed%2Dv2%20%7C%20Top%20MTEB%20scores%2C%204096%20dims%20%7C%20%7C%20Speed%2Doptimized%20%7C%20sentence%2Dtransformers/all%2DMiniLM%2DL6%2Dv2%20%7C%2022M%20params%2C%20384%20dims%2C%20very%20fast%20%7C%20%7C%20Multilingual%20%7C%20BAAI/bge%2Dm3%20%7C%20100%2B%20languages%2C%20also%20supports%20sparse%20%2B%20multivector%20%7C%20%7C%20Hybrid%20search%20%7C%20BAAI/bge%2Dm3%20or%20naver/splade%2Dv3%20%7C%20Dense%20%2B%20sparse%20from%20one%20model%2C%20or%20dedicated%20sparse%20%7C%20%7C%20Late%20interaction%20%28ColBERT%29%20%7C%20jinaai/jina%2Dcolbert%2Dv2%20%7C%20Best%20ColBERT%20quality%2C%20multilingual%20%7C%20%7C%20Vision%20/%20image%20search%20%7C%20google/siglip%2Dso400m%2Dpatch14%2D384%20%7C%20Image%2Dtext%20similarity%20%7C%20%7C%20Multilingual%2C%20fast%20%7C%20Qwen/Qwen3%2DEmbedding%2D0.6B%20%7C%201024%20dims%2C%2032K%20context%2C%20100%2B%20languages%20%7C%20%7C%20Document%20vision%20%28PDF%29%20%7C%20vidore/colpali%2Dv1.3%2Dhf%20%7C%20Visual%20document%20retrieval%20%7C%20%7C%20ColBERT%20reranking%20%7C%20answerdotai/answerai%2Dcolbert%2Dsmall%2Dv1%20%7C%20Fast%20MaxSim%20reranking%3B%20also%20jina%2Dcolbert%2Dv2%20%2C%20GTE%2DModernColBERT%2Dv1%20%7C%20%7C%20Reranking%20%28multilingual%29%20%7C%20BAAI/bge%2Dreranker%2Dv2%2Dm3%20%7C%20Strong%20cross%2Dlanguage%20reranking%20%7C%20%7C%20Reranking%20%28English%29%20%7C%20mixedbread%2Dai/mxbai%2Drerank%2Dlarge%2Dv2%20%7C%20High%20quality%2C%208192%20max%20length%20%7C%20%7C%20Entity%20extraction%20%7C%20urchade/gliner_multi%2Dv2.1%20%7C%20Zero%2Dshot%20NER%2C%20multilingual%20%7C%20Table_title%3A%20Decision%20Guide%20Table_content%3A%20%7C%20Use%20Case%20%7C%20Scenario%20%7C%20Recommended%20Models%20%7C%20%7C%20%2D%2D%2D%20%7C%20%2D%2D%2D%20%7C%20%2D%2D%2D%20%7C%20%7C%20Semantic%20Search%20/%20RAG%20%7C%20English%2Donly%20%7C%20stella_en_400M_v5%20%2C%20NV%2DEmbed%2Dv2%20%2C%20all%2DMiniLM%2DL6%2Dv2%20%7C%20%7C%20%7C%20Multilingual%20%7C%20BAAI/bge%2Dm3%20%7C%20%7C%20%7C%20Hybrid%20%28dense%20%2B%20sparse%29%20%7C%20BAAI/bge%2Dm3%20%2B%20naver/splade%2Dv3%20%7C%20%7C%20Image%20Search%20%7C%20Text%20%E2%86%94%20Image%20%7C%20SigLIP%20%2C%20CLIP%20%7C%20%7C%20%7C%20Visual%20docs%20%7C%20ColPali%20%7C%20%7C%20Reranking%20%7C%20Multilingual%20%7C%20BAAI/bge%2Dreranker%2Dv2%2Dm3%20%7C%20%7C%20%7C%20English%20%7C%20mixedbread%2Dai/mxbai%2Drerank%2Dlarge%2Dv2%20%7C%20%7C%20Entity%20Extraction%20%7C%20NER%20%7C%20GLiNER%20%7C%20%7C%20%7C%20Relations%20%7C%20GLiREL%20%7C%20%7C%20%7C%20Classification%20%7C%20GLiClass%20%7C%20..,Table_title%3A%20Language%20Support%20Table_content%3A%20%7C%20Language%20Need%20%7C%20Models%20%7C%20%7C%20%2D%2D%2D%20%7C%20%2D%2D%2D%20%7C%20%7C%20English%20only%20%7C%20Stella%2C%20NV%2DEmbed%2Dv2%2C%20all%2DMiniLM%2C%20GTE%2DQwen2%20%7C%20%7C%20Multilingual%20%28100%2B%20languages%29%20%7C%20BGE%2DM3%2C%20multilingual%2De5%2Dlarge%2C%20Qwen3%2DEmbedding%2D0.6B%20%7C%20%7C%20Chinese%2Dfocused%20%7C%20GTE%2DQwen2%2C%20BGE%2DM3%20%7C%20Table_title%3A%20GPU%20Memory%20Planning%20Table_content%3A%20%7C%20GPU%20%7C%20VRAM%20%7C%20Models%20That%20Fit%20%7C%20%7C%20%2D%2D%2D%20%7C%20%2D%2D%2D%20%7C%20%2D%2D%2D%20%7C%20%7C%20T4%20%7C%2016GB%20%7C%20Most%20models%20up%20to%20~1B%20params%20%7C%20%7C%20L4%20%7C%2024GB%20%7C%20All%20standard%20models%3B%20several%20can%20stay%20resident%2C%20depending%20on%20model%20size%20and%20batch%20settings%20%7C%20%7C%20A100%2040GB%20%7C%2040GB%20%7C%20Large%20models%2C%20with%20more%20headroom%20for%20concurrent%20residency%20%7C%20%7C%20A100%2080GB%20%7C%2080GB%20%7C%207B%2B%20parameter%20models%20%28NV%2DEmbed%2Dv2%2C%20e5%2Dmistral%2D7b%29%20%7C>
- <https://surrealdb.com/docs/build/integrations/embeddings-providers/fastembed>
- <https://surrealdb.com/docs/build/integrations/embeddings-providers/fastembed#:~:text=%2A%20Overview,Mistral.>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Facademic.oup.com%2Fjamiaopen%2Farticle%2F8%2F1%2Fooae147%2F7933297>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Faclanthology.org%2F2021.naacl-main.389.pdf>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Faclanthology.org%2F2022.lt4hala-1.7.pdf>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Faclanthology.org%2F2022.naacl-main.191%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Faclanthology.org%2F2024.konvens-main.37.pdf>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Faclanthology.org%2F2025.nlp4dh-1.35.pdf>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Faclanthology.org%2F2026.lrec-1.70%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Faclanthology.org%2F2026.lrec-1.70.pdf>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fai.miraheze.org%2Fwiki%2FUSearch>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Falexgarcia.xyz%2Fblog%2F2024%2Fsqlite-vec-stable-release%2Findex.html>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Farxiv.org%2Fabs%2F2112.08633>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Farxiv.org%2Fabs%2F2209.01975>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Farxiv.org%2Fhtml%2F1709.08074v1>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Farxiv.org%2Fhtml%2F2305.14210v2>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Farxiv.org%2Fhtml%2F2308.12008v1>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Farxiv.org%2Fhtml%2F2310.10873v3>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Farxiv.org%2Fhtml%2F2510.19585v2>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Farxiv.org%2Fhtml%2F2601.07533v1>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Farxiv.org%2Fhtml%2F2603.23678v2>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Farxiv.org%2Fpdf%2F2009.10053>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fblog.stackademic.com%2Finstant-semantic-search-api-sqlite-fts5-python-fastapi-3298c6776935>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdev.to%2Fgabrielanhaia%2Frag-in-one-db-file-nodesqlite-plus-sqlite-vec-no-vector-database-2dl2>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdev.to%2Fmuhammadikhwanfathulloh%2Fvector-similarity-search-with-duckdb-a-practical-guide-to-the-vss-extension-p5c>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdocs.lancedb.com%2Ffaq%2Ffaq-oss>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdocs.lancedb.com%2Findexing%2Freindexing>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdocs.lancedb.com%2Fperformance>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdocs.nvidia.com%2Fnemo%2Fretriever%2F26.5.0%2Fextraction%2Fcustom-metadata%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdocs.rs%2Fusearch%2Flatest%2Fusearch%2Fstruct.Index.html>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fdspace.library.uu.nl%2Fbitstreams%2Fd4cde9c7-38b2-4798-ba09-ef52e1629990%2Fdownload>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fduckdb.org%2F2024%2F05%2F03%2Fvector-similarity-search-vss>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fduckdb.org%2Fdocs%2Fcurrent%2Fcore_extensions%2Fvss>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fapache%2Fdoris%2Fissues%2F66340>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fasg017%2Fsqlite-vec%2Fissues%2F25>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fduckdb%2Fduckdb-vss>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Fqdrant%2Ffastembed%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fgithub.com%2Funum-cloud%2FUSearch%2Fissues%2F348>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fhuggingface.co%2Fdatasets%2Fmschonhardt%2FETP-Eval26>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fmbrenndoerfer.com%2Fwriting%2Fin-context-learning-llm-examples>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fmedium.com%2F%40amineka9%2Fthe-future-of-vector-search-exploring-lancedb-for-billion-scale-vector-search-0664801bc915>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fmedium.com%2F%40duckweave%2F7-duckdb-hnsw-setups-for-laptop-vector-search-c0dfa7cd7c41>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fnews.ycombinator.com%2Fitem%3Fid%3D40244090>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fnlp.stanford.edu%2Fprojects%2Fhistwords%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fopenreview.net%2Fpdf%3Fid%3DqY1hlv7gwg>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fpypi.org%2Fproject%2Fusearch%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fqdrant.github.io%2Ffastembed%2Fexamples%2FSupported_Models%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fqdrant.tech%2Farticles%2Fbinary-quantization%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fqdrant.tech%2Farticles%2Fsparse-vectors%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fqdrant.tech%2Fdocumentation%2Fmanage-data%2Fcollections%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fqdrant.tech%2Fdocumentation%2Fmanage-data%2Fstorage%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fqdrant.tech%2Fdocumentation%2Ftutorials-basics%2Fgenerate-embeddings-fastembed%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fresearch.google%2Fpubs%2Fcontext-aware-abbreviation-expansion-using-large-language-models%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fsemdh.github.io%2Fassets%2Fpapers2026%2FSemDH2026_paper_11.pdf>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fshaharia.com%2Fblog%2Fchoosing-embeddable-vector-database-go-application%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fstackmindset.com%2Farticles%2Fgen-ai%2Ffastembed-vs-sentence-transformers-local-embeddings%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fsuperlinked.com%2Fdocs%2Fchoosing>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fsurrealdb.com%2Fdocs%2Fbuild%2Fintegrations%2Fembeddings-providers%2Ffastembed>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fupskillzone.ai%2Fblog%2Fembedding-models-compared>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.actian.com%2Fblog%2Fdeveloper%2Fcomparing-embedded-vector-databases%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.alphaxiv.org%2F%40su-hongjin>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.alphaxiv.org%2Fabs%2F2505.01842>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.antryk.com%2Fblog%2Fhow-to-deploy-qdrant-in-production-the-complete-guide-2026>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.euppublishing.com%2Fdoi%2F10.3366%2Fijhac.2026.0362>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.lancedb.com%2Fblog%2Fai-native-development-local-continue-lancedb>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.lancedb.com%2Fblog%2Ffeature-rabitq-quantization>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.lancedb.com%2Fblog%2Fone-million-iops>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.mdpi.com%2F2079-9292%2F13%2F17%2F3574>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.npmjs.com%2Fpackage%2Ffastembed>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.promptquorum.com%2Fpower-local-llm%2Fbest-embedding-models-local-rag-2026>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.reddit.com%2Fr%2FLocalLLaMA%2Fcomments%2F1ehlazq%2Fintroducing_sqlitevec_v010_a_vector_search_sqlite%2F>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.researchgate.net%2Fpublication%2F376405171_Coverage-based_Example_Selection_for_In-Context_Learning>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.semanticscholar.org%2Fpaper%2FCoverage-based-Example-Selection-for-In-Context-Gupta-Gardner%2F52350cfb03f4cccdbe141727334a5083bd613222>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.semanticscholar.org%2Fpaper%2FHistBERT%253A-A-Pre-trained-Language-Model-for-Lexical-Qiu-Xu%2F1cee062839bf769565bc64df1d7842ff0b223f3d>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.twstalnaker.com%2Fresources%2Fchr25.pdf>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fwww.uni-koblenz.de%2Fde%2Finformatik%2Fist%2Fjuerjens%2Fteam%2Fkatharina-grosser%2Fpublikationen%2Feaep-dectection%2F%40%40download%2Ffile>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fzenodo.org%2Frecords%2F20642057>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=https%3A%2F%2Fzfdg.de%2Fsites%2Fdefault%2Ffiles%2Fpdf_uploads%2F2025_008_Pollin-et-al_Generative-AI.pdf>
- <https://t0.gstatic.com/faviconV2?client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL&url=unknown_url>
- <https://t0.gstatic.com/faviconV2?url=https://alexgarcia.xyz/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://anthology.ach.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://cir.nii.ac.jp/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://dev.to/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://docs.lancedb.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://docs.rs/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://dspace.library.uu.nl/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://duckdb.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://lrec.elra.info/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://medium.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://orbilu.uni.lu/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://pattern.swarma.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://research.google/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://sambanova.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://scholar.google.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://stackmindset.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://superlinked.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://tetrate.io/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://upskillzone.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://www.antryk.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://www.emergentmind.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://www.lancedb.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://www.npmjs.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://www.researchgate.net/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://www.semanticscholar.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://zenodo.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t0.gstatic.com/faviconV2?url=https://zfdg.de/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://ai.miraheze.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://arxiv.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://assets-eu.researchsquare.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://blog.stackademic.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://docenti.ing.unipi.it/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://docs.nvidia.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://github.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://hypernexus.site/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://mbrenndoerfer.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://news.ycombinator.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://nlp.stanford.edu/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://pypi.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://qdrant.github.io/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://reference.langchain.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://reposit.haw-hamburg.de/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://surrealdb.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://www.euppublishing.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://www.locionic.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://www.mdpi.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t1.gstatic.com/faviconV2?url=https://www.uni-koblenz.de/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://aclanthology.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://dblp.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://deepwiki.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://dokumen.pub/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://huggingface.co/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://iotdigitaltwinplm.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://journals.openedition.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://lancedb.github.io/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://liner.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://openreview.net/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://pmc.ncbi.nlm.nih.gov/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://qdrant.tech/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://semdh.github.io/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://www.cambridge.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t2.gstatic.com/faviconV2?url=https://www.reddit.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://academic.oup.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://ai-tldr.dev/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://crates.io/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://docs.cognee.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://docs.openclaw.ai/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://icml.cc/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://indico.global/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://learn.microsoft.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://lrec2026.info/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://manichanh.vhir.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://ohadrubin.github.io/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://pdfs.semanticscholar.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://shaharia.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://www.actian.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://www.alphaxiv.org/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://www.itserr.it/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://www.promptquorum.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://www.thieme-connect.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://www.twstalnaker.com/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://t3.gstatic.com/faviconV2?url=https://www.zora.uzh.ch/&client=BARD&type=FAVICON&size=256&fallback_opts=TYPE,SIZE,URL>
- <https://tetrate.io/learn/ai/few-shot-learning-llms>
- <https://upskillzone.ai/blog/embedding-models-compared>
- <https://upskillzone.ai/blog/embedding-models-compared#:~:text=..,If>
- <https://upskillzone.ai/blog/embedding-models-compared`>
- <https://www.actian.com/blog/developer/comparing-embedded-vector-databases/>
- <https://www.actian.com/blog/developer/comparing-embedded-vector-databases/#:~:text=It%20works%20best%20when%20your%20team%20already%20runs%20the%20server%2Dmode%20Qdrant,A%20read%2Dheavy%20production%20deployment%20at%20that%20scale%20needs%20between%208GB%20and%2016GB%20depending%20on%20the%20index%20type%20and%20payload%20volume.>
- <https://www.alphaxiv.org/@chen-henry-wu>
- <https://www.alphaxiv.org/@giulio-federico>
- <https://www.alphaxiv.org/@su-hongjin>
- <https://www.alphaxiv.org/@su-hongjin#:~:text=They%20also%20contributed%20to%20Spider%202.0%20for%20enterprise%20text%2Dto%2DSQL%20evaluation%20and%20Selective%20Annotation%20to%20enhance%20few%2Dshot%20learning%20via%20data%20selection,193%20101.>
- <https://www.alphaxiv.org/@su-hongjin`>
- <https://www.alphaxiv.org/abs/2505.01842>
- <https://www.alphaxiv.org/abs/2505.01842#:~:text=This%20work%20introduces%20Diversity%2Dbased%20In%2DContext%20Learning%20%28DICL%29%2C%20a%20training%2Dfree%20method%20utilizing%20Maximum%20Marginal%20Relevance%20%28MMR%29%20for%20selecting%20diverse>
- <https://www.alphaxiv.org/abs/2505.01842`>
- <https://www.alphaxiv.org/replicate/2209.01975>
- <https://www.antryk.com/blog/how-to-deploy-qdrant-in-production-the-complete-guide-2026>
- <https://www.antryk.com/blog/how-to-deploy-qdrant-in-production-the-complete-guide-2026#:~:text=Qdrant%20collection%20config%20tips%3A%20Set%20on_disk%3A%20true%20for%20vectors%20when%20your%20dataset%20exceeds%20available%20RAM,Use%20memmap_threshold>
- <https://www.bullinger-digital.ch>
- <https://www.bullinger-digital.ch`>
- <https://www.cambridge.org/core/journals/computational-humanities-research/article/finetuning-largelanguage-models-for-early-modern-dutch-translation/F8E46804CB2867B1128F254731AAA9EE>
- <https://www.emergentmind.com/topics/contextual-models-such-as-bert>
- <https://www.euppublishing.com/doi/10.3366/ijhac.2026.0362>
- <https://www.euppublishing.com/doi/10.3366/ijhac.2026.0362#:~:text=Indeed%2C%20general%2Dpurpose%20models%2C%20even%20large%20multilingual%20ones%2C%20often%20fail%20to%20capture%20the%20linguistic%20patterns%20necessary%20for%20accurate%20analysis%20of%20historical%20texts.>
- <https://www.itserr.it/itserr-its-work-packages/wp4-damsym/>
- <https://www.lancedb.com/>
- <https://www.lancedb.com/blog/10-billion-vector-search>
- <https://www.lancedb.com/blog/ai-native-development-local-continue-lancedb>
- <https://www.lancedb.com/blog/ai-native-development-local-continue-lancedb#:~:text=From%2010%20Million%20to%2010%20Billion%3A%20Vector%20Search%20Built%20to%20Grow,User%20Personalization%3A%20Developers%20working%20on%20ML%20projects%20saw%20tailored%20suggestions%20for%20PyTorch/TensorFlow%20snippets.>
- <https://www.lancedb.com/blog/benchmarking-random-access-in-lance>
- <https://www.lancedb.com/blog/building-a-storage-format-for-the-next-era-of-biology>
- <https://www.lancedb.com/blog/feature-rabitq-quantization>
- <https://www.lancedb.com/blog/feature-rabitq-quantization#:~:text=How%20Jev%20Compares%20to%20Other%20Rerankers,You%20can%20choose%20the%20method%20that%20best%20fits%20your%20workload%2C%20and%20even%20switch%20as%20your%20dataset%20grows.>
- <https://www.lancedb.com/blog/feature-rabitq-quantization`>
- <https://www.lancedb.com/blog/november-feature-roundup>
- <https://www.lancedb.com/blog/one-million-iops>
- <https://www.lancedb.com/blog/one-million-iops#:~:text=From%2010%20Million%20to%2010%20Billion%3A%20Vector%20Search%20Built%20to%20Grow,Decode%20%28CPU%29%20%2D%20Here%20we%20decode%20the%20data%20from%20the%20on%2Ddisk%20format%20into%20the%20desired%20in%2Dmemory%20layout%20of%20the%20data%2C%20rerank%20the%20results%20%28this%20is%20part%20of%20the%20vector%20search%29%20and%20return%20the%20results.>
- <https://www.lancedb.com/blog/scalable-computer-vision-with-lancedb-voxel51-d8b65066d5f6>
- <https://www.lancedb.com/blog/series-a-funding>
- <https://www.locionic.com/en/blog/vector-search-hnsw-vs-ivfflat-pgvector>
- <https://www.mdpi.com/2079-9292/13/17/3574>
- <https://www.mdpi.com/2079-9292/13/17/3574#:~:text=This%20helps%20the%20model%20to%20adjust%20its%20weights%20to%20better%20understand%20the%20context%20and%20suit%20the%20language%2Dspecific%20features,The%20F1%20score%20has%20increased%20over%20the%20un%2Dadapted%20model%20by%20%2812.27%25%20and%2011.3%25%29%20on%20ANERCorp%20and%20CLEANANERCorp%2C%20respectively.%20%7B%22isScientific%22%3Atrue%2C%22citationCount%22%3A0%2C%22authors%22%3A%5B%5D%2C%22doi%22%3A%22%22%2C%22issuedYear%22%3A0%2C%22publisher%22%3A%22%22%2C%22containerTitle%22%3A%22%22%2C%22title%22%3A%22%22%2C%22page%22%3A%22%22%2C%22volume%22%3A%22%22%2C%22abstract%22%3A%22%22%7D>
- <https://www.mdpi.com/2673-2688/7/9/369/pdf>
- <https://www.npmjs.com/package/fastembed>
- <https://www.npmjs.com/package/fastembed#:~:text=%F0%9F%8D%95%20Features%20%2A%20Supports%20CommonJS%20and%20ESM,BGEBaseEN%20%7D%29%3B%20let%20documents%20%3D%20%5B%20%22passage%3A%20Hello%2C%20World%21%22%2C%20%22>
- <https://www.promptquorum.com/power-local-llm/best-embedding-models-local-rag-2026>
- <https://www.promptquorum.com/power-local-llm/best-embedding-models-local-rag-2026#:~:text=Which%20embedding%20model%20is%20best%20for%20local%20RAG%20in%202026%3F%20%2A%20%E2%86%92jina%2Dembeddings%2Dv3%20%E2%80%94%2092%25%20retrieval%4010%20overall%2C%20multilingual%2C%20Matryoshka%20truncation%2C%201%2C024%20%E2%86%92%20512%20%E2%86%92%20256%20dims%20without%20re%2Dembedding,%2A%20snowflake%2Darctic%2Dembed%2Dl%2Dv2.>
- <https://www.promptquorum.com/power-local-llm/best-embedding-models-local-rag-2026`>
- <https://www.reddit.com/r/GPT3/comments/xa4mh2/selective_annotation_makes_language_models_better/>
- <https://www.reddit.com/r/LangChain/comments/170jigz/my_strategy_for_picking_a_vector_database_a/>
- <https://www.reddit.com/r/LocalLLaMA/comments/1ehlazq/introducing_sqlitevec_v010_a_vector_search_sqlite/>
- <https://www.reddit.com/r/LocalLLaMA/comments/1ehlazq/introducing_sqlitevec_v010_a_vector_search_sqlite/#:~:text=Introducing%20sqlite%2Dvec%20v0,Replacing%20vector%20databases%20with%20SQLite%20and%20SIMD%20hypervectors%20in%20under%201.2GB%20VRAM%20%28Hillock%29%20r/LocalLLaMA.>
- <https://www.researchgate.net/publication/376405171_Coverage-based_Example_Selection_for-In-Context_Learning>
- <https://www.researchgate.net/publication/376405171_Coverage-based_Example_Selection_for-In-Context_Learning`>
- <https://www.researchgate.net/publication/376405171_Coverage-based_Example_Selection_for_In-Context_Learning>
- <https://www.researchgate.net/publication/376405171_Coverage-based_Example_Selection_for_In-Context_Learning#:~:text=Although%20some%20recent%20work%20incorporates%20feature%20coverage%20..,examples%20to%20the%20query%2C%20the>
- <https://www.researchgate.net/publication/391669422_Assessing_advanced_handwritten_text_recognition_engines_for_digitizing_historical_documents>
- <https://www.semanticscholar.org/paper/52350cfb03f4cccdbe141727334a5083bd613222,>
- <https://www.semanticscholar.org/paper/52350cfb03f4cccdbe141727334a5083bd613222`,>
- <https://www.semanticscholar.org/paper/Coverage-based-Example-Selection-for-In-Context-Gupta-Gardner/52350cfb03f4cccdbe141727334a5083bd613222>
- <https://www.semanticscholar.org/paper/Coverage-based-Example-Selection-for-In-Context-Gupta-Gardner/52350cfb03f4cccdbe141727334a5083bd613222#:~:text=An%20Empirical%20Comparison%20of%20Few%2DShot%20Example%20Selection%20Strategies%20for%20..,The%20Role%20of%20Diversity%20in%20In%2DContext%20Learning%20for%20Large%20Language%20Models.>
- <https://www.semanticscholar.org/paper/HistBERT%3A-A-Pre-trained-Language-Model-for-Lexical-Qiu-Xu/1cee062839bf769565bc64df1d7842ff0b223f3d>
- <https://www.semanticscholar.org/paper/HistBERT%3A-A-Pre-trained-Language-Model-for-Lexical-Qiu-Xu/1cee062839bf769565bc64df1d7842ff0b223f3d#:~:text=This%20work%20presents%20a%20pre%2Dtrained%20BERT%2Dbased%20language%20model%2C%20HistBERT%2C%20trained%20on%20the%20balanced%20Corpus%20of%20Historical%20American%20English%2C%20and%20suggests%20that%20the%20effectiveness%20of%20contextual%20embeddings%20in%20diachronic%20semantic%20analysis%20is%20dependent%20on%20the%20temporal%20profile%20of%20the%20input%20text,1%2C032%20Citations.>
- <https://www.thieme-connect.com/products/ejournals/html/10.1055/s-0042-1742388>
- <https://www.twstalnaker.com/resources/chr25.pdf>
- <https://www.twstalnaker.com/resources/chr25.pdf#:~:text=This%20model%20choice%20addresses%20the%20challenge%20of%20handling%20both%20Latin%20and%20Greek%20inscriptions%20within%20a%20single%20system%20while%20maintaining%20high%2Dquality%20semantic%20representations,DOI%3A%2010.48550/arXiv.%20%7B%22isScientific%22%3Atrue%2C%22citationCount%22%3A0%2C%22authors%22%3A%5B%5D%2C%22doi%22%3A%22%22%2C%22issuedYear%22%3A0%2C%22publisher%22%3A%22%22%2C%22containerTitle%22%3A%22%22%2C%22title%22%3A%22%22%2C%22page%22%3A%22%22%2C%22volume%22%3A%22%22%2C%22abstract%22%3A%22%22%7D>
- <https://www.twstalnaker.com/resources/chr25.pdf`>
- <https://www.uni-koblenz.de/de/informatik/ist/juerjens/team/katharina-grosser/publikationen/eaep-dectection/@@download/file>
- <https://www.uni-koblenz.de/de/informatik/ist/juerjens/team/katharina-grosser/publikationen/eaep-dectection/@@download/file#:~:text=Published%20version%20available%20under%20https%3A//doi.org/10.1016/j.infsof.2023.107203,After%20all%20letters%20are%20lowered%20in%20line%201%2C%20special%20charac%2D%20ters%20are%20cleaned%20up%20in%20line%202.>
- <https://www.zora.uzh.ch/server/api/core/bitstreams/d11e5a07-0c3d-4ec8-af83-614e1f3f0ff2/content>
- <https://zenodo.org/records/20642057>
- <https://zenodo.org/records/20642057#:~:text=Transcription%20guidelines%2C%20Normalization%2C%20and%20Transformations,dach%2Dgt.>
- <https://zenodo.org/records/21788410>
- <https://zfdg.de/sites/default/files/pdf_uploads/2025_008_Pollin-et-al_Generative-AI.pdf>
- <https://zfdg.de/sites/default/files/pdf_uploads/2025_008_Pollin-et-al_Generative-AI.pdf#:~:text=Normalization%20of%20texts%20transcribed%20from%20historical%20documents%20to%20improve%20readability%2C%20searchability%2C%20and,%28sic%29%20application%20%28available%20as%20github%20repository%29.%20%7B%22isScientific%22%3Atrue%2C%22citationCount%22%3A0%2C%22authors%22%3A%5B%5D%2C%22doi%22%3A%22%22%2C%22issuedYear%22%3A0%2C%22publisher%22%3A%22%22%2C%22containerTitle%22%3A%22%22%2C%22title%22%3A%22%22%2C%22page%22%3A%22%22%2C%22volume%22%3A%22%22%2C%22abstract%22%3A%22%22%7D>
- <https://zfdg.de/sites/default/files/pdf_uploads/2025_008_Pollin-et-al_Generative-AI.pdf`>
