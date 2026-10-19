---
key: r1-mcp-skills-stable
aliases: ["LIT-645"]
status: skimmed
read: []
relevance: useful
dmw: []
lit_ids: ["LIT-645"]
tags: [agent-skills-process-learning]
---
<!-- meta -->
# Skills — io.modelcontextprotocol/skills Extension

**Model Context Protocol Skills Working Group / ext-skills contributors** | GitHub: modelcontextprotocol/ext-skills | year not recorded

**Full citation:** Model Context Protocol Skills Working Group / ext-skills contributors; Skills — io.modelcontextprotocol/skills Extension; GitHub: modelcontextprotocol/ext-skills; Year not recorded; https://github.com/modelcontextprotocol/ext-skills/blob/main/specification/stable/skills.mdx

No local open-access PDF recorded; this may be a document or software source. | https://github.com/modelcontextprotocol/ext-skills/blob/main/specification/stable/skills.mdx | https://raw.githubusercontent.com/modelcontextprotocol/ext-skills/main/specification/stable/skills.mdx

Key: `r1-mcp-skills-stable` | Area: `agent-skills-process-learning` | Type: `document`

LIT IDs: LIT-645

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "status": "skimmed",
  "read": {
    "status": "skimmed",
    "sections": "Protocol Revision; Skill Entries / Resources; Listing Skills; Getting a Skill; Reading Skill Content; Integrity and Verification; Security Considerations",
    "checked_version": "undated",
    "fulltext_scope": "Selected primary sections only; not a cover-to-cover read."
  },
  "evidence_scope": "Exact imported audit scope below; no new primary reading by integration.",
  "summary": "See separate report attributions for audited findings and limits.",
  "claims": [
    {
      "id": "C-R1-008",
      "outcome": "qualified",
      "primary_section": "Protocol Revision; Skill Entries / Resources; Listing Skills; Getting a Skill; Reading Skill Content; Integrity and Verification; Security Considerations",
      "primary_passage_or_finding": "The stable-path text defines skills/list, skills/get, resources/read and optional resources/directory/read. Static entries bind URI/digest sets and verify size/hash; changed sets revoke persisted approval. Dynamic resources cannot be content-bound. Inspection/read is not activation: loading gates are MAY, while host-side execution requires explicit per-skill approval. Digests are unsigned and do not authenticate publishers; hosts need not poll continuously.",
      "evidence_kind": "specification",
      "report_passage_ids": [
        "R1-P051",
        "R1-P052",
        "R1-P053",
        "R1-P054",
        "R1-P055",
        "R1-P056",
        "R1-P057",
        "R1-P081",
        "R1-P093",
        "R1-P118"
      ],
      "claim_limit": "Documented behavior is not independently executed behavior; non-discovery is limited to named sections."
    }
  ],
  "verification": {
    "bibliography_outcome": "verified",
    "identity": "verified",
    "access": "public primary text retrieved",
    "correction": null,
    "revision_note": "Stable skills.mdx main-path capture; related LIT-087 is a SEP/overview cluster and is not silently merged with this exact source."
  }
}
```
<!-- /meta -->

## Read record

Imported audit scope (not new reading):

```json
{
  "status": "skimmed",
  "sections": "Protocol Revision; Skill Entries / Resources; Listing Skills; Getting a Skill; Reading Skill Content; Integrity and Verification; Security Considerations",
  "checked_version": "undated",
  "fulltext_scope": "Selected primary sections only; not a cover-to-cover read."
}
```

## Claims and primary-source checks


## Numbers and setup


## Techniques


## For DMW


## DMW compared with this source


## Open questions


## Report provenance

- [2026-10-20-r1-r2/r1-sources.json row 8](../../../2026-10-20-r1-r2/r1-sources.json) · [authored audit](../../../literature/r1-agent-instruction-packaging-audit.md); source citations ["S8"]; report citations ["S8"].
