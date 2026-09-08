import React, { useMemo } from "react";
import AppButton from "../../ui/AppButton";
import StatusMessage from "../../ui/StatusMessage";
import { classNames } from "../../ui/classNames";
import ResizableSplitPane from "../../ui/ResizableSplitPane";
import OntologyEntityDetails from "./OntologyEntityDetails";
import OntologyHierarchyTree from "./OntologyHierarchyTree";
import OntologyRawPanel from "./OntologyRawPanel";
import {
  ONTOLOGY_ENTITY_TYPES,
  ONTOLOGY_ROOT_IRIS,
  OntologyDisplayMode,
  OntologyEntity,
  OntologyEntityType,
  OntologyViewerModel,
  entityDisplayName,
} from "./types";

interface OntologyViewerProps {
  model: OntologyViewerModel;
  rawTtl?: string;
  rawEditable?: boolean;
  rawValue?: string;
  displayMode: OntologyDisplayMode;
  entityType: OntologyEntityType;
  selectedEntityIri: string | null;
  storageScope: string;
  onRawChange?: (value: string) => void;
  onDisplayModeChange: (mode: OntologyDisplayMode) => void;
  onEntityTypeChange: (entityType: OntologyEntityType) => void;
  onSelectEntity: (iri: string, entityType?: OntologyEntityType) => void;
  t: (key: string, options?: Record<string, unknown>) => string;
}

const ENTITY_TYPE_LABEL_KEYS: Record<OntologyEntityType, string> = {
  classes: "ontologyViewer.entityTypes.classes",
  objectProperties: "ontologyViewer.entityTypes.objectProperties",
  dataProperties: "ontologyViewer.entityTypes.dataProperties",
  annotationProperties: "ontologyViewer.entityTypes.annotationProperties",
};

export default function OntologyViewer({
  model,
  rawTtl,
  rawEditable = false,
  rawValue,
  displayMode,
  entityType,
  selectedEntityIri,
  storageScope,
  onRawChange,
  onDisplayModeChange,
  onEntityTypeChange,
  onSelectEntity,
  t,
}: OntologyViewerProps) {
  const entities = useMemo(
    () => model.entitiesByType[entityType] || [],
    [entityType, model.entitiesByType]
  );
  const activeEntitiesByIri = useMemo(
    () => new Map(entities.map((entity) => [entity.iri, entity])),
    [entities]
  );
  const { entitiesByIri, entityTypeByIri } = useMemo(() => {
    const nextEntitiesByIri = new Map<string, OntologyEntity>();
    const nextEntityTypeByIri = new Map<string, OntologyEntityType>();

    ONTOLOGY_ENTITY_TYPES.forEach((nextEntityType) => {
      model.entitiesByType[nextEntityType].forEach((entity) => {
        if (!nextEntitiesByIri.has(entity.iri)) {
          nextEntitiesByIri.set(entity.iri, entity);
          nextEntityTypeByIri.set(entity.iri, nextEntityType);
        }
      });
    });

    return {
      entitiesByIri: nextEntitiesByIri,
      entityTypeByIri: nextEntityTypeByIri,
    };
  }, [model.entitiesByType]);
  const selectedEntity =
    (selectedEntityIri ? activeEntitiesByIri.get(selectedEntityIri) : null) ||
    activeEntitiesByIri.get(ONTOLOGY_ROOT_IRIS[entityType]) ||
    entities[0] ||
    null;

  const handleSelectRelatedEntity = (iri: string) => {
    const relatedEntityType = entityTypeByIri.get(iri);
    if (!relatedEntityType) {
      return;
    }
    onSelectEntity(iri, relatedEntityType);
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="app-title text-xl font-semibold">{t("ontologyViewer.title")}</h2>
          <p className="app-text-muted mt-1 text-sm">
            {t("ontologyViewer.source", {
              branch: model.source.branch,
              version: model.source.version,
            })}
          </p>
        </div>
        <div className="flex gap-2">
          <AppButton
            type="button"
            variant={displayMode === "structured" ? "primary" : "secondary"}
            size="sm"
            onClick={() => onDisplayModeChange("structured")}
          >
            {t("ontologyViewer.structured")}
          </AppButton>
          <AppButton
            type="button"
            variant={displayMode === "raw" ? "primary" : "secondary"}
            size="sm"
            onClick={() => onDisplayModeChange("raw")}
          >
            {t("ontologyViewer.raw")}
          </AppButton>
        </div>
      </div>

      {model.source.warnings.length > 0 ? (
        <StatusMessage tone="warning" title={t("ontologyViewer.warnings")}>
          <ul className="list-disc pl-5">
            {model.source.warnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        </StatusMessage>
      ) : null}

      {displayMode === "raw" ? (
        <OntologyRawPanel
          rawTtl={rawTtl}
          rawEditable={rawEditable}
          rawValue={rawValue}
          onRawChange={onRawChange}
        />
      ) : (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {ONTOLOGY_ENTITY_TYPES.map((nextEntityType) => (
              <AppButton
                key={nextEntityType}
                type="button"
                variant={entityType === nextEntityType ? "primary" : "secondary"}
                size="sm"
                onClick={() => onEntityTypeChange(nextEntityType)}
              >
                {t(ENTITY_TYPE_LABEL_KEYS[nextEntityType])}
              </AppButton>
            ))}
          </div>

          <ResizableSplitPane
            storageKey={`${storageScope}:structuredSplitWidth`}
            ariaLabel={t("ontologyViewer.resizePanels")}
            defaultLeftWidth={36}
            minLeftWidth={14}
            maxLeftWidth={80}
            minLeftPaneSize="220px"
            leftPaneClassName="app-code-panel max-h-[680px] overflow-auto p-3"
            rightPaneClassName={classNames(
              "max-h-[680px] overflow-auto border-t border-[var(--app-border)] pt-4 lg:border-t-0 lg:pl-4 lg:pr-2 lg:pt-0",
              !selectedEntity && "lg:pl-4"
            )}
            left={
              <OntologyHierarchyTree
                entities={entities}
                entityType={entityType}
                selectedIri={selectedEntity?.iri || null}
                storageKey={`${storageScope}:${entityType}:expanded`}
                onSelect={onSelectEntity}
                t={t}
              />
            }
            right={
              <>
                <OntologyEntityDetails
                  entity={selectedEntity}
                  entitiesByIri={entitiesByIri}
                  entityTypeByIri={entityTypeByIri}
                  onSelectRelatedEntity={handleSelectRelatedEntity}
                  t={t}
                />
                {selectedEntity ? (
                  <p className="app-text-muted mt-6 text-xs">
                    {t("ontologyViewer.selectedHint", {
                      name: entityDisplayName(selectedEntity),
                    })}
                  </p>
                ) : null}
              </>
            }
          />
        </div>
      )}
    </div>
  );
}
