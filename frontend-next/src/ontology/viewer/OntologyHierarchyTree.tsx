import { internalLinkProps, type InternalLinkEvent } from "../../ui/internalLink";
import { useEffect, useMemo, useRef } from "react";
import {
  ExclamationCircleIcon,
} from "@heroicons/react/20/solid";
import {
  OntologyEntity,
  OntologyEntityType,
  ONTOLOGY_ROOT_IRIS,
  entityDisplayName,
} from "./types";
import { classNames } from "../../ui/classNames";
import { collectAncestorIris } from "./hierarchyPaths";
import { TreeExpandToggle } from "./treeExpansion";
import { useTreeExpansion } from "./useTreeExpansion";

interface OntologyHierarchyTreeProps {
  entities: OntologyEntity[];
  entityType: OntologyEntityType;
  selectedIri: string | null;
  highlightedIris?: ReadonlySet<string>;
  highlightedTitle?: string;
  storageKey: string;
  onSelect: (iri: string, event?: InternalLinkEvent) => void;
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
  const lastScrolledSelectionRef = useRef<string | null>(null);
  const revealedHighlightedPathsRef = useRef<{ storageKey: string; signature: string } | null>(null);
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

  const fallbackExpanded = useMemo(() => [ONTOLOGY_ROOT_IRIS[entityType]], [entityType]);
  const [expanded, setExpanded, toggle] = useTreeExpansion(storageKey, fallbackExpanded);

  useEffect(() => {
    setExpanded((previous) => {
      const next = new Set(previous);
      next.add(ONTOLOGY_ROOT_IRIS[entityType]);
      return next;
    });
  }, [entityType, setExpanded, storageKey]);

  useEffect(() => {
    if (!selectedIri) {
      return;
    }

    setExpanded((previous) => {
      const next = new Set(previous);
      next.add(ONTOLOGY_ROOT_IRIS[entityType]);
      collectAncestorIris([selectedIri], entitiesByIri).forEach((iri) => next.add(iri));
      return next;
    });
  }, [entitiesByIri, entityType, selectedIri, setExpanded, storageKey]);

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
    if (revealedHighlightedPathsRef.current?.storageKey === storageKey &&
        revealedHighlightedPathsRef.current.signature === highlightedPathSignature) {
      return;
    }

    setExpanded((previous) => {
      const next = new Set(previous);
      next.add(ONTOLOGY_ROOT_IRIS[entityType]);
      collectAncestorIris(highlightedPathSignature.split("|"), entitiesByIri)
        .forEach((iri) => next.add(iri));
      return next;
    });
    revealedHighlightedPathsRef.current = { storageKey, signature: highlightedPathSignature };
  }, [entitiesByIri, entityType, highlightedPathSignature, setExpanded, storageKey]);

  useEffect(() => {
    if (!selectedIri || !selectedNodeRef.current) {
      return;
    }
    const selectionKey = JSON.stringify([storageKey, entityType, selectedIri]);
    if (lastScrolledSelectionRef.current === selectionKey) return;
    selectedNodeRef.current.scrollIntoView({
      block: "nearest",
      inline: "nearest",
    });
    lastScrolledSelectionRef.current = selectionKey;
  }, [expanded, entityType, selectedIri, storageKey]);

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
            <TreeExpandToggle expanded={isExpanded} label={entityDisplayName(entity)}
              onClick={() => toggle(entity.iri)} t={t} />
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
            {...internalLinkProps(onSelect, entity.iri)}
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
