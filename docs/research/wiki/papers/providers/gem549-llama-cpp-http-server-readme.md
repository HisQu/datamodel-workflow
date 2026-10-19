---
key: "gem549-llama-cpp-http-server-readme"
aliases: ["LIT-549"]
lit_ids: ["LIT-549"]
status: "skimmed"
read: "** Models/router inspection, /props, chat completion timings and usage examples."
evidence_scope: "** Models/router inspection, /props, chat completion timings and usage examples.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# llama.cpp HTTP server README

**llama.cpp / ggml-org contributors** | raw.githubusercontent.com | year not recorded

**Full citation:** llama.cpp / ggml-org contributors. *llama.cpp HTTP server README*. Publisher/platform: raw.githubusercontent.com. Undated moving master/tools/server/README.md. Retrieved/checked 2026-10-19.

No local open-access PDF recorded; this may be a document or software source. | https://raw.githubusercontent.com/ggml-org/llama.cpp/master/tools/server/README.md

Key: `gem549-llama-cpp-http-server-readme` | Area: `providers` | Type: `document`

LIT IDs: LIT-549

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The README documents richer server/model inspection and timing extensions. Its detailed timing example uses cache_n rather than a timing key called cached_tokens; standard usage can expose cached_tokens separately. It also documents model autoloading on inspection routes. Read-only discovery can therefore have deployment side effects unless the operation is configured carefully.",
  "claims": "| GEM-CL-CAP-21 | llama.cpp and vLLM have different timing and inspection surfaces exactly as listed. | partly | LIT-487, LIT-539, LIT-549. Broad difference confirmed; detailed timing keys include cache_n, while cached_tokens belongs to usage. Every-response guarantee was not established. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "** Models/router inspection, /props, chat completion timings and usage examples.",
  "evidence_scope": "** Models/router inspection, /props, chat completion timings and usage examples.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-549 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** llama.cpp / ggml-org contributors. *llama.cpp HTTP server README*. Publisher/platform: raw.githubusercontent.com. Undated moving master/tools/server/README.md. Retrieved/checked 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The README documents richer server/model inspection and timing extensions. Its detailed timing example uses cache_n rather than a timing key called cached_tokens; standard usage can expose cached_tokens separately. It also documents model autoloading on inspection routes. Read-only discovery can therefore have deployment side effects unless the operation is configured carefully.

### Checks, version and read scope

** Models/router inspection, /props, chat completion timings and usage examples.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-21 | llama.cpp and vLLM have different timing and inspection surfaces exactly as listed. | partly | LIT-487, LIT-539, LIT-549. Broad difference confirmed; detailed timing keys include cache_n, while cached_tokens belongs to usage. Every-response guarantee was not established. |

### Numbers and setup limits

Its detailed timing example uses cache_n rather than a timing key called cached_tokens; standard usage can expose cached_tokens separately.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for llama.cpp HTTP server README evidence within [[Provider capabilities]]. The README documents richer server/model inspection and timing extensions.

### Ours vs theirs

Its detailed timing example uses cache_n rather than a timing key called cached_tokens; standard usage can expose cached_tokens separately. Read-only discovery can therefore have deployment side effects unless the operation is configured carefully. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Its detailed timing example uses cache_n rather than a timing key called cached_tokens; standard usage can expose cached_tokens separately. Read-only discovery can therefore have deployment side effects unless the operation is configured carefully.

Related source identities: [[gem487-vllm-quirks-netclaw|LIT-487]], [[gem539-vllm-serving-and-parser-contracts|LIT-539]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
