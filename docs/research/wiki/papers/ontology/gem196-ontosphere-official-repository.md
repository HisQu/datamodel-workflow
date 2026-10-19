---
key: "gem196-ontosphere-official-repository"
aliases: ["LIT-196"]
lit_ids: ["LIT-196"]
status: "skimmed"
read: "Reason/Repair/Validate sections and benchmark caveats."
evidence_scope: "Reason/Repair/Validate sections and benchmark caveats.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["ontology"]
---
<!-- meta -->
# Ontosphere

**ThHanke and contributors** | Browser RDF/ontology editor | year not recorded

**Full citation:** ThHanke and contributors. Ontosphere. Browser RDF/ontology editor; undated living repository, retrieved 2026-10-19. A full personal author name and pinned release were not verified.

No local open-access PDF recorded; this may be a document or software source. | https://github.com/ThHanke/ontosphere

Key: `gem196-ontosphere-official-repository` | Area: `ontology` | Type: `document`

LIT IDs: LIT-196

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The project documents Konclude WASM, SHACL, provenance and verified repair suggestions. These are implementation claims, not independent production validation. One benchmark explicitly treats a 15-second reasoner timeout as inconsistency detection. That interpretation must not transfer into DMW’s semantic results.",
  "claims": "| <a id=\"gem-cl-onto-036\"></a>GEM-CL-ONTO-036 | **partly** | Ontosphere documents browser reasoning, shapes and provenance/repair interfaces. The claimed production maturity and single-diagnosis effectiveness were not independently demonstrated. | [LIT-196](https://github.com/ThHanke/ontosphere) |\n| <a id=\"gem-cl-onto-053\"></a>GEM-CL-ONTO-053 | **no** | Ontosphere’s benchmark treating a timeout as inconsistency detection cannot justify a deterministic semantic verdict. Timeout is incomplete evidence. | [LIT-196](https://github.com/ThHanke/ontosphere), [LIT-243](https://github.com/konclude/Konclude) |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Reason/Repair/Validate sections and benchmark caveats.",
  "evidence_scope": "Reason/Repair/Validate sections and benchmark caveats.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-196 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** ThHanke and contributors. Ontosphere. Browser RDF/ontology editor; undated living repository, retrieved 2026-10-19. A full personal author name and pinned release were not verified.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The project documents Konclude WASM, SHACL, provenance and verified repair suggestions. These are implementation claims, not independent production validation. One benchmark explicitly treats a 15-second reasoner timeout as inconsistency detection. That interpretation must not transfer into DMW’s semantic results.

### Checks, version and read scope

Reason/Repair/Validate sections and benchmark caveats.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-036"></a>GEM-CL-ONTO-036 | **partly** | Ontosphere documents browser reasoning, shapes and provenance/repair interfaces. The claimed production maturity and single-diagnosis effectiveness were not independently demonstrated. | [LIT-196](https://github.com/ThHanke/ontosphere) |
| <a id="gem-cl-onto-053"></a>GEM-CL-ONTO-053 | **no** | Ontosphere’s benchmark treating a timeout as inconsistency detection cannot justify a deterministic semantic verdict. Timeout is incomplete evidence. | [LIT-196](https://github.com/ThHanke/ontosphere), [LIT-243](https://github.com/konclude/Konclude) |

### Numbers and setup limits

One benchmark explicitly treats a 15-second reasoner timeout as inconsistency detection.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Ontosphere evidence within [[Ontology lookup]]. That interpretation must not transfer into DMW’s semantic results.

### Ours vs theirs

These are implementation claims, not independent production validation. That interpretation must not transfer into DMW’s semantic results. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? These are implementation claims, not independent production validation. That interpretation must not transfer into DMW’s semantic results.

Related source identities: [[gem243-konclude|LIT-243]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
