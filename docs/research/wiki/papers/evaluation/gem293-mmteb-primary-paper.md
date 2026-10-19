---
key: "gem293-mmteb-primary-paper"
aliases: ["LIT-293"]
lit_ids: ["LIT-293"]
status: "skimmed"
read: "The abstract, benchmark construction and model comparisons support over 500 tasks, 250+ languages and the paper's E5-large-instruct result. It is a snapshot over evaluated models, not a perpetual best-under-1B assertion. E5-large-instruct and E5-large are distinct model IDs. Gemini's table substitutes the latter and treats the ranking as current and directly historical. These substitutions are not supported. This paper is distinct from original MTEB, LIT-048."
evidence_scope: "The abstract, benchmark construction and model comparisons support over 500 tasks, 250+ languages and the paper's E5-large-instruct result. It is a snapshot over evaluated models, not a perpetual best-under-1B assertion. E5-large-instruct and E5-large are distinct model IDs. Gemini's table substitutes the latter and treats the ranking as current and directly historical. These substitutions are not supported. This paper is distinct from original MTEB, LIT-048.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "paper"
tags: ["evaluation"]
---
<!-- meta -->
# MMTEB: Massive Multilingual Text Embedding Benchmark

**Kenneth Enevoldsen, Isaac Chung, Imene Kerboua, Márton Kardos, Ashwin Mathur, David Stap, Jay Gala, Wissam Siblini, Dominik Krzemiński, Genta Indra Winata, Saba Sturua, Saiteja Utpala, Mathieu Ciancone, Marion Schaeffer, Gabriel Sequeira, Diganta Misra, Shreeya Dhakal, Jonathan Rystrøm, Roman Solomatin, Ömer Çağatan, Akash Kundu, Martin Bernstorff, Shitao Xiao, Akshita Sukhlecha, Bhavish Pahwa, Rafał Poświata, Kranthi Kiran GV, Shawon Ashraf, Daniel Auras, Björn Plüster, Jan Philipp Harries, Loïc Magne, Isabelle Mohr, Mariya Hendriksen, Dawei Zhu, Hippolyte Gisserot-Boukhlef, Tom Aarsen, Jan Kostkan, Konrad Wojtasik, Taemin Lee, Marek Šuppa, Crystina Zhang, Roberta Rocca, Mohammed Hamdy, Andrianos Michail, John Yang, Manuel Faysse, Aleksei Vatolin, Nandan Thakur, Manan Dey, Dipam Vasani, Pranjal Chitale, Simone Tedeschi, Nguyen Tai, Artem Snegirev, Michael Günther, Mengzhou Xia, Weijia Shi, Xing Han Lù, Jordan Clive, Gayatri Krishnakumar, Anna Maksimova, Silvan Wehrli, Maria Tikhonova, Henil Panchal, Aleksandr Abramov, Malte Ostendorff, Zheng Liu, Simon Clematide, Lester James Miranda, Alena Fenogenova, Guangyu Song, Ruqiya Bin Safi, Wen-Ding Li, Alessia Borghini, Federico Cassano, Hongjin Su, Jimmy Lin, Howard Yen, Lasse Hansen, Sara Hooker, Chenghao Xiao, Vaibhav Adlakha, Orion Weller, Siva Reddy, Niklas Muennighoff** | ICLR 2025 | 2025

**Full citation:** Kenneth Enevoldsen, Isaac Chung, Imene Kerboua, Márton Kardos, Ashwin Mathur, David Stap, Jay Gala, Wissam Siblini, Dominik Krzemiński, Genta Indra Winata, Saba Sturua, Saiteja Utpala, Mathieu Ciancone, Marion Schaeffer, Gabriel Sequeira, Diganta Misra, Shreeya Dhakal, Jonathan Rystrøm, Roman Solomatin, Ömer Çağatan, Akash Kundu, Martin Bernstorff, Shitao Xiao, Akshita Sukhlecha, Bhavish Pahwa, Rafał Poświata, Kranthi Kiran GV, Shawon Ashraf, Daniel Auras, Björn Plüster, Jan Philipp Harries, Loïc Magne, Isabelle Mohr, Mariya Hendriksen, Dawei Zhu, Hippolyte Gisserot-Boukhlef, Tom Aarsen, Jan Kostkan, Konrad Wojtasik, Taemin Lee, Marek Šuppa, Crystina Zhang, Roberta Rocca, Mohammed Hamdy, Andrianos Michail, John Yang, Manuel Faysse, Aleksei Vatolin, Nandan Thakur, Manan Dey, Dipam Vasani, Pranjal Chitale, Simone Tedeschi, Nguyen Tai, Artem Snegirev, Michael Günther, Mengzhou Xia, Weijia Shi, Xing Han Lù, Jordan Clive, Gayatri Krishnakumar, Anna Maksimova, Silvan Wehrli, Maria Tikhonova, Henil Panchal, Aleksandr Abramov, Malte Ostendorff, Zheng Liu, Simon Clematide, Lester James Miranda, Alena Fenogenova, Guangyu Song, Ruqiya Bin Safi, Wen-Ding Li, Alessia Borghini, Federico Cassano, Hongjin Su, Jimmy Lin, Howard Yen, Lasse Hansen, Sara Hooker, Chenghao Xiao, Vaibhav Adlakha, Orion Weller, Siva Reddy and Niklas Muennighoff. *MMTEB: Massive Multilingual Text Embedding Benchmark*. arXiv:2502.13595, v1 2025-02-19; accepted ICLR 2025 per primary record. **Identity verified: yes. Support: partly.** [Versioned record](https://arxiv.org/abs/2502.13595v1), [v1 full text](https://arxiv.org/html/2502.13595v1). The 86-author byline above follows the exact v1 record, rather than a later profile.

No local open-access PDF recorded; this may be a document or software source. | https://arxiv.org/abs/2502.13595v1 | https://arxiv.org/html/2502.13595v1

Key: `gem293-mmteb-primary-paper` | Area: `evaluation` | Type: `paper`

LIT IDs: LIT-293

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2025-02-19",
  "identity_verified": true,
  "summary": "The abstract, benchmark construction and model comparisons support over 500 tasks, 250+ languages and the paper's E5-large-instruct result. It is a snapshot over evaluated models, not a perpetual best-under-1B assertion. E5-large-instruct and E5-large are distinct model IDs. Gemini's table substitutes the latter and treats the ranking as current and directly historical. These substitutions are not supported. This paper is distinct from original MTEB, LIT-048.",
  "claims": "| GEM-CL-VEC-40 | Current multilingual models are proven strongest for mixed historical Latin/ENHG. | not verifiable | Corpus use, broad model coverage and modern benchmarks do not establish a DMW ranking (LIT-288/293/304/342-345). |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "The abstract, benchmark construction and model comparisons support over 500 tasks, 250+ languages and the paper's E5-large-instruct result. It is a snapshot over evaluated models, not a perpetual best-under-1B assertion. E5-large-instruct and E5-large are distinct model IDs. Gemini's table substitutes the latter and treats the ranking as current and directly historical. These substitutions are not supported. This paper is distinct from original MTEB, LIT-048.",
  "evidence_scope": "The abstract, benchmark construction and model comparisons support over 500 tasks, 250+ languages and the paper's E5-large-instruct result. It is a snapshot over evaluated models, not a perpetual best-under-1B assertion. E5-large-instruct and E5-large are distinct model IDs. Gemini's table substitutes the latter and treats the ranking as current and directly historical. These substitutions are not supported. This paper is distinct from original MTEB, LIT-048.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-293 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Kenneth Enevoldsen, Isaac Chung, Imene Kerboua, Márton Kardos, Ashwin Mathur, David Stap, Jay Gala, Wissam Siblini, Dominik Krzemiński, Genta Indra Winata, Saba Sturua, Saiteja Utpala, Mathieu Ciancone, Marion Schaeffer, Gabriel Sequeira, Diganta Misra, Shreeya Dhakal, Jonathan Rystrøm, Roman Solomatin, Ömer Çağatan, Akash Kundu, Martin Bernstorff, Shitao Xiao, Akshita Sukhlecha, Bhavish Pahwa, Rafał Poświata, Kranthi Kiran GV, Shawon Ashraf, Daniel Auras, Björn Plüster, Jan Philipp Harries, Loïc Magne, Isabelle Mohr, Mariya Hendriksen, Dawei Zhu, Hippolyte Gisserot-Boukhlef, Tom Aarsen, Jan Kostkan, Konrad Wojtasik, Taemin Lee, Marek Šuppa, Crystina Zhang, Roberta Rocca, Mohammed Hamdy, Andrianos Michail, John Yang, Manuel Faysse, Aleksei Vatolin, Nandan Thakur, Manan Dey, Dipam Vasani, Pranjal Chitale, Simone Tedeschi, Nguyen Tai, Artem Snegirev, Michael Günther, Mengzhou Xia, Weijia Shi, Xing Han Lù, Jordan Clive, Gayatri Krishnakumar, Anna Maksimova, Silvan Wehrli, Maria Tikhonova, Henil Panchal, Aleksandr Abramov, Malte Ostendorff, Zheng Liu, Simon Clematide, Lester James Miranda, Alena Fenogenova, Guangyu Song, Ruqiya Bin Safi, Wen-Ding Li, Alessia Borghini, Federico Cassano, Hongjin Su, Jimmy Lin, Howard Yen, Lasse Hansen, Sara Hooker, Chenghao Xiao, Vaibhav Adlakha, Orion Weller, Siva Reddy and Niklas Muennighoff. *MMTEB: Massive Multilingual Text Embedding Benchmark*. arXiv:2502.13595, v1 2025-02-19; accepted ICLR 2025 per primary record. **Identity verified: yes. Support: partly.** [Versioned record](https://arxiv.org/abs/2502.13595v1), [v1 full text](https://arxiv.org/html/2502.13595v1). The 86-author byline above follows the exact v1 record, rather than a later profile.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The abstract, benchmark construction and model comparisons support over 500 tasks, 250+ languages and the paper's E5-large-instruct result. It is a snapshot over evaluated models, not a perpetual best-under-1B assertion. E5-large-instruct and E5-large are distinct model IDs. Gemini's table substitutes the latter and treats the ranking as current and directly historical. These substitutions are not supported. This paper is distinct from original MTEB, LIT-048.

### Checks, version and read scope

The abstract, benchmark construction and model comparisons support over 500 tasks, 250+ languages and the paper's E5-large-instruct result. It is a snapshot over evaluated models, not a perpetual best-under-1B assertion. E5-large-instruct and E5-large are distinct model IDs. Gemini's table substitutes the latter and treats the ranking as current and directly historical. These substitutions are not supported. This paper is distinct from original MTEB, LIT-048.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-40 | Current multilingual models are proven strongest for mixed historical Latin/ENHG. | not verifiable | Corpus use, broad model coverage and modern benchmarks do not establish a DMW ranking (LIT-288/293/304/342-345). |

### Numbers and setup limits

The abstract, benchmark construction and model comparisons support over 500 tasks, 250+ languages and the paper's E5-large-instruct result. It is a snapshot over evaluated models, not a perpetual best-under-1B assertion. E5-large-instruct and E5-large are distinct model IDs. This paper is distinct from original MTEB, LIT-048.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for MMTEB: Massive Multilingual Text Embedding Benchmark evidence within [[Embeddings and vector indexes]]. Gemini's table substitutes the latter and treats the ranking as current and directly historical.

### Ours vs theirs

It is a snapshot over evaluated models, not a perpetual best-under-1B assertion. These substitutions are not supported. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It is a snapshot over evaluated models, not a perpetual best-under-1B assertion. These substitutions are not supported.

Related source identities: [[muennighoff2023mteb|LIT-048]], [[gem288-decoding-bullinger-letters|LIT-288]], [[gem304-enhg-translation-study|LIT-304]], [[gem342-nomic-multilingual-moe-model-card|LIT-342]], [[gem343-jina-v3-model-card|LIT-343]], [[gem344-multilingual-e5-base-card|LIT-344]], [[gem230-bge-m3|LIT-345]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
