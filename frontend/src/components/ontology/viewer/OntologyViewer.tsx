import React, { useEffect, useMemo, useRef, useState } from "react";
import AppButton from "../../ui/AppButton";
import StatusMessage from "../../ui/StatusMessage";
import { classNames } from "../../ui/classNames";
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

const DEFAULT_HIERARCHY_PANE_WIDTH = 36;
const MIN_HIERARCHY_PANE_WIDTH = 14;
const MAX_HIERARCHY_PANE_WIDTH = 80;

function clampPaneWidth(value: number) {
  return Math.min(MAX_HIERARCHY_PANE_WIDTH, Math.max(MIN_HIERARCHY_PANE_WIDTH, value));
}

function readStoredPaneWidth(storageKey: string) {
  try {
    const value = window.localStorage.getItem(storageKey);
    const parsed = value ? Number(value) : NaN;
    return Number.isFinite(parsed) ? clampPaneWidth(parsed) : DEFAULT_HIERARCHY_PANE_WIDTH;
  } catch {
    return DEFAULT_HIERARCHY_PANE_WIDTH;
  }
}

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
  const splitStorageKey = `${storageScope}:structuredSplitWidth`;
  const splitContainerRef = useRef<HTMLDivElement>(null);
  const [hierarchyPaneWidth, setHierarchyPaneWidth] = useState(() =>
    readStoredPaneWidth(splitStorageKey)
  );
  const [isResizing, setIsResizing] = useState(false);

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

  useEffect(() => {
    setHierarchyPaneWidth(readStoredPaneWidth(splitStorageKey));
  }, [splitStorageKey]);

  useEffect(() => {
    try {
      window.localStorage.setItem(splitStorageKey, String(hierarchyPaneWidth));
    } catch {
      // Local storage is a convenience only.
    }
  }, [hierarchyPaneWidth, splitStorageKey]);

  useEffect(() => {
    if (!isResizing) {
      return;
    }

    const previousCursor = document.body.style.cursor;
    const previousUserSelect = document.body.style.userSelect;
    document.body.style.cursor = "col-resize";
    document.body.style.userSelect = "none";

    const handlePointerMove = (event: PointerEvent) => {
      const container = splitContainerRef.current;
      if (!container) {
        return;
      }

      const rect = container.getBoundingClientRect();
      const nextWidth = ((event.clientX - rect.left) / rect.width) * 100;
      setHierarchyPaneWidth(clampPaneWidth(nextWidth));
    };
    const handlePointerUp = () => setIsResizing(false);

    window.addEventListener("pointermove", handlePointerMove);
    window.addEventListener("pointerup", handlePointerUp);
    return () => {
      window.removeEventListener("pointermove", handlePointerMove);
      window.removeEventListener("pointerup", handlePointerUp);
      document.body.style.cursor = previousCursor;
      document.body.style.userSelect = previousUserSelect;
    };
  }, [isResizing]);

  const handleResizeKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    if (event.key === "ArrowLeft") {
      event.preventDefault();
      setHierarchyPaneWidth((previous) => clampPaneWidth(previous - 4));
    } else if (event.key === "ArrowRight") {
      event.preventDefault();
      setHierarchyPaneWidth((previous) => clampPaneWidth(previous + 4));
    } else if (event.key === "Home") {
      event.preventDefault();
      setHierarchyPaneWidth(MIN_HIERARCHY_PANE_WIDTH);
    } else if (event.key === "End") {
      event.preventDefault();
      setHierarchyPaneWidth(MAX_HIERARCHY_PANE_WIDTH);
    }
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

          <div
            ref={splitContainerRef}
            className={classNames(
              "grid gap-4 lg:grid-cols-[minmax(220px,var(--ontology-hierarchy-width))_12px_minmax(0,1fr)] lg:gap-0",
              isResizing && "select-none"
            )}
            style={
              {
                "--ontology-hierarchy-width": `${hierarchyPaneWidth}%`,
              } as React.CSSProperties
            }
          >
            <div className="app-code-panel max-h-[680px] min-w-0 overflow-auto p-3">
              <OntologyHierarchyTree
                entities={entities}
                entityType={entityType}
                selectedIri={selectedEntity?.iri || null}
                storageKey={`${storageScope}:${entityType}:expanded`}
                onSelect={onSelectEntity}
                t={t}
              />
            </div>
            <div
              role="separator"
              aria-orientation="vertical"
              aria-valuemin={MIN_HIERARCHY_PANE_WIDTH}
              aria-valuemax={MAX_HIERARCHY_PANE_WIDTH}
              aria-valuenow={Math.round(hierarchyPaneWidth)}
              aria-label={t("ontologyViewer.resizePanels")}
              tabIndex={0}
              title={t("ontologyViewer.resizePanels")}
              onPointerDown={(event) => {
                event.preventDefault();
                setIsResizing(true);
              }}
              onKeyDown={handleResizeKeyDown}
              className={classNames(
                "app-resize-handle hidden w-1 cursor-col-resize select-none rounded-full focus:outline-none focus:ring-2 lg:block lg:justify-self-center",
                isResizing && "bg-[var(--app-accent)]"
              )}
            />
            <div
              className={classNames(
                "min-w-0 border-t pt-4 lg:border-t-0 lg:pl-4 lg:pt-0",
                !selectedEntity && "lg:pl-4"
              )}
              style={{ borderColor: "var(--app-border)" }}
            >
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
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
