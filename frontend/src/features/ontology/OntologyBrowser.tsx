import { useTranslation } from "react-i18next";
import { listOntologyVersions } from "../../api/ontologyApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { useLoad } from "../../shared/loading/useLoad";
import VersionSelector from "../../ui/controls/VersionSelector";
import LoadingIndicator from "../../ui/feedback/LoadingIndicator";
import StatusMessage from "../../ui/feedback/StatusMessage";
import type { OntologySelection } from "./ontologySelection";
import OntologyVersionView from "./OntologyVersionView";

export interface OntologyBrowserProps {
  selection: OntologySelection;
  onSelectionChange: (next: OntologySelection) => void;
  /** Keeps stored pane sizes apart, for example "page" and "beside". */
  storageScope: string;
}

/** The project ontology at a chosen version, structured or as Turtle (FR-MODEL-1). */
export default function OntologyBrowser({ selection, onSelectionChange, storageScope }: OntologyBrowserProps) {
  const { t } = useTranslation();
  const { state: versions, reload } = useLoad(listOntologyVersions);

  if (versions.status === "loading") {
    return <LoadingIndicator label={t("ontologyViewer.loadingVersions")} className="py-10" />;
  }
  if (versions.status === "failed") {
    return <ErrorNotice error={versions.error} onRetry={reload} />;
  }

  const selectedVersion = selection.version ?? versions.value[0]?.version ?? null;
  if (selectedVersion === null) {
    return (
      <StatusMessage tone="info" title={t("ontologyViewer.noVersionTitle")}>
        {t("ontologyViewer.noVersionBody")}
      </StatusMessage>
    );
  }

  return (
    <div className="space-y-5">
      <VersionSelector
        id={`ontology-version-${storageScope}`}
        label={t("ontologyViewer.version")}
        value={selectedVersion}
        options={versions.value.map(({ version, label }) => ({ value: version, label }))}
        onChange={(version) => {
          onSelectionChange({ ...selection, version, termIri: null });
        }}
        placeholder={t("ontologyViewer.chooseVersion")}
      />
      <OntologyVersionView
        version={selectedVersion}
        selection={selection}
        onSelectionChange={onSelectionChange}
        storageScope={storageScope}
      />
    </div>
  );
}
