import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Link, matchPath, useLocation } from "react-router";
import { listContentVersions } from "../../../api/content/workflowsApi";
import { appPaths, ROUTE_PATTERNS } from "../../../shared/routing/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useProjects } from "../../../projects/projectContext";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import { classNames } from "../../../ui/styles/classNames";
import { hasNoContentYet, versionName } from "../modelVersions";
import Chip from "../../../ui/feedback/Chip";

/** The Ontology section's sidebar and its version picker: the model versions, newest first,
 * each an exact link, the one shown marked. */
export default function OntologySidebar() {
  const { t } = useTranslation();
  const projectId = useProjects().selectedProjectId;
  if (projectId === null) {
    return <p className="app-text-muted px-4 py-3 text-xs">{t("ontologyViewer.noProjectBody")}</p>;
  }
  return (
    <div>
      <p className="app-text-muted px-4 pt-3 text-xs font-semibold">{t("ontologyViewer.versions")}</p>
      <VersionList key={projectId} projectId={projectId} />
    </div>
  );
}

function VersionList({ projectId }: { projectId: string }) {
  const { t, i18n } = useTranslation();
  const location = useLocation();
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
  // The page shows the latest version until one is chosen.
  const chosen = matchPath({ path: ROUTE_PATTERNS.ontologyVersion, end: false }, location.pathname)?.params.ontologyVersion ?? state.value[0]?.commit;
  return (
    <ul className="space-y-1 px-2 py-2">
      {state.value.map((version, index) => {
        const name = versionName(version.message);
        const current = version.commit === chosen;
        return (
          <li key={version.commit}>
            <Link
              to={appPaths.ontology({ version: version.commit })}
              aria-current={current ? "page" : undefined}
              className={classNames("app-card block space-y-0.5 p-2 hover:shadow", current ? "border-[var(--app-accent)] ring-1 ring-[var(--app-accent)]" : "")}
              title={name}
            >
              <span className="app-title block truncate text-sm font-semibold">{name}</span>
              <span className="app-text-muted flex items-center gap-2 text-xs">
                {formatTimeAgo(version.committedAt, i18n.resolvedLanguage)}
                {index === 0 ? <Chip tone="success">{t("ontologyViewer.latestVersion")}</Chip> : null}
              </span>
            </Link>
          </li>
        );
      })}
    </ul>
  );
}
