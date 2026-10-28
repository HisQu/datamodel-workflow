<!-- dmw-skill/1 -->
<!-- item_id: 01a15d32-8da9-7427-9015-c3e747819458 -->
<!-- name: vocabulary-extension -->
<!-- description: Propose new terms in the project's own namespace that extend DMW's process ontology and terms vocabulary, after showing that no existing term fits. -->
<!-- file: references/modelling-conventions.md = artifact role:ontology_conventions -->

# Vocabulary extension

Use this skill when a project needs a term that neither DMW's own terms nor the project's ontology have: a kind of Workflow, step, artifact or role for its own processes, or a property for its own review and provenance. DMW has two of its own: the process ontology `dmwp:` (`https://w3id.org/hisqu/dmw/process#`, process items and their relations) and the terms vocabulary `dmwt:` (`https://w3id.org/hisqu/dmw/terms#`, annotation properties such as `dmwt:noReferenceMatch`). Only DMW's own repository mints IRIs under `https://w3id.org/hisqu/dmw/`. A project extends them in its own namespace, which `references/modelling-conventions.md` names.

## Tools

| Tool | Use it to |
|---|---|
| `search_dmw_vocabulary`, `read_dmw_term` | find `dmwp:` and `dmwt:` terms by label, IRI local name or definition, and read one term with its parents, children and the version read |
| `read_data_type` | read a type as the Thread's pinned closure has it, after the search and before you propose an extension |
| `read_process_graph` | see the `dmwp:` classes and properties in use; pass `about` with an item the new term concerns |
| `search_ontology_terms`, `read_term_cards` | find terms of the project's ontology and pinned modules by label, synonym or IRI |
| `read_ontology_slice` | see a candidate parent's neighbourhood (`depth` 1) |
| `find_term_usage` | see how a candidate parent is used before you specialise it |
| `propose_change_set` | propose the terms as an ontology module, then add commits to fix findings |
| `run_checks` | run the term alignment rules and the project's shapes on the change set |
| `propose_term_candidates` | flag a new term that may duplicate an existing one you saw |
| `search_reference_vocabularies`, `read_reference_concept` | find and read concepts of the project's reference vocabularies, to map a new term to |

## Steps

1. **List the needed terms.** For each: a label, a one-sentence definition, its kind (class, object property, datatype property or annotation property), and what will use it: which items, data, shapes or questions. A term nothing will use is not needed; drop it.
2. **Search, and stop at the first fit.** For each term, look in this order:
   1. DMW's own terms: `search_dmw_vocabulary` for the label, a synonym and the written-out abbreviation, then `read_dmw_term` on the best hits and `read_data_type` on a type you would reuse or extend, to read it as this Thread's pinned closure has it; read the process graph about an item the term concerns to see which `dmwp:` terms it uses;
   2. the project's ontology and its pinned modules: search by the label, a synonym and the written-out abbreviation; read the cards of the best hits and decide by definition, not label;
   3. the reference vocabularies: the term candidates the step gives you, if it gives them, and `search_reference_vocabularies` for the label, a synonym and the written-out abbreviation.
   A term that fits is reused. Write down why each remaining term is new.
3. **Choose a parent.** Each new class is a subclass (`rdfs:subClassOf`) of a class you have read: a `dmwp:` class such as the class of Workflows or steps, or a class of the project. Each new property is a subproperty of one, with a domain and range you have read. Call `find_term_usage` on the parent first.
4. **Choose the module.** Extend the project's existing vocabulary module if its terms already specialise DMW's (search for one first); otherwise create one. Follow the conventions' rules on extending a module or starting a new one.
5. **Write each term:** its IRI in the project's namespace, with the casing the conventions give; `rdfs:label` in the languages the conventions ask for; `skos:definition`; its parent; and what the term alignment rules ask for. `run_checks` reports what is missing; fix it, do not argue with it.
6. **Propose one change set** with the module. Run the checks and fix their findings in commits to the same change set. If a new term may duplicate a term you saw, call `propose_term_candidates` so the curators decide.
7. **When DMW itself should change**, because every project would need the term or a `dmwp:` term is wrong, do not mint it and do not put it in this project. Write a proposal in your answer: the term, its definition, its parent, why projects need it and which. DMW's maintainers decide where it goes.
8. **Answer:** the new terms with IRIs and parents, the terms you reused instead, what you proposed for DMW, and the check findings left for the curator.

## Limits today

- `search_dmw_vocabulary` and `read_dmw_term` read the process ontology and terms vocabulary of the server you talk to, which may be newer than the one a Thread's process graph used. Name the version `read_dmw_term` gives in your answer, and never write a `dmwp:` or `dmwt:` IRI you have not read in a result.
- A process item cannot yet name a type from the project's vocabulary, and process checks do not read the project's modules. A process term proposed now serves the project's data, shapes and questions; say so in your answer.

## Rules

- Never mint an IRI under `https://w3id.org/hisqu/dmw/` in a project.
- Prefer an existing term that fits to a new one; a new term needs a gap the searches showed.
- One concept per term. Never change an existing term's meaning; propose a new term and deprecate the old one.
