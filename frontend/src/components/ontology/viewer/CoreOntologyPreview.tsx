import React from "react";
import { useTranslation } from "react-i18next";
import VersionSelector from "../../ui/VersionSelector";
import StatusMessage from "../../ui/StatusMessage";
import OntologyViewer from "./OntologyViewer";
import { OntologyViewerPageProps } from "./HistoricalOntologyViewerPage";
import { CoreOntologyPreviewData } from "./useCoreOntologyPreview";
import { useOntologyViewerControls } from "./useOntologyViewerControls";

interface CoreOntologyPreviewProps extends OntologyViewerPageProps {
  data: CoreOntologyPreviewData;
  moduleId: string;
}

export default function CoreOntologyPreview({ data, moduleId, ...params }: CoreOntologyPreviewProps) {
  const { t } = useTranslation();
  const viewerControls = useOntologyViewerControls(params);
  const selectedModule = data.modules.find((module) => module.id === moduleId);
  const combined = moduleId === "combined";
  const source = combined ? data : selectedModule;
  const sourceLabel = t("ontologyViewer.core.source", {
    commit: data.commit_sha.slice(0, 12),
    source: combined ? t("ontologyViewer.core.derivedOverview") : selectedModule?.path || moduleId,
  });

  return (
    <div className="space-y-5">
      <StatusMessage tone="info" title={t("ontologyViewer.core.title")}>
        {t("ontologyViewer.core.limitations", { count: data.modules.length })}
      </StatusMessage>
      <VersionSelector
        id="core-ontology-module"
        label={t("ontologyViewer.core.module")}
        value={moduleId}
        options={[
          { value: "combined", label: t("ontologyViewer.core.combined") },
          ...data.modules.map((module) => ({ value: module.id, label: module.path })),
        ]}
        placeholder={t("ontologyViewer.core.chooseModule")}
        onChange={(value) => params.onViewerParamsChange({
          ontology_source: "core",
          ontology_core_module: value === "combined" ? null : value,
          ontology_entity_iri: null,
        })}
      />
      {!source ? (
        <StatusMessage tone="error" title={t("ontologyViewer.loadError")}>
          {t("ontologyViewer.core.unknownModule", { module: moduleId })}
        </StatusMessage>
      ) : (
        <>
          <p className="app-text-muted text-sm">
            {combined ? t("ontologyViewer.core.combinedRawHint") : t("ontologyViewer.core.moduleRawHint")}
          </p>
          <OntologyViewer
            {...viewerControls}
            model={source.model}
            rawTtl={source.raw_ttl}
            rawEditable={false}
            title={t("ontologyViewer.core.title")}
            sourceLabel={sourceLabel}
            selectedEntityIri={params.selectedEntityIriFromUrl}
            storageScope={`ontologyViewer:core:${data.repository}:${data.commit_sha}:${moduleId}`}
            t={t}
          />
        </>
      )}
    </div>
  );
}
