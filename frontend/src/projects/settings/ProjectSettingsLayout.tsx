import { Fragment, useCallback, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { Outlet } from "react-router";
import { overviewDecision } from "../../api/projectsApi";
import { readProjectSettings } from "../../api/settingsApi";
import { appPaths } from "../../shared/routing/appPaths";
import { useLoad } from "../../shared/loading/useLoad";
import { useTabTitle } from "../../shell/workspace";
import LoadStatus from "../../ui/feedback/LoadStatus";
import PageNav from "../../ui/navigation/PageNav";
import { useProjects } from "../projectContext";
import type { ProjectSettingsContext } from "./projectSettingsContext";

/**
 * `/p/<project>/settings/…` (web-app.md WA-5, redesign R3-3, Q-37): one project's settings as
 * tabs: Access (its groups and people), Rules, History and General.
 */
export default function ProjectSettingsLayout() {
  const { t } = useTranslation();
  // The tab's project scope holds the overview (Q-37): read again on opening, so access lost meanwhile shows the scope's notice.
  const { selectedProjectId, selectedProject, refreshSelectedProject } = useProjects();
  const projectId = selectedProjectId ?? "";
  useEffect(() => {
    refreshSelectedProject();
  }, [refreshSelectedProject]);
  const project = selectedProject ?? ({ status: "loading" } as const);
  const loadSettings = useCallback((signal: AbortSignal) => readProjectSettings(projectId, signal), [projectId]);
  const { state: settings, reload: reloadSettings, refresh: refreshSettings } = useLoad(loadSettings);

  // The tab says whose settings show, as the page's heading does (IM-SHELL, C6).
  const heading =
    project.status === "loaded" ? t("projects.settings.title", { project: project.value.project.name }) : null;
  useTabTitle(heading === null ? null : { kind: "other", name: heading });

  const permissionsChanged = refreshSelectedProject;

  if (project.status !== "loaded")
    return <LoadStatus state={project} loadingLabel={t("common.loading")} onRetry={refreshSelectedProject} />;
  if (settings.status !== "loaded")
    return <LoadStatus state={settings} loadingLabel={t("common.loading")} onRetry={reloadSettings} />;
  const summary = project.value.project;
  const context: ProjectSettingsContext = {
    overview: project.value,
    settings: settings.value,
    permissionsChanged,
    settingsChanged: () => {
      refreshSettings();
      permissionsChanged();
    },
  };
  return (
    <div className="max-w-6xl space-y-5 p-4">
      <h2 className="app-title text-xl font-bold">{heading}</h2>
      <PageNav
        label={t("projects.settings.tabs.label")}
        pages={[
          { path: appPaths.projectSettingsAccess(), label: t("projects.settings.tabs.access") },
          { path: appPaths.projectSettingsRules(), label: t("projects.settings.tabs.rules") },
          {
            path: appPaths.projectSettingsHistory(),
            label: t("projects.settings.tabs.history"),
            requires: overviewDecision(project.value, "manage_members"),
          },
          { path: appPaths.projectSettingsGeneral(), label: t("projects.settings.tabs.general") },
        ]}
      />
      {/* One key for every tab: another project starts them all afresh. */}
      <Fragment key={summary.projectId}>
        <Outlet context={context} />
      </Fragment>
    </div>
  );
}
