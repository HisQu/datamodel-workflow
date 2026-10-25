import { useCallback, useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import { NavLink, useLocation } from "react-router";
import { listDatasets } from "../../api/knowledgeData/knowledgeDataApi";
import { appPaths } from "../../shared/routing/appPaths";
import ErrorNotice from "../../errors/ErrorNotice";
import { useProjects } from "../../projects/projectContext";
import { useLoad } from "../../shared/loading/useLoad";
import LoadingIndicator from "../../ui/feedback/LoadingIndicator";
import { classNames } from "../../ui/styles/classNames";

/** The Data section's sidebar: the project's datasets. */
export default function DataSidebar() {
  const { t } = useTranslation();
  const projectId = useProjects().selectedProjectId;
  if (projectId === null) {
    return <p className="app-text-muted px-4 py-3 text-xs">{t("threads.list.chooseProject")}</p>;
  }
  return (
    <div>
      <p className="app-section-title px-4 pt-3 text-xs">{t("data.index.datasets")}</p>
      <DatasetList projectId={projectId} />
    </div>
  );
}

/** Refreshed on every move within Data, so a dataset made on the page shows up here. */
function DatasetList({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const { pathname } = useLocation();
  const load = useCallback((signal: AbortSignal) => listDatasets(projectId, signal), [projectId]);
  const datasets = useLoad(load);
  const { refresh } = datasets;
  const shownAt = useRef(pathname);
  useEffect(() => {
    if (shownAt.current !== pathname) {
      shownAt.current = pathname;
      refresh();
    }
  }, [pathname, refresh]);
  if (datasets.state.status === "loading") {
    return <LoadingIndicator label={t("common.loading")} className="px-4 py-3" />;
  }
  if (datasets.state.status === "failed") {
    return <ErrorNotice error={datasets.state.error} onRetry={datasets.reload} compact={true} />;
  }
  if (datasets.state.value.length === 0) {
    return <p className="app-text-muted px-4 py-3 text-sm">{t("data.index.noDatasets")}</p>;
  }
  return (
    <ul className="space-y-1 px-2 py-2">
      {datasets.state.value.map((dataset) => (
        <li key={dataset.datasetId}>
          <NavLink
            to={appPaths.dataset(dataset.datasetId)}
            className={({ isActive }) => classNames("app-nav-item block p-2", isActive && "app-nav-item-active")}
          >
            <span className="block text-sm font-semibold">{dataset.metadata.title}</span>
            <span className="app-text-muted block text-xs">
              {t("data.index.versionsWithLicence", { count: dataset.latestVersion, licence: dataset.metadata.licence })}
            </span>
          </NavLink>
        </li>
      ))}
    </ul>
  );
}
