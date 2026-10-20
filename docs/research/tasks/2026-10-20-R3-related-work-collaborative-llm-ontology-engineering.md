# R3 · Related work for collaborative, LLM-assisted, corpus-driven ontology and data-model engineering

Status: handed to Johannes to run (2026-10-20). The results go to `docs/research/`, with their sources added to `papers.toml`. They are used to check the paper-topic suggestions for novelty before any claim is made.

```text
Research task: What is the state of the art (to late 2026) in tools and methods for building ontologies or data models from corpora of similar text documents, with language models, by teams of domain experts and ontology engineers? Map what exists so that a new contribution can be positioned honestly.

Background (neutral): Ontology engineering methods range from top-down approaches such as eXtreme Design (competency questions and ontology design patterns first) to bottom-up approaches that start from annotated source documents. Language models are now used in several steps (term extraction, annotation, competency-question drafting, modelling, validation). The aim is to map existing methods, tools and evaluations, including what has been tried and failed, without assuming that any particular combination is new.

Questions:
1. Methods: Which methodologies combine corpus annotation with ontology or data-model development (bottom-up, data-driven, or hybrid with competency questions)? How do they compare with eXtreme Design, NeOn, METHONTOLOGY and similar methods, and what evaluations exist comparing them?
2. LLM-assisted ontology engineering: Which tools and studies use language models for annotation, competency questions, modelling, alignment or validation (SHACL, OWL reasoning)? What evaluation designs do they use (gold standards, expert review, competency-question answering), and what do they report?
3. Collaboration and review: Which tools support collaborative ontology development with versioning, branching, review or approval (for example WebProtégé, VoCol, OntoMaven, Git-based workflows, ROBOT-based pipelines)? Do any treat the development process itself (prompts, steps, workflows, tools) as versioned, reviewed artifacts?
4. Provenance and reproducibility: How do existing systems record provenance of LLM-assisted modelling or extraction (PROV-O, RO-Crate, Workflow Run RO-Crate, nanopublications)? What is known about reproducing LLM-assisted results across model versions?
5. Corpus-agnostic pipelines: Which systems apply the same modelling or extraction workflow across corpora of different domains and languages (for example historical registers, financial reports, legal texts)? What transfer results exist?
6. Local-first and bring-your-own-model setups: Are there research tools in which each collaborator uses their own model subscription or API key, with recorded model capabilities, cost and provenance? What is reported about cost, privacy or reproducibility trade-offs?
7. Learning from the team's own process: Is there work on improving modelling or annotation procedures (prompts, guidelines, skills) from recorded collaborative sessions, with human approval? How is it evaluated?
8. Digital humanities and FAIR: Which of the above have been applied in digital humanities or historical research (e.g. registers, prosopography, FactGrid, ResearchSpace), and with what FAIR and publication outcomes?

Method and output:
- Write the whole report in English.
- Prefer peer-reviewed work (ISWC, ESWC, K-CAP, EKAW, SEMANTiCS, Semantic Web journal, JWS, DH venues such as DH conference, DHQ, JOCCH). Include preprints and tools, labelled as such.
- For every source give: authors, title, venue, year, DOI or arXiv ID, URL and access date. Number sources [P1], [P2], ….
- Attach a source number to every factual claim and say whether it is the source's measured result, its interpretation, or your inference.
- Report contradicting findings, null results and gaps explicitly. Do not assume that a combination is novel; say where something similar exists.
- Deliver: a structured review by question; a table of tools and methods (approach, LLM use, collaboration/review, provenance, evaluation, domain); a list of open gaps with the evidence for each; and the full bibliography, also as BibTeX.
```
