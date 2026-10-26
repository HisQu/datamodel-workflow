import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { listContentVersions, type ContentVersion } from "../../api/content/workflowsApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { useProjects } from "../../projects/projectContext";
import { formatDateTime } from "../../shared/formatting/dateTimes";
import { useLoad } from "../../shared/loading/useLoad";
import VersionSelector from "../../ui/controls/VersionSelector";
import LoadingIndicator from "../../ui/feedback/LoadingIndicator";
import StatusMessage from "../../ui/feedback/StatusMessage";
import CopyReference from "../../ui/content/CopyReference";
import { shortReference } from "../../shared/references/shortReferences";
import { hasNoContentYet, versionName } from "./modelVersions";
import type { OntologySelection } from "./ontologySelection";
import OntologyVersionView from "./OntologyVersionView";

export interface OntologyBrowserProps {
  selection: OntologySelection;
  onSelectionChange: (next: OntologySelection) => void;
  /** Keeps stored pane sizes apart, for example "page" and "beside". */
  storageScope: string;
  /** Whether to offer a version picker; the Ontology page's sidebar is its picker. */
  versionPicker?: boolean;
}

/** The project ontology at a chosen model version, structured or as Turtle (FR-MODEL-1).
 * Every choice pins the version shown, so the address names an exact version (NFR-16). */
export default function OntologyBrowser({ selection, onSelectionChange, storageScope, versionPicker = true }: OntologyBrowserProps) {
  const { t } = useTranslation();
  const projectId = useProjects().selectedProjectId;
  if (projectId === null) {
    return (
      <StatusMessage tone="info" title={t("ontologyViewer.noProjectTitle")}>
        {t("ontologyViewer.noProjectBody")}
      </StatusMessage>
    );
  }
  return (
    <ProjectOntology
      key={projectId}
      projectId={projectId}
      selection={selection}
      onSelectionChange={onSelectionChange}
      storageScope={storageScope}
      versionPicker={versionPicker}
    />
  );
}

function ProjectOntology({ projectId, selection, onSelectionChange, storageScope, versionPicker }: OntologyBrowserProps & { projectId: string }) {
  const { t, i18n } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listContentVersions(projectId, signal), [projectId]);
  const { state: versions, reload } = useLoad(load);

  if (versions.status === "loading") {
    return <LoadingIndicator label={t("ontologyViewer.loadingVersions")} className="py-10" />;
  }
  if (versions.status === "failed" && !hasNoContentYet(versions.error)) {
    return <ErrorNotice error={versions.error} onRetry={reload} />;
  }
  const versionList = versions.status === "loaded" ? versions.value : [];
  const latest = versionList[0] ?? null;
  const selectedVersion = selection.version ?? latest?.commit ?? null;
  if (selectedVersion === null) {
    return (
      <StatusMessage tone="info" title={t("ontologyViewer.noVersionTitle")}>
        {t("ontologyViewer.noVersionBody")}
      </StatusMessage>
    );
  }
  const shown = versionList.find((version) => version.commit === selectedVersion);
  const isLatest = selectedVersion === latest?.commit;
  const versionLabel = (version: ContentVersion) => `${versionName(version.message)} (${formatDateTime(version.committedAt, i18n.language)})`;

  return (
    <div className="space-y-4">
      {versionPicker ? (
        <div className="max-w-xl">
          <VersionSelector
            id={`ontology-version-${storageScope}`}
            label={t("ontologyViewer.version")}
            value={selectedVersion}
            options={[
              ...versionList.map((version) => ({ value: version.commit, label: versionLabel(version) })),
              // A pinned version older than the listed page stays choosable.
              ...(shown === undefined ? [{ value: selectedVersion, label: shortReference("gitObject", selectedVersion) }] : []),
            ]}
            onChange={(version) => {
              if (version !== "") {
                onSelectionChange({ ...selection, version, termIri: null });
              }
            }}
            placeholder={t("ontologyViewer.chooseVersion")}
          />
        </div>
      ) : null}
      <p className="flex flex-wrap items-center gap-2 text-sm">
        <span className={`app-chip px-1.5 py-0.5 text-xs ${isLatest ? "app-chip-success" : "app-chip-warning"}`}>
          {isLatest ? t("ontologyViewer.latestVersion") : t("ontologyViewer.olderVersion")}
        </span>
        {shown !== undefined && !versionPicker ? (
          <>
            <span className="app-title min-w-0 font-semibold">{versionName(shown.message)}</span>
            <span className="app-text-muted text-xs">{formatDateTime(shown.committedAt, i18n.language)}</span>
          </>
        ) : null}
        <CopyReference value={shown?.reference ?? selectedVersion} label={t("ontologyViewer.exactReference")} />
      </p>
      <OntologyVersionView
        projectId={projectId}
        commit={selectedVersion}
        isLatest={isLatest}
        selection={selection}
        onSelectionChange={onSelectionChange}
        storageScope={storageScope}
      />
    </div>
  );
}

