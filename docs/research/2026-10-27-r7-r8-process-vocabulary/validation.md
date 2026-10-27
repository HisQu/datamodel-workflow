# Intake validation — 2026-10-27

Docs-only editorial and structural validation passed. No application test suite was run.
The research-task §4 intake, source catalogue, English synthesis and mapping proposal
are complete; no vocabulary, code, specification or R9 task was edited. No push.

## Preservation and ownership

- Both original reports match their supplied attachments byte for byte. Git's filtered
  and unfiltered blob hashes also match, so Git does not normalize their bytes.
- R8 SHA-256: `e49945e08385adde8d660bb4f91753827ad69727d7a6db417b41c5cc3bd76b6e`.
- R7 SHA-256: `820934f85b03e1d710085dffa6c21ce0aa71892ae596a4fa67c81271a4547392`.
- Local @2 vocabulary SHA-256 remains
  `0d5247a8739a5218a7d10220aa8aa3b7d1a29f0f0a1db672e816614d3ef8af2d`.
- Existing corpus files outside the explicit intake-owned paths retain their initial
  hashes. The three reused metadata records retain every original field, including
  claims, support and reading status; separate report attributions are appended.
- Existing source-note bodies are retained with an intake pointer appended. Only new
  source headers were regenerated. The area index preserves its hand-written historical
  intake suffix and existing human-readable area heading.

## Catalogue and coverage

- TOML and JSON parse. Keys and allocated LIT IDs are unique. Every catalogue record
  has one matching metadata record and one source note. LIT aliases and area entries resolve.
- 68 bibliography rows plus nine audit supplements map to 75 canonical sources:
  72 new records, LIT-942–LIT-1013, and reused LIT-019/LIT-708/LIT-710.
- The two P-Plan routes have identical readable text, SHA-256
  `74fde320c8a798ec6fab89ffce2a2554dd78a1d39506a5a0c775d94a2a2e0204`:
  release 2013-09-17, revision 1.1. They share corrected LIT-963; the reports' different
  date/version assumptions do not create a second identified snapshot.
- R7 source entries preserve the complete original BibTeX records, including errors.
  R8 source entries preserve the bibliography text; both unchanged originals retain
  the complete BibTeX and opaque citation markers.
- Current totals: 865 IDs, 861 catalogue/metadata/source-note records, 796 verified
  identities and 65 unresolved/provisional, 788 skimmed and 73 unread, zero read/studied,
  185 distinct scholarly component keys. Two separate theses are unchanged.
- No newly added DOI duplicates an existing catalogue DOI identity. No duplicate
  Workflow Run Crate paper/component is created from the malformed R7 citation.
- Every one of the 55 local OWL classes and 38 properties has exactly one primary
  mapping row. All five lifecycle individuals and seven SHACL NodeShapes are included
  separately. Reserved and abstract declarations are included. The 21 external
  PROV/P-Plan/wfdesc/schema terms occurring in the graph are addressed separately.
- All 77 source rows have a canonical LIT trace and one matching metadata attribution.
  Identity, HTTP/body access, reading and claim support remain distinct. Crossref
  metadata outcomes, including 429 responses, are explicitly separate from body reading.
- Audit bibliography outcomes: identity/metadata 49 verified, 16 corrected, three
  unresolved; bounded claim findings 24 supported, 34 qualified, five contradicted,
  five not verifiable. The nine supplements have eight qualified findings and one
  not-verifiable primary route. These are row counts, not every atomic report claim.

## Editorial checks and limits

Reviewed the own-path diff with the owner/abstraction lens: DMW's source vocabulary
owns the model; this intake proposes changes and does not decide them. Johannes owns
acceptance; R9 owns the missing engine/profile comparison. Style versus meaning,
definitions versus executions, and type descriptors versus data values are explicit.
New local Markdown file links resolve, audit placeholders are resolved, and
`git diff --check -- docs/research` passes. Prior historical index scopes remain labeled.

No OWL consistency reasoning, export interoperability experiment, engine execution,
adoption study or release publication was performed. Identity/abstract skims and blocked
bodies remain bounded in the audit. The optional upper bridges are proposals, not checked
equivalences. The reports' private-repository access failure is not a DMW quality result.

Public-source scratch is owned by this intake under
`.local/lit-r7-r8-2026-10-27/`, outside the repository, and expires at successful commit.
No servers, containers, package caches or model sessions were started for this task.

## Post-commit status

The intake was committed as `157e1c496c0a10add846f98be86a5d6c4767153d` through
`../.local/relay2/safe-commit.sh`. All 168 paths are under `docs/research/`; committed
report bytes match the supplied attachments. No AI attribution appears in the commit
message, and nothing was pushed.

Automatic approval review rejected removal of the owned scratch directory as
**blocked by policy**, before execution. A read-only size check finds **17,869,321
bytes** remaining; **zero space was reclaimed**. The expired directory remains at
`C:\Users\Johannes\Documents\DMW\.local\lit-r7-r8-2026-10-27`.
No alternative deletion route was attempted. This follow-up records the outcome only.
