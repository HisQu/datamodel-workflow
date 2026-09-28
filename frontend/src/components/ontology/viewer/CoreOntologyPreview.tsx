import React from "react";
import { useTranslation } from "react-i18next";
import AppButton from "../../ui/AppButton";
import VersionSelector from "../../ui/VersionSelector";
import StatusMessage from "../../ui/StatusMessage";
import OntologyViewer from "./OntologyViewer";
import { OntologyViewerPageProps } from "./HistoricalOntologyViewerPage";
import { CoreOntologyPreviewData } from "./useCoreOntologyPreview";
import { useOntologyViewerControls } from "./useOntologyViewerControls";

interface CoreOntologyPreviewProps extends OntologyViewerPageProps {
  data: CoreOntologyPreviewData;
  moduleId: string;
  onReload: () => void;
}

export default function CoreOntologyPreview({ data, moduleId, onReload, ...params }: CoreOntologyPreviewProps) {
  const { t } = useTranslation();
  const viewerControls = useOntologyViewerControls(params);
  const selectedModule = data.modules.find((module) => module.id === moduleId);
  const combined = moduleId === "combined";
  const sourceLabel = t(combined ? "ontologyViewer.core.sourceCombined" : "ontologyViewer.core.sourceModule", {
    version: (combined ? data.closure_sha256 : selectedModule?.commit_sha || "").slice(0, 12),
    source: combined ? t("ontologyViewer.core.derivedOverview") : selectedModule?.path || moduleId,
  });

  return (
    <div className="space-y-5">
      <StatusMessage tone="info" title={t("ontologyViewer.core.title")}>
        {t("ontologyViewer.core.limitations", { count: data.modules.length })}
      </StatusMessage>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="app-text-muted text-sm">
          {t("ontologyViewer.core.pinnedClosure", { version: data.closure_sha256.slice(0, 12) })}
        </p>
        <AppButton size="sm" onClick={onReload}>{t("ontologyViewer.core.reload")}</AppButton>
      </div>
      <VersionSelector
        id="core-ontology-module"
        label={t("ontologyViewer.core.module")}
        value={moduleId}
        options={[
          { value: "combined", label: t("ontologyViewer.core.combined") },
          ...data.modules.map((module) => ({
            value: module.id,
            label: module.source_role === "imported"
              ? `${module.path} · ${t("ontologyViewer.core.importedModule")}`
              : module.path,
          })),
        ]}
        placeholder={t("ontologyViewer.core.chooseModule")}
        onChange={(value) => params.onViewerParamsChange({
          ontology_source: "core",
          ontology_core_module: value === "combined" ? null : value,
          ontology_entity_iri: null,
        })}
      />
      {!combined && !selectedModule ? (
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
            model={data.selected.model}
            rawTtl={data.selected.raw_ttl}
            rawEditable={false}
            title={t("ontologyViewer.core.title")}
            sourceLabel={sourceLabel}
            selectedEntityIri={params.selectedEntityIriFromUrl}
            storageScope={`ontologyViewer:core:${data.closure_sha256}:${moduleId}`}
            t={t}
          />
        </>
      )}
    </div>
  );
}
