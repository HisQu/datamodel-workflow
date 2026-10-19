import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { readOntologyAtVersion } from "../../api/ontologyApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { useLoad } from "../../shared/loading/useLoad";
import LoadingIndicator from "../../ui/feedback/LoadingIndicator";
import type { OntologyBrowserProps } from "./OntologyBrowser";
import OntologyViewer from "./viewer/OntologyViewer";

/** One ontology version in the existing viewer. Every change pins the version shown, so the
 * address names an exact version (NFR-16). */
export default function OntologyVersionView({
  version,
  selection,
  onSelectionChange,
  storageScope,
}: OntologyBrowserProps & { version: string }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => readOntologyAtVersion(version, signal), [version]);
  const { state: ontology, reload } = useLoad(load);

  if (ontology.status === "loading") {
    return <LoadingIndicator label={t("ontologyViewer.loading")} className="py-10" />;
  }
  if (ontology.status === "failed") {
    return <ErrorNotice error={ontology.error} onRetry={reload} />;
  }

  return (
    <OntologyViewer
      model={ontology.value.model}
      rawTtl={ontology.value.turtle}
      displayMode={selection.displayMode}
      entityType={selection.pane}
      selectedEntityIri={selection.termIri}
      storageScope={`ontologyViewer:${storageScope}:${version}`}
      onDisplayModeChange={(displayMode) => {
        onSelectionChange({ ...selection, version, displayMode });
      }}
      onEntityTypeChange={(pane) => {
        onSelectionChange({ ...selection, version, pane, termIri: null });
      }}
      onSelectEntity={(termIri, pane) => {
        onSelectionChange({ ...selection, version, termIri, pane: pane ?? selection.pane });
      }}
      t={t}
    />
  );
}
