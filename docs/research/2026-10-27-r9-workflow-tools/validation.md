# R9 intake validation ? 2026-10-27

Docs-only editorial and structural validation. No application tests, engine executions,
OWL reasoning, export round-trip experiment or publication was required/performed.
The own-path diff was reviewed with the owner/abstraction lens: the source vocabulary
owns its semantics, and Johannes owns acceptance. This intake only supplies evidence
and recommendations. No code, vocabulary, exporter, SHACL or accepted specification changed.

## Preservation and provenance

The original is byte-for-byte identical to the supplied attachment. SHA-256:
`ade9d956d96d5e4854a67c75b0461fcc83288cc434deb389a3fe6314ad4764cd`.
Git filtered and unfiltered blob hashes agree, so the committed original is not
newline-normalized. Original citations, errors and BibTeX remain unchanged.

Every one of the 54 supplied bibliography rows (S1?S47, P1?P7), plus four named audit
supplements, has its source entry, route attempts, corrected identity, bounded reading
and finding in the citation ledger. S14 and S47 split into two existing records each.
The intake resolves to 60 canonical sources: 46 new and 14 reused. Prior metadata,
claims and reading statuses of reused sources remain unchanged; R9 attributions are
appended. Prior source-note bodies are preserved with R9 pointers appended.

Report-row outcomes are 44 verified identities and 10 corrected, with 17 supported,
36 qualified and one not-verifiable bounded finding. Four supplements add three
supported findings and one not-verifiable current primary body. P2/P5 are abstract-only;
P6 is unread primary text; A2 has no new body access. A rejected unrelated PMC candidate,
HTTP challenges, retired-site redirects and deployment failures are explicit, not counted
as readable source bodies. The incorrect PMC candidate is absent from curated source_urls.

## Catalogue, mapping and indexes

The validation script parses TOML/JSON, checks unique keys/IDs, one metadata record and
one note per source, complete R9 row coverage and unique attributions, and resolves new
Markdown/wiki links. New DOI identities are checked against earlier catalogue entries
and primary-paper component identifiers. Generated index tables contain every catalogue
key once, and retain the existing human-readable area headings and historical appendix.

Current corpus: 911 allocated LIT IDs; highest LIT-1059; 907 canonical catalogue,
metadata and source-note records; 842 verified identities and 65 unresolved/provisional;
833 skimmed and 74 unread, zero read/studied; 191 distinct primary-paper component keys.
Existing separately recorded theses remain unchanged. New IDs: LIT-1014?LIT-1059
and IMP-202?IMP-209. Earlier historical index totals remain labeled as historical.

All 55 local OWL classes and 38 properties from the previous @2 inspection have an R9
change column. Lifecycle values, seven validation shapes and the used external terms
are addressed separately. The common-tool section covers step kinds, typed ports and
cardinality, human tasks/review, versioning/pinning, run provenance and recurring terms.
The R9 comparison dependency is closed, with remaining formal/conformance/owner decisions
explicit. The original vocabulary inspection/hash is not presented as a fresh runtime audit.

## Scope, commit and resource ownership

All intentional edited/new paths are listed in the scratch commit manifest, under
`v2/docs/research/`. The final own-path diff and whitespace check precede the authorized
commit through `bash ../.local/relay2/safe-commit.sh`; no push and no AI attribution.
Docs-only commits need no application test run under v2/AGENTS.md.

Scratch remains owned at
`C:/Users/Johannes/Documents/DMW/.local/lit-r9-2026-10-27/` with OWNER.md and expiry
at successful commit; the orchestrator removes it after the commit as requested.
No servers, containers, worktrees or model sessions were started. No caches were pruned;
zero bytes were reclaimed by this sub-agent. Public fulltexts stay in disposable scratch,
not in the committed library.

Final structural validation passed: 138 new local Markdown links and 99 new wiki links
resolve; all 136 intentional changed/new paths are owned by this intake. TOML/JSON,
source/attribution coverage, prior-field/body preservation, DOI duplicate checks, mapping
coverage, original-byte equality and the own-path whitespace check pass. The full
structural result remains in scratch for the orchestrator.
