import { useTranslation } from "react-i18next";
import { useNavigate, useParams, useSearchParams } from "react-router";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { appPaths } from "../../../shared/routing/appPaths";
import CopyReference from "../../../ui/content/CopyReference";
import Chip from "../../../ui/feedback/Chip";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import { resolveModelVersion, versionName } from "../modelVersions";
import OntologyVersionView from "../OntologyVersionView";
import { readOntologyView, withOntologyView, type OntologySelection } from "../ontologySelection";
import { useDataModel } from "../page/dataModelContext";

/**
 * The Model tab: the project ontology at the chosen model version, structured or as Turtle
 * (FR-MODEL-1), at `…/model` (the latest) and `…/model/<commit>/terms/<term IRI>`. Import and
 * "Push to GitHub" are gone (UX-13): changes are proposed as change sets and reviewed.
 */
export default function ModelTab() {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const { termIri } = useParams();
  const [query] = useSearchParams();
  const { projectId, versions, reloadVersions, chosenVersion } = useDataModel();

  if (versions.status !== "loaded") {
    return <LoadStatus state={versions} loadingLabel={t("ontologyViewer.loadingVersions")} loadingClassName="py-10" onRetry={reloadVersions} />;
  }
  const resolved = resolveModelVersion(versions.value, chosenVersion);
  if (resolved === null) {
    return (
      <StatusMessage tone="info" title={t("ontologyViewer.noVersionTitle")}>
        {t("ontologyViewer.noVersionBody")}
      </StatusMessage>
    );
  }
  const selection: OntologySelection = { version: chosenVersion, termIri: termIri ?? null, ...readOntologyView(query) };
  // Every choice pins the version shown, so the address names an exact version (NFR-16).
  const handleSelectionChange = (next: OntologySelection) => {
    const path = next.version === null ? appPaths.ontology() : appPaths.ontology({ version: next.version, termIri: next.termIri });
    const nextQuery = withOntologyView(query, next).toString();
    void navigate(nextQuery === "" ? path : `${path}?${nextQuery}`);
  };
  const { listed } = resolved;

  return (
    <div className="space-y-4">
      <p className="flex flex-wrap items-center gap-2 text-sm">
        <Chip tone={resolved.isLatest ? "success" : "warning"}>
          {resolved.isLatest ? t("ontologyViewer.latestVersion") : t("ontologyViewer.olderVersion")}
        </Chip>
        {listed === undefined ? null : (
          <>
            <span className="app-title min-w-0 font-semibold">{versionName(listed.message)}</span>
            <span className="app-text-muted text-xs">{formatDateTime(listed.committedAt, i18n.language)}</span>
          </>
        )}
        <CopyReference value={listed?.reference ?? resolved.commit} label={t("ontologyViewer.exactReference")} />
      </p>
      <OntologyVersionView
        projectId={projectId}
        commit={resolved.commit}
        isLatest={resolved.isLatest}
        selection={selection}
        onSelectionChange={handleSelectionChange}
      />
    </div>
  );
}
