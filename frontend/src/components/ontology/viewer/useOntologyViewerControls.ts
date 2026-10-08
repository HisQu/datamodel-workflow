import { useCallback } from "react";
import {
  OntologyDisplayMode,
  OntologyEntityType,
  OntologyViewerPane,
  isOntologyDisplayMode,
  isOntologyViewerPane,
} from "./types";

interface ViewerControlParams {
  displayModeFromUrl: string | null;
  entityTypeFromUrl: string | null;
  onViewerParamsChange: (updates: Record<string, string | null | undefined>) => void;
}

export function useOntologyViewerControls({
  displayModeFromUrl,
  entityTypeFromUrl,
  onViewerParamsChange,
}: ViewerControlParams) {
  const onDisplayModeChange = useCallback(
    (mode: OntologyDisplayMode) => onViewerParamsChange({ ontology_display: mode }),
    [onViewerParamsChange]
  );
  const onEntityTypeChange = useCallback(
    (entityType: OntologyViewerPane) => onViewerParamsChange({
      ontology_entity_type: entityType,
      ontology_entity_iri: null,
      ontology_entity_label: null,
      ontology_entity_none: null,
    }),
    [onViewerParamsChange]
  );
  const onSelectEntity = useCallback(
    (iri: string, entityType?: OntologyEntityType) => onViewerParamsChange({
      ...(entityType ? { ontology_entity_type: entityType } : {}),
      ontology_entity_iri: iri,
      ontology_entity_label: null,
      ontology_entity_none: null,
    }),
    [onViewerParamsChange]
  );
  return {
    displayMode: isOntologyDisplayMode(displayModeFromUrl) ? displayModeFromUrl : "structured" as const,
    entityType: isOntologyViewerPane(entityTypeFromUrl) ? entityTypeFromUrl : "classes" as const,
    onDisplayModeChange,
    onEntityTypeChange,
    onSelectEntity,
  };
}
