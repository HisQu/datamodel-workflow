export function annotationLabelViewerUpdates(
  label: string,
  splitViewOpen: boolean
): Record<string, string | null> {
  return {
    view: "split",
    dialog: null,
    ner_version: null,
    ontology_version: null,
    ontology_display: "structured",
    ...(splitViewOpen
      ? {}
      : {
          ontology_viewer_version: null,
          ontology_file: null,
          ontology_entity_type: "classes",
          ontology_entity_iri: null,
        }),
    ontology_entity_label: label,
    ontology_entity_none: null,
  };
}
