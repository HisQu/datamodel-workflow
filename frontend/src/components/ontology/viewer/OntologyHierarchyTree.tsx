import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  ChevronDownIcon,
  ChevronRightIcon,
  ExclamationCircleIcon,
} from "@heroicons/react/20/solid";
import {
  OntologyEntity,
  OntologyEntityType,
  ONTOLOGY_ROOT_IRIS,
  entityDisplayName,
} from "./types";
import { classNames } from "../../ui/classNames";

interface OntologyHierarchyTreeProps {
  entities: OntologyEntity[];
  entityType: OntologyEntityType;
  selectedIri: string | null;
  highlightedIris?: ReadonlySet<string>;
  highlightedTitle?: string;
  storageKey: string;
  onSelect: (iri: string) => void;
  t: (key: string, options?: Record<string, unknown>) => string;
}

export default function OntologyHierarchyTree({
  entities,
  entityType,
  selectedIri,
  highlightedIris,
  highlightedTitle,
  storageKey,
  onSelect,
  t,
}: OntologyHierarchyTreeProps) {
  const selectedNodeRef = useRef<HTMLButtonElement | null>(null);
  const revealedHighlightedPathsRef = useRef<string | null>(null);
  const entitiesByIri = useMemo(
    () => new Map(entities.map((entity) => [entity.iri, entity])),
    [entities]
  );
  const roots = useMemo(() => {
    const rootIri = ONTOLOGY_ROOT_IRIS[entityType];
    const root = entitiesByIri.get(rootIri);
    if (root) {
      return [root];
    }
    return entities.filter((entity) => entity.parents.length === 0);
  }, [entities, entitiesByIri, entityType]);

  const [expanded, setExpanded] = useState<Set<string>>(() => {
    try {
      const saved = window.localStorage.getItem(storageKey);
      const parsed = saved ? JSON.parse(saved) : null;
      if (Array.isArray(parsed)) {
        return new Set(parsed);
      }
    } catch {
      // Ignore malformed local storage and start from the root.
    }
    return new Set([ONTOLOGY_ROOT_IRIS[entityType]]);
  });

  useEffect(() => {
    try {
      window.localStorage.setItem(storageKey, JSON.stringify(Array.from(expanded)));
    } catch {
      // Local storage is a convenience only.
    }
  }, [expanded, storageKey]);

  useEffect(() => {
    setExpanded((previous) => {
      const next = new Set(previous);
      next.add(ONTOLOGY_ROOT_IRIS[entityType]);
      return next;
    });
  }, [entityType]);

  useEffect(() => {
    if (!selectedIri) {
      return;
    }

    setExpanded((previous) => {
      const next = new Set(previous);
      const visitParents = (iri: string, visited: Set<string>) => {
        const entity = entitiesByIri.get(iri);
        if (!entity) {
          return;
        }

        entity.parents.forEach((parentIri) => {
          if (visited.has(parentIri)) {
            return;
          }
          visited.add(parentIri);
          next.add(parentIri);
          visitParents(parentIri, visited);
        });
      };

      next.add(ONTOLOGY_ROOT_IRIS[entityType]);
      visitParents(selectedIri, new Set([selectedIri]));
      return next;
    });
  }, [entitiesByIri, entityType, selectedIri]);

  const highlightedPathSignature = useMemo(() => {
    if (!highlightedIris?.size) {
      return "";
    }
    return Array.from(highlightedIris)
      .filter((iri) => entitiesByIri.has(iri))
      .sort()
      .join("|");
  }, [entitiesByIri, highlightedIris]);

  useEffect(() => {
    if (!highlightedPathSignature) {
      revealedHighlightedPathsRef.current = null;
      return;
    }
    if (revealedHighlightedPathsRef.current === highlightedPathSignature) {
      return;
    }

    setExpanded((previous) => {
      const next = new Set(previous);
      const visitParents = (iri: string, visited: Set<string>) => {
        const entity = entitiesByIri.get(iri);
        if (!entity) {
          return;
        }

        entity.parents.forEach((parentIri) => {
          if (visited.has(parentIri)) {
            return;
          }
          visited.add(parentIri);
          next.add(parentIri);
          visitParents(parentIri, visited);
        });
      };

      next.add(ONTOLOGY_ROOT_IRIS[entityType]);
      highlightedPathSignature.split("|").forEach((iri) => {
        visitParents(iri, new Set([iri]));
      });
      return next;
    });
    revealedHighlightedPathsRef.current = highlightedPathSignature;
  }, [entitiesByIri, entityType, highlightedPathSignature]);

  useEffect(() => {
    if (!selectedIri || !selectedNodeRef.current) {
      return;
    }

    selectedNodeRef.current.scrollIntoView({
      block: "center",
      inline: "nearest",
      behavior: "smooth",
    });
  }, [expanded, entityType, selectedIri]);

  const toggle = (iri: string) => {
    setExpanded((previous) => {
      const next = new Set(previous);
      if (next.has(iri)) {
        next.delete(iri);
      } else {
        next.add(iri);
      }
      return next;
    });
  };

  const renderNode = (entity: OntologyEntity, depth: number, visited: Set<string>) => {
    const childEntities = entity.children
      .map((childIri) => entitiesByIri.get(childIri))
      .filter((child): child is OntologyEntity => Boolean(child))
      .sort((left, right) => entityDisplayName(left).localeCompare(entityDisplayName(right)));
    const hasChildren = childEntities.length > 0;
    const isExpanded = expanded.has(entity.iri);
    const isSelected = selectedIri === entity.iri;
    const isHighlighted = Boolean(highlightedIris?.has(entity.iri));

    return (
      <li key={entity.iri}>
        <div className="flex min-h-[32px] items-center gap-1" style={{ paddingLeft: `${depth * 16}px` }}>
          {hasChildren ? (
            <button
              type="button"
              className="app-button app-button-ghost app-button-xs h-6 w-6 p-0"
              onClick={() => {
                onSelect(entity.iri);
                toggle(entity.iri);
              }}
              aria-label={
                isExpanded
                  ? t("ontologyViewer.collapseEntity", { name: entityDisplayName(entity) })
                  : t("ontologyViewer.expandEntity", { name: entityDisplayName(entity) })
              }
            >
              {isExpanded ? (
                <ChevronDownIcon className="h-4 w-4" aria-hidden="true" />
              ) : (
                <ChevronRightIcon className="h-4 w-4" aria-hidden="true" />
              )}
            </button>
          ) : (
            <span className="h-6 w-6 flex-shrink-0" />
          )}
          <button
            type="button"
            ref={isSelected ? selectedNodeRef : undefined}
            className={classNames(
              "min-w-0 flex-1 rounded px-2 py-1 text-left text-sm",
              isSelected ? "font-medium" : "app-action-link"
            )}
            style={isSelected ? { background: "var(--app-accent-soft)", color: "var(--app-text)" } : undefined}
            title={entity.iri}
            onClick={() => onSelect(entity.iri)}
          >
            <span className="flex min-w-0 items-center gap-1.5">
              <span className="truncate">{entityDisplayName(entity)}</span>
              {isHighlighted ? (
                <ExclamationCircleIcon
                  className="app-warning-highlight-text h-4 w-4 flex-shrink-0"
                  aria-label={highlightedTitle}
                  title={highlightedTitle}
                />
              ) : null}
            </span>
          </button>
        </div>
        {hasChildren && isExpanded ? (
          <ul>
            {childEntities.map((child) => {
              if (visited.has(child.iri)) {
                return null;
              }
              const nextVisited = new Set(Array.from(visited));
              nextVisited.add(child.iri);
              return renderNode(child, depth + 1, nextVisited);
            })}
          </ul>
        ) : null}
      </li>
    );
  };

  if (entities.length === 0) {
    return <p className="app-text-muted p-3 text-sm">{t("ontologyViewer.noEntities")}</p>;
  }

  return (
    <ul className="space-y-0.5">
      {roots.map((root) => renderNode(root, 0, new Set([root.iri])))}
    </ul>
  );
}
