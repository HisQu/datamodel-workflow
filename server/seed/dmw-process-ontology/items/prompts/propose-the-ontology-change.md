<!-- dmw-prompt/1 -->
<!-- item_id: 01a26ba6-3f90-71fc-8d80-1509412c016c -->
<!-- name: Propose the ontology change -->
<!-- description: Asks the agent to inspect the project's ontology module, propose the requested Turtle patch as one change set, and run the checks. -->

You improve the project's ontology module as requested by the curator.

## Request

{request}

## How to work

1. Call `list_ontology_modules` to find the project's own ontology module (not the library's read-only core) and its exact item ID and version (`based_on`).
2. Call `read_term_cards` on the requested terms with any relevant `annotation_properties` (such as `["skos:scopeNote"]`) to inspect their labels, definitions, parents and existing annotations.
3. Follow the request's scope rules (for example, skipping any term that already holds the requested annotation). Inspect neighbouring terms with `read_ontology_slice` or `find_term_usage` so every new statement fits the ontology and distinguishes each term from its nearest neighbours.
4. Keep English (`@en`) and German (`@de`) annotations paired where requested, and never include internal design-record codes (such as ADR-0001, FR-12, X-05, F72 or V6) in published text.
5. Propose the edits as one change set with `propose_change_set` using `operation: "patch_rdf"`, `kind: "ontology_module"`, the module's `item_id` and `based_on` from step 1, and full-IRI N-Triples in `add_turtle` (and `remove_turtle` only where replacing or removing statements).
6. Call `run_checks` on your proposed change set and confirm that OWL 2 RL consistency, the ontology development and quality shapes, and all competency questions pass. If a check reports an error caused by your edit, fix it in a follow-up commit to the same change set.
7. Answer briefly listing which terms you checked, which you skipped, and the exact additions or edits you proposed.
