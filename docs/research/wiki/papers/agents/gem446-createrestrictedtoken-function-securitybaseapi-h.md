---
key: "gem446-createrestrictedtoken-function-securitybaseapi-h"
aliases: ["LIT-446"]
lit_ids: ["LIT-446"]
status: "skimmed"
read: "Flags, Remarks and Warning. Public article body was readable despite the page’s generic authorization banner."
evidence_scope: "Flags, Remarks and Warning. Public article body was readable despite the page’s generic authorization banner.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["agents"]
---
<!-- meta -->
# CreateRestrictedToken function (securitybaseapi.h)

**Microsoft** | Microsoft Learn, updated 13 October 2021 | 2021

**Full citation:** Microsoft. *CreateRestrictedToken function (securitybaseapi.h)*. Microsoft Learn, updated 13 October 2021; retrieved 2026-10-19. **Identity: verified. Source support: yes. Checked: 2026-10-19.** [Working evidence URL](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-createrestrictedtoken).

No local open-access PDF recorded; this may be a document or software source. | https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-createrestrictedtoken

Key: `gem446-createrestrictedtoken-function-securitybaseapi-h` | Area: `agents` | Type: `document`

LIT IDs: LIT-446

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2021-10-13",
  "identity_verified": true,
  "summary": "The API defines restricted tokens, WRITE_RESTRICTED, privilege removal and dual access checks. It also warns about the default desktop. Merely adding restricting SIDs is not the same as selecting write-only restriction; the flag matters.",
  "claims": "- **GEM-CL-SKILL-48 — yes.** *Section 2: write-restricted token access checks and Job Objects can limit writes and resources; private desktops reduce messaging exposure.* LIT-446 and LIT-081 support these distinct controls. WRITE_RESTRICTED must actually be selected.",
  "support": "yes",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Flags, Remarks and Warning. Public article body was readable despite the page’s generic authorization banner.",
  "evidence_scope": "Flags, Remarks and Warning. Public article body was readable despite the page’s generic authorization banner.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-446 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Microsoft. *CreateRestrictedToken function (securitybaseapi.h)*. Microsoft Learn, updated 13 October 2021; retrieved 2026-10-19. **Identity: verified. Source support: yes. Checked: 2026-10-19.** [Working evidence URL](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-createrestrictedtoken).

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

The API defines restricted tokens, WRITE_RESTRICTED, privilege removal and dual access checks. It also warns about the default desktop. Merely adding restricting SIDs is not the same as selecting write-only restriction; the flag matters.

### Checks, version and read scope

Flags, Remarks and Warning. Public article body was readable despite the page’s generic authorization banner.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-48 — yes.** *Section 2: write-restricted token access checks and Job Objects can limit writes and resources; private desktops reduce messaging exposure.* LIT-446 and LIT-081 support these distinct controls. WRITE_RESTRICTED must actually be selected.

### Numbers and setup limits

The API defines restricted tokens, WRITE_RESTRICTED, privilege removal and dual access checks.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for CreateRestrictedToken function (securitybaseapi.h) evidence within [[Skills MCP and sandboxing]]. The API defines restricted tokens, WRITE_RESTRICTED, privilege removal and dual access checks.

### Ours vs theirs

Merely adding restricting SIDs is not the same as selecting write-only restriction; the flag matters. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Merely adding restricting SIDs is not the same as selecting write-only restriction; the flag matters.

Related source identities: [[microsoftndjobs|LIT-081]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
