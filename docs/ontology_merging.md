Input for example a snippet like this:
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


OntologyMergeReviewRequest response. Note that each row represents one reviewable source entity from the snippet that contains source (entity + rdf data), suggestion on what to do with it and candidates that are similar to it. Only reviewable entities become rows; that means URI subjects recognized by the merging package that also have a label. Unlabeled or object-only referenced entities may exist in the snippet but do not receive a row.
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
