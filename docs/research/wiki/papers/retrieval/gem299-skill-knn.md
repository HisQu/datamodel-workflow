---
key: "gem299-skill-knn"
aliases: ["LIT-299"]
lit_ids: ["LIT-299"]
status: "skimmed"
read: "The method creates skill descriptions with prompting, then retrieves neighbours in their embedding space. Experiments cover semantic parsing. Gemini calls it \"Ye et al., 2022\" and uses it as the source of MMR. Both attributions are wrong. It is relevant evidence that raw-text similarity can miss task utility, but is not the proposed coverage-bonus selector or a historical-extraction result. The actual MMR source is reused LIT-052."
evidence_scope: "The method creates skill descriptions with prompting, then retrieves neighbours in their embedding space. Experiments cover semantic parsing. Gemini calls it \"Ye et al., 2022\" and uses it as the source of MMR. Both attributions are wrong. It is relevant evidence that raw-text similarity can miss task utility, but is not the proposed coverage-bonus selector or a historical-extraction result. The actual MMR source is reused LIT-052.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "paper"
tags: ["retrieval"]
---
<!-- meta -->
# Skill-Based Few-Shot Selection for In-Context Learning

**Shengnan An, Bo Zhou, Zeqi Lin, Qiang Fu, Bei Chen, Nanning Zheng, Weizhu Chen, Jian-Guang Lou** | EMNLP 2023 | 2023

**Full citation:** Shengnan An, Bo Zhou, Zeqi Lin, Qiang Fu, Bei Chen, Nanning Zheng, Weizhu Chen and Jian-Guang Lou. *Skill-Based Few-Shot Selection for In-Context Learning*. arXiv:2305.14210v2, 2023-10-10; EMNLP 2023 main conference per primary record. **Identity verified: yes. Support: no for Gemini's author/method attribution.** [Working full text](https://arxiv.org/html/2305.14210v2).

No local open-access PDF recorded; this may be a document or software source. | https://arxiv.org/html/2305.14210v2

Key: `gem299-skill-knn` | Area: `retrieval` | Type: `paper`

LIT IDs: LIT-299

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2023-10-10",
  "identity_verified": true,
  "summary": "The method creates skill descriptions with prompting, then retrieves neighbours in their embedding space. Experiments cover semantic parsing. Gemini calls it \"Ye et al., 2022\" and uses it as the source of MMR. Both attributions are wrong. It is relevant evidence that raw-text similarity can miss task utility, but is not the proposed coverage-bonus selector or a historical-extraction result. The actual MMR source is reused LIT-052.",
  "claims": "| GEM-CL-VEC-60 | Skill-Based Few-Shot Selection is Ye et al. 2022 and introduces MMR. | no | LIT-299 is An and coauthors, 2023, and proposes Skill-KNN. Carbonell/Goldstein introduced MMR, LIT-052. |",
  "support": "no",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "The method creates skill descriptions with prompting, then retrieves neighbours in their embedding space. Experiments cover semantic parsing. Gemini calls it \"Ye et al., 2022\" and uses it as the source of MMR. Both attributions are wrong. It is relevant evidence that raw-text similarity can miss task utility, but is not the proposed coverage-bonus selector or a historical-extraction result. The actual MMR source is reused LIT-052.",
  "evidence_scope": "The method creates skill descriptions with prompting, then retrieves neighbours in their embedding space. Experiments cover semantic parsing. Gemini calls it \"Ye et al., 2022\" and uses it as the source of MMR. Both attributions are wrong. It is relevant evidence that raw-text similarity can miss task utility, but is not the proposed coverage-bonus selector or a historical-extraction result. The actual MMR source is reused LIT-052.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-299 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Shengnan An, Bo Zhou, Zeqi Lin, Qiang Fu, Bei Chen, Nanning Zheng, Weizhu Chen and Jian-Guang Lou. *Skill-Based Few-Shot Selection for In-Context Learning*. arXiv:2305.14210v2, 2023-10-10; EMNLP 2023 main conference per primary record. **Identity verified: yes. Support: no for Gemini's author/method attribution.** [Working full text](https://arxiv.org/html/2305.14210v2).

**Source identity:** verified. **This report’s source-bundle support:** no.

### English source summary

The method creates skill descriptions with prompting, then retrieves neighbours in their embedding space. Experiments cover semantic parsing. Gemini calls it "Ye et al., 2022" and uses it as the source of MMR. Both attributions are wrong. It is relevant evidence that raw-text similarity can miss task utility, but is not the proposed coverage-bonus selector or a historical-extraction result. The actual MMR source is reused LIT-052.

### Checks, version and read scope

The method creates skill descriptions with prompting, then retrieves neighbours in their embedding space. Experiments cover semantic parsing. Gemini calls it "Ye et al., 2022" and uses it as the source of MMR. Both attributions are wrong. It is relevant evidence that raw-text similarity can miss task utility, but is not the proposed coverage-bonus selector or a historical-extraction result. The actual MMR source is reused LIT-052.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-60 | Skill-Based Few-Shot Selection is Ye et al. 2022 and introduces MMR. | no | LIT-299 is An and coauthors, 2023, and proposes Skill-KNN. Carbonell/Goldstein introduced MMR, LIT-052. |

### Numbers and setup limits

Gemini calls it "Ye et al., 2022" and uses it as the source of MMR. The actual MMR source is reused LIT-052.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Skill-Based Few-Shot Selection for In-Context Learning evidence within [[Embeddings and vector indexes]]. It is relevant evidence that raw-text similarity can miss task utility, but is not the proposed coverage-bonus selector or a historical-extraction result.

### Ours vs theirs

Both attributions are wrong. It is relevant evidence that raw-text similarity can miss task utility, but is not the proposed coverage-bonus selector or a historical-extraction result. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Both attributions are wrong. It is relevant evidence that raw-text similarity can miss task utility, but is not the proposed coverage-bonus selector or a historical-extraction result.

Related source identities: [[carbonell1998mmr|LIT-052]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
