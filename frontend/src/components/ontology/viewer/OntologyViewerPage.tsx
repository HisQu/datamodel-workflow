import React from "react";
import { useLocation } from "react-router-dom";
import { useTranslation } from "react-i18next";
import AppButton from "../../ui/AppButton";
import LoadingIndicator from "../../ui/LoadingIndicator";
import StatusMessage from "../../ui/StatusMessage";
import VersionSelector from "../../ui/VersionSelector";
import HistoricalOntologyViewerPage, { OntologyViewerPageProps } from "./HistoricalOntologyViewerPage";
import CoreOntologyPreview from "./CoreOntologyPreview";
import { useCoreOntologyPreview } from "./useCoreOntologyPreview";

export default function OntologyViewerPage(props: OntologyViewerPageProps) {
  const { t } = useTranslation();
  const { search } = useLocation();
  const query = new URLSearchParams(search);
  const annotationLabelFromUrl = props.annotationLabelFromUrl ?? query.get("ontology_entity_label");
  const noEntitySelectedFromUrl = props.noEntitySelectedFromUrl ?? query.get("ontology_entity_none") === "true";
  const requestedSource = query.get("ontology_source");
  // Existing version links must keep opening their historical version.
  const requestedHistorical = requestedSource === "historical" || (
    requestedSource !== "core" && Boolean(props.versionFromUrl || annotationLabelFromUrl || noEntitySelectedFromUrl)
  );
  const moduleId = query.get("ontology_core_module") || "combined";
  const { state, reload } = useCoreOntologyPreview(!requestedHistorical, moduleId);
  const historical = requestedHistorical || (requestedSource !== "core" && state.status === "disabled");
  const showSelector = state.status !== "disabled" || requestedSource === "core";

  return (
    <div className="flex-1 space-y-5 p-4">
      {showSelector ? (
        <VersionSelector
          id="ontology-source"
          label={t("ontologyViewer.core.sourceSelector")}
          value={historical ? "historical" : "core"}
          options={[
            { value: "core", label: t("ontologyViewer.core.sourceOption") },
            { value: "historical", label: t("ontologyViewer.core.historicalOption") },
          ]}
          placeholder={t("ontologyViewer.core.sourceSelector")}
          onChange={(value) => props.onViewerParamsChange({
            ontology_source: value,
            ontology_core_module: null,
            ontology_entity_iri: null,
          })}
        />
      ) : null}
      {historical ? <HistoricalOntologyViewerPage {...props}
        annotationLabelFromUrl={annotationLabelFromUrl} noEntitySelectedFromUrl={noEntitySelectedFromUrl} /> : (
        <>
          {state.status === "loading" ? <LoadingIndicator label={t("ontologyViewer.core.loading")} className="py-10" /> : null}
          {state.status === "error" ? (
            <StatusMessage tone="error" title={t("ontologyViewer.core.loadError")}>
              <p>{state.error || t("ontologyViewer.core.loadError")}</p>
              <div className="mt-3 flex flex-wrap gap-2">
                <AppButton onClick={reload}>{t("ontologyViewer.core.retry")}</AppButton>
                {moduleId !== "combined" ? (
                  <AppButton onClick={() => props.onViewerParamsChange({
                    ontology_source: "core", ontology_core_module: null, ontology_entity_iri: null,
                  })}>{t("ontologyViewer.core.combined")}</AppButton>
                ) : null}
              </div>
            </StatusMessage>
          ) : null}
          {state.status === "disabled" ? (
            <StatusMessage tone="info" title={t("ontologyViewer.core.title")}>
              {t("ontologyViewer.core.notConfigured")}
            </StatusMessage>
          ) : null}
          {state.status === "ready" ? (
            <CoreOntologyPreview {...props} data={state.data} moduleId={moduleId} onReload={reload} />
          ) : null}
        </>
      )}
    </div>
  );
}
