import React from "react";
import {
  OntologyEntity,
  compactIri,
  entityDisplayName,
} from "./types";

interface OntologyEntityDetailsProps {
  entity: OntologyEntity | null;
  entitiesByIri: Map<string, OntologyEntity>;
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
  emptyText,
}: {
  values: string[];
  entitiesByIri: Map<string, OntologyEntity>;
  emptyText: string;
}) {
  if (values.length === 0) {
    return <p className="app-text-muted text-sm">{emptyText}</p>;
  }

  return (
    <div className="flex flex-wrap gap-2">
      {values.map((iri) => {
        const related = entitiesByIri.get(iri);
        return (
          <span key={iri} className="app-chip max-w-full px-2 py-1 text-xs" title={iri}>
            {related ? entityDisplayName(related) : compactIri(iri)}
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

export default function OntologyEntityDetails({
  entity,
  entitiesByIri,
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

      <DetailSection title={t("ontologyViewer.comments")}>
        <LocalizedList values={entity.comment} emptyText={t("ontologyViewer.noComments")} />
      </DetailSection>

      <DetailSection title={t("ontologyViewer.parents")}>
        <IriList
          values={entity.parents}
          entitiesByIri={entitiesByIri}
          emptyText={t("ontologyViewer.noParents")}
        />
      </DetailSection>

      <DetailSection title={t("ontologyViewer.children")}>
        <IriList
          values={entity.children}
          entitiesByIri={entitiesByIri}
          emptyText={t("ontologyViewer.noChildren")}
        />
      </DetailSection>

      <DetailSection title={t("ontologyViewer.domain")}>
        <IriList
          values={entity.domain}
          entitiesByIri={entitiesByIri}
          emptyText={t("ontologyViewer.noDomain")}
        />
      </DetailSection>

      <DetailSection title={t("ontologyViewer.range")}>
        <IriList
          values={entity.range}
          entitiesByIri={entitiesByIri}
          emptyText={t("ontologyViewer.noRange")}
        />
      </DetailSection>
    </div>
  );
}
