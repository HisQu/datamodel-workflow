---
key: "gem484-raycast-store-models-dev"
aliases: ["LIT-484"]
lit_ids: ["LIT-484"]
status: "skimmed"
read: "Data Source and version history. Primary resolution: LIT-101."
evidence_scope: "Data Source and version history. Primary resolution: LIT-101.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# Raycast Store: Models.dev

**Carles Andrés** | www.raycast.com | 2026

**Full citation:** Carles Andrés. *Raycast Store: Models.dev*. Publisher/platform: www.raycast.com. Raycast Store; initial release 2026-02-05; listed updates 2026-07-07. Retrieved/checked 2026-10-19. Citation IDs: 5.

No local open-access PDF recorded; this may be a document or software source. | https://www.raycast.com/carlesandres/models-dev

Key: `gem484-raycast-store-models-dev` | Area: `providers` | Type: `document`

LIT IDs: LIT-484

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The extension documents a bundled snapshot, official client refresh and cached model browsing. Its version history reports memory-related fixes. This is a real example of snapshot and refresh use. It does not show that every workflow engine must ship a model table or that offline inference remains available.",
  "claims": "| GEM-CL-CAP-39 | Models.dev separates canonical facts from provider overrides and provides api.json, models.json and catalog.json. | yes | LIT-101. README and live payloads verify endpoints and explicit base_model/canonical_model_id links. |\n| GEM-CL-CAP-55 | Bundled snapshots plus asynchronous refresh guarantee uninterrupted air-gapped operation. | partly | LIT-484, LIT-498, LIT-525, LIT-104. They can avoid network-dependent metadata startup. They cannot guarantee hosted inference, fresh access or model availability. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Data Source and version history. Primary resolution: LIT-101.",
  "evidence_scope": "Data Source and version history. Primary resolution: LIT-101.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-484 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Carles Andrés. *Raycast Store: Models.dev*. Publisher/platform: www.raycast.com. Raycast Store; initial release 2026-02-05; listed updates 2026-07-07. Retrieved/checked 2026-10-19. Citation IDs: 5.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The extension documents a bundled snapshot, official client refresh and cached model browsing. Its version history reports memory-related fixes. This is a real example of snapshot and refresh use. It does not show that every workflow engine must ship a model table or that offline inference remains available.

### Checks, version and read scope

Data Source and version history. Primary resolution: LIT-101.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-39 | Models.dev separates canonical facts from provider overrides and provides api.json, models.json and catalog.json. | yes | LIT-101. README and live payloads verify endpoints and explicit base_model/canonical_model_id links. |
| GEM-CL-CAP-55 | Bundled snapshots plus asynchronous refresh guarantee uninterrupted air-gapped operation. | partly | LIT-484, LIT-498, LIT-525, LIT-104. They can avoid network-dependent metadata startup. They cannot guarantee hosted inference, fresh access or model availability. |

### Numbers and setup limits

Its version history reports memory-related fixes.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Raycast Store: Models.dev evidence within [[Provider capabilities]]. Its version history reports memory-related fixes.

### Ours vs theirs

It does not show that every workflow engine must ship a model table or that offline inference remains available. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It does not show that every workflow engine must ship a model table or that offline inference remains available.

Related source identities: [[modelsdevndrecords|LIT-101]], [[litellmndloader|LIT-104]], [[gem498-pi-ollama-cloud-packages-pi|LIT-498]], [[gem525-auto-sync-new-models-day-0-launches-litellm|LIT-525]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
