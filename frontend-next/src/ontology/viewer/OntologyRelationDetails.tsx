import { internalLinkProps, type InternalLinkEvent } from "../../ui/internalLink";
import React from "react";
import {
  OntologyEntity,
  OntologyEntityType,
  compactIri,
  entityDisplayName,
} from "./types";
import { OntologyRelation } from "./relationTree";

interface OntologyRelationDetailsProps {
  entity: OntologyEntity | null;
  incomingRelations: OntologyRelation[];
  outgoingRelations: OntologyRelation[];
  entitiesByIri: Map<string, OntologyEntity>;
  entityTypeByIri: Map<string, OntologyEntityType>;
  onSelectRelatedEntity: (iri: string, entityType: OntologyEntityType, event?: InternalLinkEvent) => void;
  t: (key: string, options?: Record<string, unknown>) => string;
}

type RelationDirection = "incoming" | "outgoing";

function DetailSection({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <section className="app-divider-top pt-4">
      <h4 className="app-title mb-2 text-sm font-semibold">{title}</h4>
      {children}
    </section>
  );
}

function RelatedEntityChip({
  iri,
  entitiesByIri,
  entityTypeByIri,
  onSelectRelatedEntity,
  t,
}: {
  iri: string;
  entitiesByIri: Map<string, OntologyEntity>;
  entityTypeByIri: Map<string, OntologyEntityType>;
  onSelectRelatedEntity: (iri: string, entityType: OntologyEntityType, event?: InternalLinkEvent) => void;
  t: (key: string, options?: Record<string, unknown>) => string;
}) {
  const related = entitiesByIri.get(iri);
  const relatedType = entityTypeByIri.get(iri);
  const label = related ? entityDisplayName(related) : compactIri(iri);

  if (related && relatedType) {
    return (
      <button
        type="button"
        className="app-chip app-action-link max-w-full cursor-pointer px-2 py-1 text-left text-xs hover:underline"
        title={iri}
        aria-label={t("ontologyViewer.openEntity", { name: label })}
        {...internalLinkProps(onSelectRelatedEntity, iri, relatedType)}
      >
        {label}
      </button>
    );
  }

  return (
    <span className="app-chip max-w-full px-2 py-1 text-xs" title={iri}>
      {label}
    </span>
  );
}

function RelationList({
  values,
  direction,
  entitiesByIri,
  entityTypeByIri,
  emptyText,
  onSelectRelatedEntity,
  t,
}: {
  values: OntologyRelation[];
  direction: RelationDirection;
  entitiesByIri: Map<string, OntologyEntity>;
  entityTypeByIri: Map<string, OntologyEntityType>;
  emptyText: string;
  onSelectRelatedEntity: (iri: string, entityType: OntologyEntityType, event?: InternalLinkEvent) => void;
  t: (key: string, options?: Record<string, unknown>) => string;
}) {
  if (values.length === 0) {
    return <p className="app-text-muted text-sm">{emptyText}</p>;
  }

  return (
    <div className="space-y-2">
      {values.map((relation, index) => {
        const relatedIri =
          direction === "outgoing" ? relation.targetIri : relation.sourceIri;
        const directionLabel =
          direction === "outgoing"
            ? t("ontologyViewer.relationTarget")
            : t("ontologyViewer.relationSource");

        return (
          <div
            key={`${relation.sourceIri}-${relation.propertyIri}-${relation.targetIri}-${index}`}
            className="flex flex-wrap items-center gap-2 text-sm"
          >
            <RelatedEntityChip
              iri={relation.propertyIri}
              entitiesByIri={entitiesByIri}
              entityTypeByIri={entityTypeByIri}
              onSelectRelatedEntity={onSelectRelatedEntity}
              t={t}
            />
            <span className="app-text-muted text-xs">{directionLabel}</span>
            <RelatedEntityChip
              iri={relatedIri}
              entitiesByIri={entitiesByIri}
              entityTypeByIri={entityTypeByIri}
              onSelectRelatedEntity={onSelectRelatedEntity}
              t={t}
            />
          </div>
        );
      })}
    </div>
  );
}

export default function OntologyRelationDetails({
  entity,
  incomingRelations,
  outgoingRelations,
  entitiesByIri,
  entityTypeByIri,
  onSelectRelatedEntity,
  t,
}: OntologyRelationDetailsProps) {
  if (!entity) {
    return (
      <div className="flex min-h-[360px] items-center justify-center">
        <p className="app-text-muted text-sm">{t("ontologyViewer.noEntitySelected")}</p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div>
        <h3 className="app-title break-words text-xl font-semibold">
          {entityDisplayName(entity)}
        </h3>
        <p className="app-text-muted mt-1 break-all font-mono text-xs">{entity.iri}</p>
      </div>

      <DetailSection title={t("ontologyViewer.outgoingRelations")}>
        <RelationList
          values={outgoingRelations}
          direction="outgoing"
          entitiesByIri={entitiesByIri}
          entityTypeByIri={entityTypeByIri}
          emptyText={t("ontologyViewer.noOutgoingRelations")}
          onSelectRelatedEntity={onSelectRelatedEntity}
          t={t}
        />
      </DetailSection>

      <DetailSection title={t("ontologyViewer.incomingRelations")}>
        <RelationList
          values={incomingRelations}
          direction="incoming"
          entitiesByIri={entitiesByIri}
          entityTypeByIri={entityTypeByIri}
          emptyText={t("ontologyViewer.noIncomingRelations")}
          onSelectRelatedEntity={onSelectRelatedEntity}
          t={t}
        />
      </DetailSection>
    </div>
  );
}
