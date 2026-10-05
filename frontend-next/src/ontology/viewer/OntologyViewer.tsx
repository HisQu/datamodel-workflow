import type { InternalLinkEvent } from "../../ui/internalLink";
import React, { useMemo } from "react";
import { ExclamationCircleIcon } from "@heroicons/react/20/solid";
import AppButton from "../../ui/AppButton";
import { classNames } from "../../ui/classNames";
import ResizableSplitPane from "../../ui/ResizableSplitPane";
import OntologyEntityDetails from "./OntologyEntityDetails";
import OntologyHierarchyTree from "./OntologyHierarchyTree";
import OntologyRelationDetails from "./OntologyRelationDetails";
import OntologyRelationTree from "./OntologyRelationTree";
import OntologyRawPanel from "./OntologyRawPanel";
import {
  ONTOLOGY_VIEWER_PANES,
  ONTOLOGY_ROOT_IRIS,
  OntologyDisplayMode,
  OntologyEntityType,
  OntologyViewerPane,
  OntologyViewModel,
  entityDisplayName,
} from "./types";
import {
  buildOntologyEntityIndexes,
  buildOntologyRelations,
  groupRelationsBySource,
  groupRelationsByTarget,
} from "./relationTree";

export interface OntologyViewerProps {
  model: OntologyViewModel;
  rawTtl?: string;
  rawEditable?: boolean;
  rawValue?: string;
  rawPanelHeight?: string | number;
  title?: string;
  sourceLabel?: string;
  warnings?: readonly string[];
  compact?: boolean;
  highlightedEntityIris?: readonly string[] | ReadonlySet<string>;
  highlightedEntityTitle?: string;
  hideDisplayModeControls?: boolean;
  headerActions?: React.ReactNode;
  displayMode: OntologyDisplayMode;
  entityType: OntologyViewerPane;
  selectedEntityIri: string | null;
  storageScope: string;
  onRawChange?: (value: string) => void;
  onDisplayModeChange: (mode: OntologyDisplayMode) => void;
  onEntityTypeChange: (entityType: OntologyViewerPane) => void;
  onSelectEntity: (iri: string, entityType?: OntologyEntityType, event?: InternalLinkEvent) => void;
  t: (key: string, options?: Record<string, unknown>) => string;
}

const ENTITY_TYPE_LABEL_KEYS: Record<OntologyViewerPane, string> = {
  classes: "ontologyViewer.entityTypes.classes",
  objectProperties: "ontologyViewer.entityTypes.objectProperties",
  dataProperties: "ontologyViewer.entityTypes.dataProperties",
  annotationProperties: "ontologyViewer.entityTypes.annotationProperties",
  relations: "ontologyViewer.entityTypes.relations",
};

export default function OntologyViewer({
  model,
  rawTtl,
  rawEditable = false,
  rawValue,
  rawPanelHeight,
  title,
  sourceLabel,
  warnings: graphWarnings,
  compact = false,
  highlightedEntityIris,
  highlightedEntityTitle,
  hideDisplayModeControls = false,
  headerActions,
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
    () => (entityType === "relations" ? [] : model.entitiesByType[entityType] || []),
    [entityType, model.entitiesByType]
  );
  const activeEntitiesByIri = useMemo(
    () => new Map(entities.map((entity) => [entity.iri, entity])),
    [entities]
  );
  const highlightedIris = useMemo(
    () => new Set(highlightedEntityIris ? Array.from(highlightedEntityIris) : []),
    [highlightedEntityIris]
  );
  const { entitiesByIri, entityTypeByIri } = useMemo(
    () => buildOntologyEntityIndexes(model),
    [model]
  );
  const relations = useMemo(
    () => buildOntologyRelations(model, entitiesByIri, entityTypeByIri),
    [entitiesByIri, entityTypeByIri, model]
  );
  const relationsBySource = useMemo(
    () => groupRelationsBySource(relations),
    [relations]
  );
  const relationsByTarget = useMemo(
    () => groupRelationsByTarget(relations),
    [relations]
  );
  const relationRootEntities = useMemo(() => {
    const rootIris = new Set(Object.values(ONTOLOGY_ROOT_IRIS));
    return model.entitiesByType.classes
      .filter((entity) => !rootIris.has(entity.iri))
      .sort((left, right) => {
        const leftCount = relationsBySource.get(left.iri)?.length || 0;
        const rightCount = relationsBySource.get(right.iri)?.length || 0;
        if (leftCount !== rightCount) {
          return rightCount - leftCount;
        }
        return entityDisplayName(left).localeCompare(entityDisplayName(right));
      });
  }, [model.entitiesByType.classes, relationsBySource]);
  const selectedEntity =
    entityType === "relations"
      ? (selectedEntityIri ? entitiesByIri.get(selectedEntityIri) : null) ||
        relationRootEntities[0] ||
        null
      : (selectedEntityIri ? activeEntitiesByIri.get(selectedEntityIri) : null) ||
        activeEntitiesByIri.get(ONTOLOGY_ROOT_IRIS[entityType]) ||
        entities[0] ||
        null;
  const selectedOutgoingRelations =
    entityType === "relations" && selectedEntity
      ? relationsBySource.get(selectedEntity.iri) || []
      : undefined;
  const selectedIncomingRelations =
    entityType === "relations" && selectedEntity
      ? relationsByTarget.get(selectedEntity.iri) || []
      : undefined;

  const handleSelectRelatedEntity = (iri: string, _type: OntologyEntityType, event?: InternalLinkEvent) => {
    const relatedEntityType = entityTypeByIri.get(iri);
    if (!relatedEntityType) {
      return;
    }
    if (event) onSelectEntity(iri, relatedEntityType, event);
    else onSelectEntity(iri, relatedEntityType);
  };
  const resolvedTitle = title || t("ontologyViewer.title");
  const resolvedSourceLabel =
    sourceLabel ||
    (model.source ? t("ontologyViewer.source", {
      branch: model.source.branch,
      version: model.source.version,
    }) : resolvedTitle);
  const warnings = graphWarnings ?? model.source?.warnings ?? [];
  const resolvedRawPanelHeight = rawPanelHeight ?? (compact ? 420 : 560);
  const hasHighlightedEntities = (nextEntityType: OntologyViewerPane): boolean =>
    nextEntityType !== "relations" &&
    model.entitiesByType[nextEntityType].some((entity) =>
      highlightedIris.has(entity.iri)
    );

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2
            className={classNames(
              "app-title font-semibold",
              compact ? "text-base" : "text-xl"
            )}
          >
            {resolvedTitle}
          </h2>
          <p className={classNames("app-text-muted mt-1", compact ? "text-xs" : "text-sm")}>
            {resolvedSourceLabel}
          </p>
        </div>
        <div className="flex flex-wrap items-center justify-end gap-2">
          {!hideDisplayModeControls ? (
            <>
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
            </>
          ) : null}
          {headerActions}
        </div>
      </div>

      {warnings.length > 0 ? (
        <details className="app-status app-status-warning rounded p-3 text-sm">
          <summary className="cursor-pointer font-medium">
            {t("ontologyViewer.warnings")} ({warnings.length})
          </summary>
          <ul className="mt-2 list-disc pl-5">
            {warnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        </details>
      ) : null}

      {displayMode === "raw" ? (
        <OntologyRawPanel
          rawTtl={rawTtl}
          rawEditable={rawEditable}
          rawValue={rawValue}
          onRawChange={onRawChange}
          className={compact ? "min-h-[420px]" : "min-h-[560px]"}
          height={resolvedRawPanelHeight}
        />
      ) : (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {ONTOLOGY_VIEWER_PANES.map((nextEntityType) => (
              <AppButton
                key={nextEntityType}
                type="button"
                variant={entityType === nextEntityType ? "primary" : "secondary"}
                size="sm"
                onClick={() => onEntityTypeChange(nextEntityType)}
              >
                <span>{t(ENTITY_TYPE_LABEL_KEYS[nextEntityType])}</span>
                {hasHighlightedEntities(nextEntityType) ? (
                  <ExclamationCircleIcon
                    className="app-warning-highlight-text h-4 w-4 flex-shrink-0"
                    aria-label={highlightedEntityTitle}
                    title={highlightedEntityTitle}
                  />
                ) : null}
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
            leftPaneClassName={classNames(
              "app-code-panel overflow-auto p-3",
              compact ? "max-h-[520px]" : "max-h-[680px]"
            )}
            rightPaneClassName={classNames(
              "overflow-auto border-t border-[var(--app-border)] pt-4 lg:border-t-0 lg:pl-4 lg:pr-2 lg:pt-0",
              compact ? "max-h-[520px]" : "max-h-[680px]",
              !selectedEntity && "lg:pl-4"
            )}
            left={
              entityType === "relations" ? (
                <OntologyRelationTree
                  rootEntities={relationRootEntities}
                  entitiesByIri={entitiesByIri}
                  relationsBySource={relationsBySource}
                  selectedIri={selectedEntity?.iri || null}
                  highlightedIris={highlightedIris}
                  highlightedTitle={highlightedEntityTitle}
                  storageKey={`${storageScope}:relations:expanded`}
                  onSelect={(iri, event) => event ? onSelectEntity(iri, undefined, event) : onSelectEntity(iri)}
                  t={t}
                />
              ) : (
                <OntologyHierarchyTree
                  entities={entities}
                  entityType={entityType}
                  selectedIri={selectedEntity?.iri || null}
                  highlightedIris={highlightedIris}
                  highlightedTitle={highlightedEntityTitle}
                  storageKey={`${storageScope}:${entityType}:expanded`}
                  onSelect={(iri, event) => event ? onSelectEntity(iri, undefined, event) : onSelectEntity(iri)}
                  t={t}
                />
              )
            }
            right={
              <>
                {entityType === "relations" ? (
                  <OntologyRelationDetails
                    entity={selectedEntity}
                    incomingRelations={selectedIncomingRelations || []}
                    outgoingRelations={selectedOutgoingRelations || []}
                    entitiesByIri={entitiesByIri}
                    entityTypeByIri={entityTypeByIri}
                    onSelectRelatedEntity={handleSelectRelatedEntity}
                    t={t}
                  />
                ) : (
                  <OntologyEntityDetails
                    entity={selectedEntity}
                    entitiesByIri={entitiesByIri}
                    entityTypeByIri={entityTypeByIri}
                    onSelectRelatedEntity={handleSelectRelatedEntity}
                    t={t}
                  />
                )}
              </>
            }
          />
        </div>
      )}
    </div>
  );
}
