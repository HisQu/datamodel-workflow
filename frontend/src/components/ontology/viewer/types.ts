export type OntologyEntityType =
  | "classes"
  | "objectProperties"
  | "dataProperties"
  | "annotationProperties";

export type OntologyDisplayMode = "structured" | "raw";

export type OntologyViewerPane = OntologyEntityType | "relations";

export interface LocalizedValue {
  value: string;
  language?: string;
}

export interface OntologyEntity {
  iri: string;
  type: OntologyEntityType;
  label: LocalizedValue[];
  definition: LocalizedValue[];
  parents: string[];
  children: string[];
  domain: string[];
  range: string[];
}

export interface OntologyViewerSource {
  branch: string;
  version: string;
  ttlSha256: string;
  classification: "explicit_normalized" | "inferred" | "failed";
  warnings: string[];
}

export interface OntologyViewerModel {
  source: OntologyViewerSource;
  entitiesByType: Record<OntologyEntityType, OntologyEntity[]>;
}

export interface OntologyViewerFile {
  id: string;
  label: string;
  filename: string;
  raw_path?: string | null;
  processed_path?: string | null;
  raw_ttl: string;
  processed_ttl_sha256?: string;
  blob_sha?: string;
  commit_sha?: string | null;
  model: OntologyViewerModel;
}

export interface OntologyViewerResponse {
  success?: boolean;
  version?: string;
  files?: OntologyViewerFile[];
  ontology_ref?: unknown;
  error?: string;
  message?: string;
}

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

  // prefer german label if available, otherwise use first non-empty label
  const germanLabel = entity.label.find(
    (label) => label.value.trim() && /^de(?:-|$)/i.test(label.language || "")
  );
  return (
    germanLabel?.value ||
    entity.label.find((label) => label.value.trim())?.value ||
    compactIri(entity.iri)
  );
}
