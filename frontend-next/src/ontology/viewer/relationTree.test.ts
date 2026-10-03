import { expect, test } from "vitest";
import {
  buildOntologyEntityIndexes,
  buildOntologyRelations,
  groupRelationsBySource,
  groupRelationsByTarget,
  relationTargetsForSource,
} from "./relationTree";
import { OntologyViewerModel } from "./types";

const emptySource = {
  branch: "main",
  version: "v1.0.0",
  ttlSha256: "hash",
  classification: "explicit_normalized" as const,
  warnings: [],
};

function entity(iri: string, type: keyof OntologyViewerModel["entitiesByType"], extra = {}) {
  return {
    iri,
    type,
    label: [{ value: iri.split("/").pop() || iri }],
    definition: [],
    parents: [],
    children: [],
    domain: [],
    range: [],
    ...extra,
  };
}

test("buildOntologyRelations projects explicit object and data property domains and ranges", () => {
  const model: OntologyViewerModel = {
    source: emptySource,
    entitiesByType: {
      classes: [
        entity("http://example.org/A", "classes"),
        entity("http://example.org/B", "classes"),
        entity("http://example.org/C", "classes"),
      ],
      objectProperties: [
        entity("http://example.org/relatedTo", "objectProperties", {
          domain: ["http://example.org/A", "http://example.org/B"],
          range: ["http://example.org/C", "http://example.org/A"],
        }),
        entity("http://example.org/noRange", "objectProperties", {
          domain: ["http://example.org/A"],
        }),
        entity("http://example.org/targetsProperty", "objectProperties", {
          domain: ["http://example.org/A"],
          range: ["http://example.org/relatedTo"],
        }),
      ],
      dataProperties: [
        entity("http://example.org/name", "dataProperties", {
          domain: ["http://example.org/A"],
          range: ["http://www.w3.org/2001/XMLSchema#string"],
        }),
      ],
      annotationProperties: [
        entity("http://example.org/editorialNote", "annotationProperties", {
          domain: ["http://example.org/A"],
          range: ["http://www.w3.org/2000/01/rdf-schema#Literal"],
        }),
      ],
    },
  };

  const { entitiesByIri, entityTypeByIri } = buildOntologyEntityIndexes(model);
  const relations = buildOntologyRelations(model, entitiesByIri, entityTypeByIri);

  expect(relations).toEqual(
    expect.arrayContaining([
      {
        sourceIri: "http://example.org/A",
        propertyIri: "http://example.org/relatedTo",
        propertyType: "objectProperties",
        targetIri: "http://example.org/C",
      },
      {
        sourceIri: "http://example.org/A",
        propertyIri: "http://example.org/relatedTo",
        propertyType: "objectProperties",
        targetIri: "http://example.org/A",
      },
      {
        sourceIri: "http://example.org/B",
        propertyIri: "http://example.org/relatedTo",
        propertyType: "objectProperties",
        targetIri: "http://example.org/C",
      },
    ])
  );
  expect(relations).toHaveLength(4);

  const relationsBySource = groupRelationsBySource(relations);
  expect(relationTargetsForSource(relationsBySource.get("http://example.org/A") || [])).toEqual([
    "http://example.org/A",
    "http://example.org/C",
  ]);

  const relationsByTarget = groupRelationsByTarget(relations);
  expect(
    (relationsByTarget.get("http://example.org/C") || []).map((relation) => relation.sourceIri)
  ).toEqual(["http://example.org/A", "http://example.org/B"]);
});
