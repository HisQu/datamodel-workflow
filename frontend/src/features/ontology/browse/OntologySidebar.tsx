import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { listContentVersions } from "../../../api/content/workflowsApi";
import { appPaths } from "../../../app/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useProjects } from "../../../projects/projectContext";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import { hasNoContentYet, messageSubject, shortCommit } from "../modelVersions";

/** The Ontology section's sidebar: the model versions, newest first, each an exact link. */
export default function OntologySidebar() {
  const { t } = useTranslation();
  const projectId = useProjects().selectedProjectId;
  if (projectId === null) {
    return <p className="app-text-muted px-4 py-3 text-xs">{t("ontologyViewer.noProjectBody")}</p>;
  }
  return (
    <div>
      <p className="app-text-muted px-4 pt-3 text-xs font-semibold uppercase">{t("ontologyViewer.versions")}</p>
      <VersionList key={projectId} projectId={projectId} />
    </div>
  );
}

function VersionList({ projectId }: { projectId: string }) {
  const { t, i18n } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listContentVersions(projectId, signal), [projectId]);
  const { state, reload } = useLoad(load);
  if (state.status === "loading") {
    return <LoadingIndicator label={t("ontologyViewer.loadingVersions")} />;
  }
  if (state.status === "failed" && !hasNoContentYet(state.error)) {
    return <ErrorNotice error={state.error} onRetry={reload} compact={true} />;
  }
  if (state.status === "failed" || state.value.length === 0) {
    return <p className="app-text-muted px-4 py-3 text-xs">{t("ontologyViewer.noVersionBody")}</p>;
  }
  return (
    <ul className="space-y-1 px-2 py-2">
      {state.value.map((version) => (
        <li key={version.commit}>
          <Link to={appPaths.ontology({ version: version.commit })} className="app-card block space-y-0.5 p-2 hover:shadow" title={version.reference}>
            <span className="app-title block truncate text-sm font-semibold">{messageSubject(version.message)}</span>
            <span className="app-text-muted block text-xs">
              <span className="font-mono">{shortCommit(version.commit)}</span> · {formatTimeAgo(version.committedAt, i18n.resolvedLanguage)}
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}
