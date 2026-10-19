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
import { hasNoContentYet, messageSubject, shortCommit } from "./modelVersions";
import type { OntologySelection } from "./ontologySelection";
import OntologyVersionView from "./OntologyVersionView";

export interface OntologyBrowserProps {
  selection: OntologySelection;
  onSelectionChange: (next: OntologySelection) => void;
  /** Keeps stored pane sizes apart, for example "page" and "beside". */
  storageScope: string;
}

/** The project ontology at a chosen model version, structured or as Turtle (FR-MODEL-1).
 * Every choice pins the version shown, so the address names an exact version (NFR-16). */
export default function OntologyBrowser({ selection, onSelectionChange, storageScope }: OntologyBrowserProps) {
  const { t } = useTranslation();
  const projectId = useProjects().selectedProjectId;
  if (projectId === null) {
    return (
      <StatusMessage tone="info" title={t("ontologyViewer.noProjectTitle")}>
        {t("ontologyViewer.noProjectBody")}
      </StatusMessage>
    );
  }
  return <ProjectOntology key={projectId} projectId={projectId} selection={selection} onSelectionChange={onSelectionChange} storageScope={storageScope} />;
}

function ProjectOntology({ projectId, selection, onSelectionChange, storageScope }: OntologyBrowserProps & { projectId: string }) {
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
  const versionLabel = (version: ContentVersion) =>
    `${shortCommit(version.commit)} · ${formatDateTime(version.committedAt, i18n.language)} · ${messageSubject(version.message)}`;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-x-4 gap-y-2">
        <div className="min-w-[16rem] max-w-xl flex-1">
          <VersionSelector
            id={`ontology-version-${storageScope}`}
            label={t("ontologyViewer.version")}
            value={selectedVersion}
            options={[
              ...versionList.map((version) => ({ value: version.commit, label: versionLabel(version) })),
              // A pinned version older than the listed page stays choosable.
              ...(shown === undefined ? [{ value: selectedVersion, label: shortCommit(selectedVersion) }] : []),
            ]}
            onChange={(version) => {
              if (version !== "") {
                onSelectionChange({ ...selection, version, termIri: null });
              }
            }}
            placeholder={t("ontologyViewer.chooseVersion")}
          />
        </div>
        <p className="app-text-muted pb-2 text-xs">
          {selectedVersion === latest?.commit ? t("ontologyViewer.latestVersion") : t("ontologyViewer.olderVersion")}
          {shown !== undefined ? (
            <>
              {" · "}
              <span className="break-all font-mono" title={t("ontologyViewer.exactReference")}>
                {shown.reference}
              </span>
            </>
          ) : null}
        </p>
      </div>
      <OntologyVersionView
        projectId={projectId}
        commit={selectedVersion}
        isLatest={selectedVersion === latest?.commit}
        selection={selection}
        onSelectionChange={onSelectionChange}
        storageScope={storageScope}
      />
    </div>
  );
}

