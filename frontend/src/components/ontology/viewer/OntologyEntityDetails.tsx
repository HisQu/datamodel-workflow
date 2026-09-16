import React from "react";
import {
  OntologyEntity,
  OntologyEntityType,
  compactIri,
  entityDisplayName,
} from "./types";
import { OntologyRelation } from "./relationTree";

interface OntologyEntityDetailsProps {
  entity: OntologyEntity | null;
  entitiesByIri: Map<string, OntologyEntity>;
  entityTypeByIri: Map<string, OntologyEntityType>;
  outgoingRelations?: OntologyRelation[];
  onSelectRelatedEntity: (iri: string, entityType: OntologyEntityType) => void;
  t: (key: string, options?: Record<string, unknown>) => string;
}

function LocalizedList({
  values,
  emptyText,
}: {
  values: OntologyEntity["label"];
  emptyText: string;
}) {
  if (values.length === 0) {
    return <p className="app-text-muted text-sm">{emptyText}</p>;
  }

  return (
    <div className="space-y-1">
      {values.map((item, index) => (
        <div key={`${item.value}-${item.language || "none"}-${index}`} className="app-text text-sm">
          <span>{item.value}</span>
          {item.language ? (
            <span className="app-chip ml-2 px-1.5 py-0.5 text-xs">{item.language}</span>
          ) : null}
        </div>
      ))}
    </div>
  );
}

function IriList({
  values,
  entitiesByIri,
  entityTypeByIri,
  emptyText,
  onSelectRelatedEntity,
  t,
}: {
  values: string[];
  entitiesByIri: Map<string, OntologyEntity>;
  entityTypeByIri: Map<string, OntologyEntityType>;
  emptyText: string;
  onSelectRelatedEntity: (iri: string, entityType: OntologyEntityType) => void;
  t: (key: string, options?: Record<string, unknown>) => string;
}) {
  if (values.length === 0) {
    return <p className="app-text-muted text-sm">{emptyText}</p>;
  }

  return (
    <div className="flex flex-wrap gap-2">
      {values.map((iri) => {
        const related = entitiesByIri.get(iri);
        const relatedType = entityTypeByIri.get(iri);
        const label = related ? entityDisplayName(related) : compactIri(iri);

        if (related && relatedType) {
          return (
            <button
              key={iri}
              type="button"
              className="app-chip app-action-link max-w-full cursor-pointer px-2 py-1 text-left text-xs hover:underline"
              title={iri}
              aria-label={t("ontologyViewer.openEntity", { name: label })}
              onClick={() => onSelectRelatedEntity(iri, relatedType)}
            >
              {label}
            </button>
          );
        }

        return (
          <span key={iri} className="app-chip max-w-full px-2 py-1 text-xs" title={iri}>
            {label}
          </span>
        );
      })}
    </div>
  );
}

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
  onSelectRelatedEntity: (iri: string, entityType: OntologyEntityType) => void;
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
        onClick={() => onSelectRelatedEntity(iri, relatedType)}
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
  entitiesByIri,
  entityTypeByIri,
  emptyText,
  onSelectRelatedEntity,
  t,
}: {
  values: OntologyRelation[];
  entitiesByIri: Map<string, OntologyEntity>;
  entityTypeByIri: Map<string, OntologyEntityType>;
  emptyText: string;
  onSelectRelatedEntity: (iri: string, entityType: OntologyEntityType) => void;
  t: (key: string, options?: Record<string, unknown>) => string;
}) {
  if (values.length === 0) {
    return <p className="app-text-muted text-sm">{emptyText}</p>;
  }

  return (
    <div className="space-y-2">
      {values.map((relation, index) => (
        <div
          key={`${relation.propertyIri}-${relation.targetIri}-${index}`}
          className="flex flex-wrap items-center gap-2 text-sm"
        >
          <RelatedEntityChip
            iri={relation.propertyIri}
            entitiesByIri={entitiesByIri}
            entityTypeByIri={entityTypeByIri}
            onSelectRelatedEntity={onSelectRelatedEntity}
            t={t}
          />
          <span className="app-text-muted text-xs">{t("ontologyViewer.relationTarget")}</span>
          <RelatedEntityChip
            iri={relation.targetIri}
            entitiesByIri={entitiesByIri}
            entityTypeByIri={entityTypeByIri}
            onSelectRelatedEntity={onSelectRelatedEntity}
            t={t}
          />
        </div>
      ))}
    </div>
  );
}

export default function OntologyEntityDetails({
  entity,
  entitiesByIri,
  entityTypeByIri,
  outgoingRelations,
  onSelectRelatedEntity,
  t,
}: OntologyEntityDetailsProps) {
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

      <DetailSection title={t("ontologyViewer.labels")}>
        <LocalizedList values={entity.label} emptyText={t("ontologyViewer.noLabels")} />
      </DetailSection>

      <DetailSection title={t("ontologyViewer.definitions")}>
        <LocalizedList values={entity.definition} emptyText={t("ontologyViewer.noDefinitions")} />
      </DetailSection>

      <DetailSection title={t("ontologyViewer.parents")}>
        <IriList
          values={entity.parents}
          entitiesByIri={entitiesByIri}
          entityTypeByIri={entityTypeByIri}
          emptyText={t("ontologyViewer.noParents")}
          onSelectRelatedEntity={onSelectRelatedEntity}
          t={t}
        />
      </DetailSection>

      <DetailSection title={t("ontologyViewer.children")}>
        <IriList
          values={entity.children}
          entitiesByIri={entitiesByIri}
          entityTypeByIri={entityTypeByIri}
          emptyText={t("ontologyViewer.noChildren")}
          onSelectRelatedEntity={onSelectRelatedEntity}
          t={t}
        />
      </DetailSection>

      <DetailSection title={t("ontologyViewer.domain")}>
        <IriList
          values={entity.domain}
          entitiesByIri={entitiesByIri}
          entityTypeByIri={entityTypeByIri}
          emptyText={t("ontologyViewer.noDomain")}
          onSelectRelatedEntity={onSelectRelatedEntity}
          t={t}
        />
      </DetailSection>

      <DetailSection title={t("ontologyViewer.range")}>
        <IriList
          values={entity.range}
          entitiesByIri={entitiesByIri}
          entityTypeByIri={entityTypeByIri}
          emptyText={t("ontologyViewer.noRange")}
          onSelectRelatedEntity={onSelectRelatedEntity}
          t={t}
        />
      </DetailSection>

      {outgoingRelations ? (
        <DetailSection title={t("ontologyViewer.outgoingRelations")}>
          <RelationList
            values={outgoingRelations}
            entitiesByIri={entitiesByIri}
            entityTypeByIri={entityTypeByIri}
            emptyText={t("ontologyViewer.noOutgoingRelations")}
            onSelectRelatedEntity={onSelectRelatedEntity}
            t={t}
          />
        </DetailSection>
      ) : null}
    </div>
  );
}
