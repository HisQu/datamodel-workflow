---
key: "gem229-sqlite-fts5"
aliases: ["LIT-229"]
lit_ids: ["LIT-229"]
status: "skimmed"
read: "Trigram tokenizer §4.3.4, prefix queries and BM25 documentation."
evidence_scope: "Trigram tokenizer §4.3.4, prefix queries and BM25 documentation.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["retrieval"]
---
<!-- meta -->
# SQLite FTS5 Extension

**SQLite project** | Undated living official documentation,  | year not recorded

**Full citation:** SQLite project. SQLite FTS5 Extension. Undated living official documentation, retrieved 2026-10-19; no release pinned.

No local open-access PDF recorded; this may be a document or software source. | https://sqlite.org/fts5.html

Key: `gem229-sqlite-fts5` | Area: `retrieval` | Type: `document`

LIT IDs: LIT-229

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "FTS5 supports token search, prefix queries, BM25 and a trigram tokenizer. Trigrams provide substring matching; they do not supply Latin/German morphological analysis. The report combines distinct options without an evaluated tokenizer/query contract.",
  "claims": "| <a id=\"gem-cl-onto-083\"></a>GEM-CL-ONTO-083 | **no** | FTS5 trigrams are substring matching, not Latin/German stemming. Prefix matching and tokenizer choice need separate configuration. | [LIT-229](https://sqlite.org/fts5.html) |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Trigram tokenizer §4.3.4, prefix queries and BM25 documentation.",
  "evidence_scope": "Trigram tokenizer §4.3.4, prefix queries and BM25 documentation.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-229 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** SQLite project. SQLite FTS5 Extension. Undated living official documentation, retrieved 2026-10-19; no release pinned.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

FTS5 supports token search, prefix queries, BM25 and a trigram tokenizer. Trigrams provide substring matching; they do not supply Latin/German morphological analysis. The report combines distinct options without an evaluated tokenizer/query contract.

### Checks, version and read scope

Trigram tokenizer §4.3.4, prefix queries and BM25 documentation.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-083"></a>GEM-CL-ONTO-083 | **no** | FTS5 trigrams are substring matching, not Latin/German stemming. Prefix matching and tokenizer choice need separate configuration. | [LIT-229](https://sqlite.org/fts5.html) |

### Numbers and setup limits

FTS5 supports token search, prefix queries, BM25 and a trigram tokenizer. The report combines distinct options without an evaluated tokenizer/query contract.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for SQLite FTS5 Extension evidence within [[Ontology lookup]]. Trigrams provide substring matching; they do not supply Latin/German morphological analysis.

### Ours vs theirs

Trigrams provide substring matching; they do not supply Latin/German morphological analysis. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Trigrams provide substring matching; they do not supply Latin/German morphological analysis.


[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
