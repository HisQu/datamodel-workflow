import { useCallback, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { NavLink } from "react-router";
import { listReleases } from "../../../api/knowledgeData/releasesApi";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import { appPaths } from "../../../shared/routing/appPaths";
import EmptyState from "../../../ui/feedback/EmptyState";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import { onReleasesChanged } from "./releaseChanges";
import ResearchSpaceState from "./ResearchSpaceState";

/** The project's releases in the Ontology sidebar (K-12), newest first, with their state in
 * ResearchSpace. */
export default function ReleaseList({ projectId }: { projectId: string }) {
  const { t, i18n } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listReleases(projectId, signal), [projectId]);
  const releases = useLoad(load);
  const { refresh } = releases;
  useEffect(() => onReleasesChanged(refresh), [refresh]);
  if (releases.state.status !== "loaded") {
    return <LoadStatus state={releases.state} loadingLabel={t("common.loading")} onRetry={releases.reload} compact />;
  }
  if (releases.state.value.length === 0) {
    return <EmptyState size="small" className="px-4 py-3">{t("data.release.none")}</EmptyState>;
  }
  return (
    <ul className="space-y-1 px-2 py-2">
      {releases.state.value.map((release) => (
        <li key={`${release.datasetId}/${String(release.version.number)}`}>
          <NavLink
            to={appPaths.release(release.datasetId, release.version.number)}
            className="app-card block space-y-0.5 p-2 hover:shadow"
            title={release.title}
          >
            <span className="app-title block truncate text-sm font-semibold">
              {t("data.release.numberWithTitle", { number: release.version.number, title: release.title })}
            </span>
            <span className="app-text-muted flex flex-wrap items-center gap-2 text-xs">
              {formatTimeAgo(release.version.createdAt, i18n.resolvedLanguage)}
              <ResearchSpaceState publication={release.researchSpace} live={release.liveInResearchSpace} />
            </span>
          </NavLink>
        </li>
      ))}
    </ul>
  );
}
