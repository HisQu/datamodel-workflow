import { Fragment, useCallback, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router";
import { readProject } from "../../api/projectsApi";
import { readProjectSettings } from "../../api/settingsApi";
import { useProjects } from "../projectContext";
import { appPaths } from "../../shared/routing/appPaths";
import { useLoad } from "../../shared/loading/useLoad";
import LoadStatus from "../../ui/feedback/LoadStatus";
import { RELEASE_ACTION } from "../../features/knowledgeData/releases/releasePermission";
import ExportSection from "./export/ExportSection";
import GroupsSection from "./groups/GroupsSection";
import PermissionHistoryPanel from "./history/PermissionHistoryPanel";
import MembersSection from "./members/MembersSection";
import MemoriesSection from "./memories/MemoriesSection";
import RulesSections from "./rules/RulesSections";

/**
 * `/projects/<id>/settings`: what belongs to one project (web-app.md WA-5): members, their
 * roles and curations, the groups it gives roles (F18), the project's rules, what the
 * installation sets, its export (F11), and the permission history. Opening it makes its project
 * the chosen one, so the project menu names the project whose settings show.
 */
export default function ProjectSettingsPage() {
  const { t } = useTranslation();
  const { projectId = "" } = useParams();
  const loadProject = useCallback((signal: AbortSignal) => readProject(projectId, signal), [projectId]);
  const { state: project, reload: reloadProject, refresh: refreshProject } = useLoad(loadProject);
  const { selectProject, refreshSelectedProject } = useProjects();
  const loadSettings = useCallback((signal: AbortSignal) => readProjectSettings(projectId, signal), [projectId]);
  const { state: settings, reload: reloadSettings, refresh: refreshSettings } = useLoad(loadSettings);

  // Once per opened project, and only one the user may see, so a mistyped address doesn't replace
  // the choice and a later choice from the project menu stays.
  const shownProjectId = project.status === "loaded" ? project.value.project.projectId : null;
  useEffect(() => {
    if (shownProjectId !== null) selectProject(shownProjectId);
  }, [shownProjectId, selectProject]);

  // Roles, groups and rules decide what the user may do here and in the chosen project (F17, F18).
  const permissionsChanged = () => { refreshProject(); refreshSelectedProject(); };

  if (project.status !== "loaded") return <LoadStatus state={project} loadingLabel={t("common.loading")} onRetry={reloadProject} />;
  if (settings.status !== "loaded") return <LoadStatus state={settings} loadingLabel={t("common.loading")} onRetry={reloadSettings} />;
  const { project: summary, permittedActions } = project.value;
  return (
    <div className="max-w-4xl space-y-8 p-4">
      <header className="space-y-1">
        <Link to={appPaths.projects()} className="app-link text-sm">{t("projects.settings.allProjects")}</Link>
        <h2 className="app-title text-xl font-bold">{t("projects.settings.title", { project: summary.name })}</h2>
      </header>
      {/* One key for every section: another project starts them all afresh. */}
      <Fragment key={summary.projectId}>
        <MembersSection projectId={summary.projectId} projectName={summary.name} newMemberRole={settings.value.rules.newMemberRole} curatableKinds={settings.value.curatableItemKinds} permitted={permittedActions} />
        <GroupsSection projectId={summary.projectId} permitted={permittedActions} onChanged={permissionsChanged} />
        <RulesSections projectId={summary.projectId} settings={settings.value} permitted={permittedActions} onChanged={() => { refreshSettings(); permissionsChanged(); }} />
        <MemoriesSection projectId={summary.projectId} />
        <ExportSection projectId={summary.projectId} canRelease={permittedActions.has(RELEASE_ACTION)} />
        {permittedActions.has("manage_members") ? <PermissionHistoryPanel projectId={summary.projectId} /> : null}
      </Fragment>
    </div>
  );
}
