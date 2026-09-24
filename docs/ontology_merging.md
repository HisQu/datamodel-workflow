# Ontology Merging Developer Guide

This document describes the application-level merge review flow around the
`ontology_merging` package. It is intended as a developer orientation, not as a
complete package reference.

## Purpose

Ontology generation produces a small ontology snippet for one regest:

- an explanation
- a generated TBox
- a generated ABox
- prompt/debug metadata

The generated TBox is not accepted directly into the target ontology. Instead,
the app compares generated entities with a selected ontology version, asks a
reviewer to decide how each source entity should be handled, then applies those
decisions through the merge package.

The main backend coordination lives in:

- `src/datamodel_workflow/ontology_merge_review.py`
- `src/datamodel_workflow/routes/ontology.py`
- `src/datamodel_workflow/api_models.py`

The main frontend review UI lives in:

- `frontend/src/components/ontology/OntologyReviewDialog.tsx`
- `frontend/src/components/ontology/review/*`
- `frontend/src/types/ontologyMergeReview.ts`

## Review Data Flow

The frontend calls `POST /api/ontology/merge-review` with the generated ontology
record version and the target ontology version. The route resolves the active
ontology branch, loads the generated ontology entry from MongoDB, and loads the
target ontology TTL from GitHub through the selected version tag.

`build_merge_review(...)` then:

1. Parses the generated TBox with RDFLib.
2. Parses and caches the target ontology context.
3. Extracts source and target entities with the merge package.
4. Keeps only reviewable source entities as rows. A reviewable source entity is
   a URI subject recognized by the package that also has a label.
5. Computes candidate matches and a suggested decision.
6. Returns source entity data, candidate entity data, similarity scores, and
   merge-field comparisons for the UI.

Unlabeled entities and object-only references may still matter to conflict
detection later, but they do not receive primary review rows.

## Example Source Snippet

```ttl
@prefix : <http://hisqu.de/rg_ontology/ontology/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

:Hospital a owl:Class ;
    rdfs:label "Hospital"@de ;
    skos:definition "Testdefinition."@de ;
    skos:altLabel "Spital"@de ;
    :stringInRGX "domus hosp."@la .
```

## Merge Review Response Shape

Each `rows[]` item represents one reviewable generated source entity. It
contains the source entity, a suggested operation, and ranked target candidates.

```json
{
  "success": true,
  "data": {
    "regest_id": "10300057",
    "version": "1.0.0",
    "target_ontology_version": "1.0.0",
    "explanation": "The generated ontology introduces information about hospitals.",
    "prompts": {
      "system": "Generate an ontology snippet.",
      "user": "Model the entities found in this regest."
    },
    "tbox": "@prefix : <http://hisqu.de/rg_ontology/ontology/> .\n:Hospital a owl:Class .",
    "abox": "@prefix : <http://hisqu.de/rg_ontology/ontology/> .\n:example a :Hospital .",
    "review_entity_count": 1,
    "broad_snippet_entity_count": 1,
    "rows": [
      {
        "source": {
          "iri": "http://hisqu.de/rg_ontology/ontology/Hospital",
          "label": "Hospital",
          "entity_type": "class",
          "labels": ["Hospital"],
          "alt_labels": ["Spital"],
          "definitions": ["Testdefinition."],
          "superclasses": [],
          "subproperties": [],
          "domains": [],
          "ranges": [],
          "merge_fields": [
            {
              "predicate_iri": "http://www.w3.org/2004/02/skos/core#definition",
              "predicate_label": "definition",
              "action": "add",
              "configured": false,
              "source_value_count": 1
            }
          ],
          "triples": [
            {
              "subject": {
                "kind": "iri",
                "value": "http://hisqu.de/rg_ontology/ontology/Hospital"
              },
              "predicate": {
                "kind": "iri",
                "value": "http://www.w3.org/2004/02/skos/core#definition"
              },
              "object": {
                "kind": "literal",
                "value": "Testdefinition.",
                "language": "de",
                "datatype_iri": null
              }
            }
          ],
          "turtle": ":Hospital skos:definition \"Testdefinition.\"@de ."
        },
        "suggestion": {
          "operation": "merge",
          "target_iri": "http://hisqu.de/rg_ontology/ontology/Hospital",
          "confidence": {
            "total": 1.0,
            "lexical": 1.0,
            "synonym": 0.0,
            "structural": null,
            "explanation": "Best label match: Hospital ~ Hospital"
          },
          "rationale": "Best candidate is above the merge threshold."
        },
        "candidates": [
          {
            "entity": {
              "iri": "http://hisqu.de/rg_ontology/ontology/Hospital",
              "label": "Hospital",
              "entity_type": "class",
              "labels": ["Hospital"],
              "alt_labels": ["Spital"],
              "definitions": ["Existing definition."],
              "superclasses": [
                "http://hisqu.de/rg_ontology/ontology/Kirchliche_Institution"
              ],
              "subproperties": [],
              "domains": [],
              "ranges": [],
              "merge_fields": [],
              "triples": [
                {
                  "subject": {
                    "kind": "iri",
                    "value": "http://hisqu.de/rg_ontology/ontology/Hospital"
                  },
                  "predicate": {
                    "kind": "iri",
                    "value": "http://www.w3.org/2004/02/skos/core#definition"
                  },
                  "object": {
                    "kind": "literal",
                    "value": "Existing definition.",
                    "language": "de",
                    "datatype_iri": null
                  }
                }
              ],
              "turtle": ":Hospital skos:definition \"Existing definition.\"@de ."
            },
            "confidence": {
              "total": 1.0,
              "lexical": 1.0,
              "synonym": 0.0,
              "structural": null,
              "explanation": "Best label match: Hospital ~ Hospital"
            },
            "same_fields": [
              "http://www.w3.org/2000/01/rdf-schema#label",
              "http://www.w3.org/2004/02/skos/core#altLabel"
            ],
            "different_fields": [
              "http://www.w3.org/2004/02/skos/core#definition"
            ]
          }
        ]
      }
    ]
  }
}
```

## Decisions and Patch Plans

The UI sends one primary decision per review row to
`POST /api/ontology/merge-prepare`:

- `add`: add the generated TBox entity to the target ontology.
- `merge`: map the generated entity to an existing target IRI.
- `reject`: discard the generated TBox entity.

Merge decisions may also include field-level choices for predicates where source
and target values differ. The backend normalizes and validates these decisions in
`parse_and_validate_decisions(...)`, then calls `evaluate_workflow(...)` from the
merge package.

The package returns a workflow result containing:

- a `PatchPlan`
- conflict information
- an edited source snippet graph

If conflicts are blocking, the backend returns `status: "conflicts"` and does
not persist changes. If the patch can be applied, `apply_patch(...)` produces the
merged target ontology graph and edited snippet graphs. Final persistence happens
later in `POST /api/ontology/merge-publish`, after the user chooses the bumped
ontology version and the Git upload succeeds.

## Generated ABox Adaptation

After a conflict-free TBox patch, the app also adapts the generated ABox using
the same `PatchPlan`.

The package function `transform_abox(...)` is used for this step:

- merged TBox IRIs are rewritten in ABox subjects, predicates, and objects
- ABox individuals typed as rejected TBox entities are dropped
- triples directly referencing rejected TBox entities are dropped
- unknown TBox references are left unchanged

The adapted ABox is persisted back to the generated ontology entry together with
the edited generated TBox. Empty ABoxes are allowed and skip transformation.
Non-empty invalid Turtle is rejected with the RDFLib parser error so reviewers
can fix the ABox in the review dialog before applying the merge.

## Debug and Publishing Artifacts

Merge apply currently writes package-compatible decision JSON and a merged
ontology TTL artifact into `debug_output/`. The response includes paths to these
artifacts for inspection.

Publishing to GitHub is handled outside the merge helper by the ontology route
that already knows how to:

- process raw TTL into the processed ontology form
- write raw and processed TTL files
- regenerate annotation guidelines
- update `VERSION` and `CHANGELOG.md`
- create the scoped Git tag
- update the branch registry latest version

Keeping merge evaluation separate from Git publishing makes local debugging
easier and keeps the merge helper focused on RDF decisions.

## Validation Notes

All edited TBox and ABox content is parsed with RDFLib before persistence.
Parser messages are intentionally surfaced to the frontend because they are the
most useful feedback for missing dots, unterminated literals, and malformed
prefixes.

Focused contract tests for this area live in:

- `tests/github/test_merge_review_contract.py`
