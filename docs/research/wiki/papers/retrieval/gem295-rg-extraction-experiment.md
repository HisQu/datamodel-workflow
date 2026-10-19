---
key: "gem295-rg-extraction-experiment"
aliases: ["LIT-295"]
lit_ids: ["LIT-295"]
status: "skimmed"
read: "Methods, Tables 1-2 and discussion compare zero-shot GLiNER2 configurations using raw text or all-possible dictionary expansions. They report 733 entries, 191 ambiguous, and structural extraction failures. Gemini correctly identifies the warning about expansion. It adds untested explanations about E5/BGE cognate decoding and claims a few-shot selector cures the observed bias. This paper tests neither assertion."
evidence_scope: "Methods, Tables 1-2 and discussion compare zero-shot GLiNER2 configurations using raw text or all-possible dictionary expansions. They report 733 entries, 191 ambiguous, and structural extraction failures. Gemini correctly identifies the warning about expansion. It adds untested explanations about E5/BGE cognate decoding and claims a few-shot selector cures the observed bias. This paper tests neither assertion.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "paper"
tags: ["retrieval"]
---
<!-- meta -->
# Schema-Driven Information Extraction from Medieval Latin Regesten: A Four-Way Evaluation of GLiNER2 for Ontology Population

**Luana Moraes Costa, Bärbel Kröger, Christian Popp** | SemDH 2026 proceedings-hosted paper, 2026 | 2026

**Full citation:** Luana Moraes Costa, Bärbel Kröger and Christian Popp. *Schema-Driven Information Extraction from Medieval Latin Regesten: A Four-Way Evaluation of GLiNER2 for Ontology Population*. SemDH 2026 proceedings-hosted paper, 2026; exact publication day not established. **Identity verified: yes. Support: partly.** [Working full paper](https://semdh.github.io/assets/papers2026/SemDH2026_paper_11.pdf).

No local open-access PDF recorded; this may be a document or software source. | https://semdh.github.io/assets/papers2026/SemDH2026_paper_11.pdf

Key: `gem295-rg-extraction-experiment` | Area: `retrieval` | Type: `paper`

LIT IDs: LIT-295

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "Methods, Tables 1-2 and discussion compare zero-shot GLiNER2 configurations using raw text or all-possible dictionary expansions. They report 733 entries, 191 ambiguous, and structural extraction failures. Gemini correctly identifies the warning about expansion. It adds untested explanations about E5/BGE cognate decoding and claims a few-shot selector cures the observed bias. This paper tests neither assertion.",
  "claims": "| GEM-CL-VEC-49 | RG's expansion list has 733 entries, 191 ambiguous, and the large model's Ort count is 93 vs 81. | yes | LIT-295 methods and Table 2 support these counts. They are output counts, not precision/F1 estimates. |\n| GEM-CL-VEC-65 | Top-k few-shot selection caused the zero-shot RG Ad-instar collapse. | no | LIT-295 evaluates zero-shot GLiNER2, not the report's nearest-example prompting. The asserted causal connection was not tested. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Methods, Tables 1-2 and discussion compare zero-shot GLiNER2 configurations using raw text or all-possible dictionary expansions. They report 733 entries, 191 ambiguous, and structural extraction failures. Gemini correctly identifies the warning about expansion. It adds untested explanations about E5/BGE cognate decoding and claims a few-shot selector cures the observed bias. This paper tests neither assertion.",
  "evidence_scope": "Methods, Tables 1-2 and discussion compare zero-shot GLiNER2 configurations using raw text or all-possible dictionary expansions. They report 733 entries, 191 ambiguous, and structural extraction failures. Gemini correctly identifies the warning about expansion. It adds untested explanations about E5/BGE cognate decoding and claims a few-shot selector cures the observed bias. This paper tests neither assertion.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-295 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Luana Moraes Costa, Bärbel Kröger and Christian Popp. *Schema-Driven Information Extraction from Medieval Latin Regesten: A Four-Way Evaluation of GLiNER2 for Ontology Population*. SemDH 2026 proceedings-hosted paper, 2026; exact publication day not established. **Identity verified: yes. Support: partly.** [Working full paper](https://semdh.github.io/assets/papers2026/SemDH2026_paper_11.pdf).

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Methods, Tables 1-2 and discussion compare zero-shot GLiNER2 configurations using raw text or all-possible dictionary expansions. They report 733 entries, 191 ambiguous, and structural extraction failures. Gemini correctly identifies the warning about expansion. It adds untested explanations about E5/BGE cognate decoding and claims a few-shot selector cures the observed bias. This paper tests neither assertion.

### Checks, version and read scope

Methods, Tables 1-2 and discussion compare zero-shot GLiNER2 configurations using raw text or all-possible dictionary expansions. They report 733 entries, 191 ambiguous, and structural extraction failures. Gemini correctly identifies the warning about expansion. It adds untested explanations about E5/BGE cognate decoding and claims a few-shot selector cures the observed bias. This paper tests neither assertion.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-49 | RG's expansion list has 733 entries, 191 ambiguous, and the large model's Ort count is 93 vs 81. | yes | LIT-295 methods and Table 2 support these counts. They are output counts, not precision/F1 estimates. |
| GEM-CL-VEC-65 | Top-k few-shot selection caused the zero-shot RG Ad-instar collapse. | no | LIT-295 evaluates zero-shot GLiNER2, not the report's nearest-example prompting. The asserted causal connection was not tested. |

### Numbers and setup limits

Methods, Tables 1-2 and discussion compare zero-shot GLiNER2 configurations using raw text or all-possible dictionary expansions. They report 733 entries, 191 ambiguous, and structural extraction failures. It adds untested explanations about E5/BGE cognate decoding and claims a few-shot selector cures the observed bias.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Schema-Driven Information Extraction from Medieval Latin Regesten: A Four-Way Evaluation of GLiNER2 for Ontology Population evidence within [[Embeddings and vector indexes]]. Methods, Tables 1-2 and discussion compare zero-shot GLiNER2 configurations using raw text or all-possible dictionary expansions.

### Ours vs theirs

It adds untested explanations about E5/BGE cognate decoding and claims a few-shot selector cures the observed bias. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It adds untested explanations about E5/BGE cognate decoding and claims a few-shot selector cures the observed bias.


[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
