# R5 · Write-back from interactive editing layers into a provenance-first source of truth

Status: handed to Johannes to run, 2026-10-20.

Feeds: Q-116 (the unit of the backward direction), Q-121 (what an edit in ResearchSpace may
change), MVP 3 milestone M3-7, knowledge-data.md K-8 and ADR-0014.

```text
Research task: How do knowledge-graph and research-data systems let users edit data in an interactive viewing and editing layer while one system remains the provenance-recording source of truth, so that each edit becomes an attributable, reviewable change rather than an untracked overwrite?

Background (neutral): A research platform holds the authoritative version of curated RDF data and its ontology. Every change in it is a versioned, reviewed proposal with recorded provenance (who, which process, which evidence, when). The data is published to separate systems where historians browse and correct it: a knowledge-graph application with semantic forms (it writes edits into a shared named graph and deletes old values in place), a SPARQL store, and later Wikibase-style public graphs. The question is how such editing layers should feed corrections back so they enter the source of truth through its normal process, with provenance and review.

Questions:
1. Which integration patterns are documented for editing layers over an authoritative graph: (a) the shared triple store as the integration point with later diffing; (b) change requests or patches (RDF Patch, RDF Delta, SPARQL Update logs, Linked Data Patch) sent to the source of truth; (c) edit records modelled as data (for example nanopublications, W3C PROV, CIDOC CRM and CRMinf argumentation or "assertion" models, Web Annotation); (d) editing inside the authoritative system with the other application only displaying? What are the reported strengths and failure modes of each?
2. How do established systems record and review user edits: Wikidata/Wikibase (revisions, edit groups, EntitySchemas, property constraints), OpenRefine (reconciliation and edit batches), ResearchSpace/metaphactory (forms, named graphs, assertions and argumentation), Semantic MediaWiki, VIVO, FactGrid, Europeana or other cultural-heritage aggregators? Include others of comparable weight.
3. How do versioned RDF stores and Git-like approaches for knowledge graphs (for example Quit Store, OSTRICH, TerminusDB, R43ples, Oxigraph/Jena-based versioning, RDF Delta) support attributable, reviewable changes, and what is known about their maturity and performance?
4. How is the identity of the editor and the context of an edit (which view, which form, which evidence or source) captured so that a curator can review it later? Which vocabularies are used (PROV-O, PAV, the Activity Streams vocabulary, nanopublication provenance, CRMinf)?
5. How are conflicts handled when the authoritative data changes while an edit made in the editing layer is pending (for example a re-publication overwriting a correction, concurrent edits, deletions of statements that the source of truth still holds)? Which systems guard against overwriting unreviewed external edits?
6. Which kinds of edits do such systems allow in the editing layer versus routing to the authoritative system's own modelling process (instance-data corrections versus schema or ontology changes)? What governance rules do projects report?
7. What do peer-reviewed studies and project reports (digital humanities, research data infrastructures, Linked Open Data in cultural heritage) say about the effectiveness, usability and error rates of these patterns? Report null results and abandoned approaches.

Method and output:
- Write the whole report in English.
- Use primary sources (specifications, official documentation, repositories, peer-reviewed papers, project reports). Mark secondary sources as such.
- For every source give: authors or organisation, title, venue or site, date, DOI or URL, access date. Number sources [S1] for practice and [P1] for papers.
- Attach a source number to every factual claim and say what kind of evidence it is (documentation, specification, peer-reviewed, preprint, practitioner report).
- Report contradicting evidence, null results and unknowns explicitly. Do not fill gaps with assumptions.
- Deliver: a comparison table of the patterns (question 1) and of the systems (questions 2 and 3), a short narrative per question, open problems, and the full bibliography, also as BibTeX.
```
