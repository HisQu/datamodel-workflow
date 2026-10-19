---
key: "gem197-rigor"
aliases: ["LIT-197"]
lit_ids: ["LIT-197"]
status: "skimmed"
read: "Exact v1 HTML, §§3.2–3.4, 4.3–4.6 and Tables 2–3. Cited unversioned PDF resolves to a distinct v2 record, LIT-252."
evidence_scope: "Exact v1 HTML, §§3.2–3.4, 4.3–4.6 and Tables 2–3. Cited unversioned PDF resolves to a distinct v2 record, LIT-252.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "paper"
tags: ["ontology"]
---
<!-- meta -->
# Retrieval-Augmented Generation of Ontologies from Relational Databases

**Mojtaba Nayyeri, Athish A Yogi, Nadeen Fathallah, Ratan Bahadur Thapa, Hans-Michael Tautenhahn, Anton Schnurpel, Steffen Staab** | arXiv preprint | 2025

**Full citation:** Mojtaba Nayyeri, Athish A Yogi, Nadeen Fathallah, Ratan Bahadur Thapa, Hans-Michael Tautenhahn, Anton Schnurpel and Steffen Staab. Retrieval-Augmented Generation of Ontologies from Relational Databases. arXiv:2506.01232v1, 2025-06-02; preprint.

No local open-access PDF recorded; this may be a document or software source. | https://arxiv.org/html/2506.01232v1

Key: `gem197-rigor` | Area: `ontology` | Type: `paper`

LIT IDs: LIT-197

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2025-06-02",
  "identity_verified": true,
  "summary": "V1 retrieves with all-mpnet-base-v2 and FAISS, uses Manchester fragments and a generator/judge loop, and evaluates consistency with HermiT. MiniLM is used for an evaluation coverage score. The later v2 changes its retrieval encoder and author order. Claims must be attached to the right revision.",
  "claims": "| <a id=\"gem-cl-onto-041\"></a>GEM-CL-ONTO-041 | **partly** | RIGOR v1 uses MPNet for retrieval and MiniLM for evaluation. The cited current PDF is v2 and does use MiniLM retrieval. The report mixes revisions. | [LIT-197](https://arxiv.org/html/2506.01232v1), [LIT-252](https://arxiv.org/pdf/2506.01232v2), [LIT-233](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) |\n| <a id=\"gem-cl-onto-042\"></a>GEM-CL-ONTO-042 | **partly** | V2 explicitly sets k=3 per source. Both revisions retrieve ontology, external-repository and documentation context, broader than labels/definitions alone. | [LIT-197](https://arxiv.org/html/2506.01232v1), [LIT-252](https://arxiv.org/pdf/2506.01232v2) |\n| <a id=\"gem-cl-onto-043\"></a>GEM-CL-ONTO-043 | **partly** | Both RIGOR revisions report generation on two A100 GPUs. MiniLM feasibility is plausible, but no CPU-only DMW latency/re-indexing measurement is given. | [LIT-197](https://arxiv.org/html/2506.01232v1), [LIT-252](https://arxiv.org/pdf/2506.01232v2) |\n| <a id=\"gem-cl-onto-044\"></a>GEM-CL-ONTO-044 | **partly** | RIGOR’s generator/judge loop, graph checks and final HermiT/OOPS evaluations are real, but are not one uniform automated reasoner gate. | [LIT-197](https://arxiv.org/html/2506.01232v1), [LIT-252](https://arxiv.org/pdf/2506.01232v2) |\n| <a id=\"gem-cl-onto-045\"></a>GEM-CL-ONTO-045 | **yes** | RIGOR reports better quality than its baseline/non-iterative variants; v1 and v2 use different setups, databases and author order. | [LIT-197](https://arxiv.org/html/2506.01232v1), [LIT-252](https://arxiv.org/pdf/2506.01232v2) |\n| <a id=\"gem-cl-onto-060\"></a>GEM-CL-ONTO-060 | **partly** | Manchester is used in real studies and has an official grammar. Claims of highest LLM readability/comprehension lack an equivalent-information format benchmark; DL-ReasonSuite full text was blocked. | [LIT-015](https://www.w3.org/TR/owl2-manchester-syntax/), [LIT-197](https://arxiv.org/html/2506.01232v1), [LIT-207](https://api.crossref.org/works/10.3390/app16041821), [LIT-208](https://keet.wordpress.com/page/2/), [LIT-209](https://proceedings.mlr.press/v284/barua25a.html), [LIT-210](https://ceur-ws.org/Vol-3739/abstract-18.pdf) |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Exact v1 HTML, §§3.2–3.4, 4.3–4.6 and Tables 2–3. Cited unversioned PDF resolves to a distinct v2 record, LIT-252.",
  "evidence_scope": "Exact v1 HTML, §§3.2–3.4, 4.3–4.6 and Tables 2–3. Cited unversioned PDF resolves to a distinct v2 record, LIT-252.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-197 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Mojtaba Nayyeri, Athish A Yogi, Nadeen Fathallah, Ratan Bahadur Thapa, Hans-Michael Tautenhahn, Anton Schnurpel and Steffen Staab. Retrieval-Augmented Generation of Ontologies from Relational Databases. arXiv:2506.01232v1, 2025-06-02; preprint.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

V1 retrieves with all-mpnet-base-v2 and FAISS, uses Manchester fragments and a generator/judge loop, and evaluates consistency with HermiT. MiniLM is used for an evaluation coverage score. The later v2 changes its retrieval encoder and author order. Claims must be attached to the right revision.

### Checks, version and read scope

Exact v1 HTML, §§3.2–3.4, 4.3–4.6 and Tables 2–3. Cited unversioned PDF resolves to a distinct v2 record, LIT-252.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-041"></a>GEM-CL-ONTO-041 | **partly** | RIGOR v1 uses MPNet for retrieval and MiniLM for evaluation. The cited current PDF is v2 and does use MiniLM retrieval. The report mixes revisions. | [LIT-197](https://arxiv.org/html/2506.01232v1), [LIT-252](https://arxiv.org/pdf/2506.01232v2), [LIT-233](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) |
| <a id="gem-cl-onto-042"></a>GEM-CL-ONTO-042 | **partly** | V2 explicitly sets k=3 per source. Both revisions retrieve ontology, external-repository and documentation context, broader than labels/definitions alone. | [LIT-197](https://arxiv.org/html/2506.01232v1), [LIT-252](https://arxiv.org/pdf/2506.01232v2) |
| <a id="gem-cl-onto-043"></a>GEM-CL-ONTO-043 | **partly** | Both RIGOR revisions report generation on two A100 GPUs. MiniLM feasibility is plausible, but no CPU-only DMW latency/re-indexing measurement is given. | [LIT-197](https://arxiv.org/html/2506.01232v1), [LIT-252](https://arxiv.org/pdf/2506.01232v2) |
| <a id="gem-cl-onto-044"></a>GEM-CL-ONTO-044 | **partly** | RIGOR’s generator/judge loop, graph checks and final HermiT/OOPS evaluations are real, but are not one uniform automated reasoner gate. | [LIT-197](https://arxiv.org/html/2506.01232v1), [LIT-252](https://arxiv.org/pdf/2506.01232v2) |
| <a id="gem-cl-onto-045"></a>GEM-CL-ONTO-045 | **yes** | RIGOR reports better quality than its baseline/non-iterative variants; v1 and v2 use different setups, databases and author order. | [LIT-197](https://arxiv.org/html/2506.01232v1), [LIT-252](https://arxiv.org/pdf/2506.01232v2) |
| <a id="gem-cl-onto-060"></a>GEM-CL-ONTO-060 | **partly** | Manchester is used in real studies and has an official grammar. Claims of highest LLM readability/comprehension lack an equivalent-information format benchmark; DL-ReasonSuite full text was blocked. | [LIT-015](https://www.w3.org/TR/owl2-manchester-syntax/), [LIT-197](https://arxiv.org/html/2506.01232v1), [LIT-207](https://api.crossref.org/works/10.3390/app16041821), [LIT-208](https://keet.wordpress.com/page/2/), [LIT-209](https://proceedings.mlr.press/v284/barua25a.html), [LIT-210](https://ceur-ws.org/Vol-3739/abstract-18.pdf) |

### Numbers and setup limits

V1 retrieves with all-mpnet-base-v2 and FAISS, uses Manchester fragments and a generator/judge loop, and evaluates consistency with HermiT. The later v2 changes its retrieval encoder and author order.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Retrieval-Augmented Generation of Ontologies from Relational Databases evidence within [[Ontology lookup]]. V1 retrieves with all-mpnet-base-v2 and FAISS, uses Manchester fragments and a generator/judge loop, and evaluates consistency with HermiT.

### Ours vs theirs

Claims must be attached to the right revision. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Claims must be attached to the right revision.

Related source identities: [[w3c2012manchester|LIT-015]], [[gem207-dl-reasonsuite|LIT-207]], [[gem208-keet-blog-page|LIT-208]], [[gem209-description-logic-concept-learning|LIT-209]], [[gem210-early-active-ontology-learning|LIT-210]], [[gem233-all-minilm-l6-v2-checkpoint|LIT-233]], [[gem252-rigor-revised-preprint|LIT-252]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
