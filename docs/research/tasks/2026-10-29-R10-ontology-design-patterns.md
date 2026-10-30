# R10 · Ontology design patterns in collaborative, CQ-driven ontology engineering with LLM assistants

Status: handed to Johannes to run, 2026-10-29 (about 23:10). Result received 2026-10-29 (about 23:45), truncated;
stored in `docs/research/2026-10-29-r10-ontology-design-patterns/`.

Written by the DMW v2 orchestrator when Johannes asked for ideas on ontology design patterns in DMW (his words:
`docs/sources/johannes-intent-2026-10-26.md`, 29 Oct "Give me an update … Let me know of any good ideas for including
Ontology Design Patterns in the DMW"). It feeds the ontology-patterns design (`.local/ux-review/ontology-patterns/`)
and, through it, package PK-6.

```text
Research question: How are ontology design patterns (content ODPs) used today in collaborative, competency-question-driven ontology engineering, especially with LLM-based assistants, and which pattern catalogues are maintained and usable?

Context: a web platform where domain experts (historians) and ontology engineers build OWL ontologies together from a corpus of similar historical documents (late-medieval papal registers: persons, offices, benefices, petitions, places, uncertain dates). Changes are proposed as reviewable change sets, checked by OWL 2 RL reasoning and SHACL shapes, and AI agents propose modelling steps from competency questions.

Please cover:
1. Methods that combine competency questions with pattern reuse (eXtreme Design, MOMo/modular ontology modelling, others) and evidence of their use in practice since 2020.
2. Maintained pattern catalogues or libraries (ODP portal, MODL, others): availability, licence, formats, and whether they ship competency questions and SHACL shapes.
3. Patterns specific to historical or prosopographical data: roles over time, attributed or uncertain assertions, uncertain dates, name variants, changing places (CIDOC CRM, FRBRoo/LRMoo, factoid model, others).
4. Studies of LLMs selecting, matching or specializing ODPs from competency questions: methods, measured quality, failure modes.
5. Annotation vocabularies for recording pattern use (OPLa or others) and tool support outside Java/Protégé.

Requirements: name each source (authors, year, venue or URL) and map each claim to its source. Separate peer-reviewed results from blog posts or tool documentation. Say where evidence is thin or conflicting.
```

Note: this task was written in the chat before the research-task skill's full template was applied (no explicit
English-language line, no `[S…]`/`[P…]` numbering requirement). The result arrived in English with tool-internal citation
markers instead of numbered sources, so the citation audit has to resolve each named source itself.
