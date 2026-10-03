import type { components } from "../../api/schema.generated";

export type OntologyEntity = components["schemas"]["OntologyViewerEntity"];
export type OntologyEntityType = OntologyEntity["type"];
export type LocalizedValue = components["schemas"]["LocalizedOntologyText"];
export type OntologyViewerModel = components["schemas"]["OntologyViewerModel"];
export type OntologyViewerSource = components["schemas"]["OntologyViewerSource"];
// The pure viewer also accepts a canonical graph without historical source labels.
export type OntologyViewModel = Pick<OntologyViewerModel, "entitiesByType"> & {
  source?: Pick<OntologyViewerSource, "branch" | "version" | "warnings">;
};
export type OntologyViewerFile = components["schemas"]["OntologyViewerFile"];
export type OntologyViewerResponse = components["schemas"]["OntologyViewerView"];

// UI choices are local presentation state, not transport payloads.
export type OntologyDisplayMode = "structured" | "raw";
export type OntologyViewerPane = OntologyEntityType | "relations";

export const ONTOLOGY_ENTITY_TYPES: OntologyEntityType[] = [
  "classes",
  "objectProperties",
  "dataProperties",
  "annotationProperties",
];

export const ONTOLOGY_VIEWER_PANES: OntologyViewerPane[] = [
  ...ONTOLOGY_ENTITY_TYPES,
  "relations",
];

export const ONTOLOGY_ROOT_IRIS: Record<OntologyEntityType, string> = {
  classes: "http://www.w3.org/2002/07/owl#Thing",
  objectProperties: "http://www.w3.org/2002/07/owl#topObjectProperty",
  dataProperties: "http://www.w3.org/2002/07/owl#topDataProperty",
  annotationProperties: "urn:datamodel-workflow:ontology-viewer:topAnnotationProperty",
};

export function isOntologyEntityType(value: string | null): value is OntologyEntityType {
  return ONTOLOGY_ENTITY_TYPES.includes(value as OntologyEntityType);
}

export function isOntologyViewerPane(value: string | null): value is OntologyViewerPane {
  return ONTOLOGY_VIEWER_PANES.includes(value as OntologyViewerPane);
}

export function isOntologyDisplayMode(value: string | null): value is OntologyDisplayMode {
  return value === "structured" || value === "raw";
}

export function compactIri(iri: string): string {
  if (iri === ONTOLOGY_ROOT_IRIS.classes) {
    return "owl:Thing";
  }
  if (iri === ONTOLOGY_ROOT_IRIS.objectProperties) {
    return "owl:topObjectProperty";
  }
  if (iri === ONTOLOGY_ROOT_IRIS.dataProperties) {
    return "owl:topDataProperty";
  }
  if (iri === ONTOLOGY_ROOT_IRIS.annotationProperties) {
    return "Annotation Properties";
  }

  const hashIndex = iri.lastIndexOf("#");
  const slashIndex = iri.lastIndexOf("/");
  const separatorIndex = Math.max(hashIndex, slashIndex);
  return separatorIndex >= 0 ? iri.slice(separatorIndex + 1) || iri : iri;
}

export function entityDisplayName(entity?: Pick<OntologyEntity, "iri" | "label"> | null): string {
  if (!entity) {
    return "";
  }
  return entity.label[0]?.value || compactIri(entity.iri);
}
