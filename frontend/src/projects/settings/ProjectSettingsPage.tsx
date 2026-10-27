import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router";
import { readProject } from "../../api/projectsApi";
import { readProjectSettings } from "../../api/settingsApi";
import { useProjects } from "../projectContext";
import { appPaths } from "../../shared/routing/appPaths";
import { useLoad } from "../../shared/loading/useLoad";
import LoadStatus from "../../ui/feedback/LoadStatus";
import ExportSection from "./export/ExportSection";
import GroupsSection from "./groups/GroupsSection";
import PermissionHistoryPanel from "./history/PermissionHistoryPanel";
import MembersSection from "./members/MembersSection";
import RulesSections from "./rules/RulesSections";

/**
 * `/projects/<id>/settings`: what belongs to one project (web-app.md WA-5): members, their
 * roles and curations, the groups it gives roles (F18), the project's rules, what the
 * installation sets, its export (F11), and the permission history. Opening it does not switch
 * the chosen project; the heading names it.
 */
export default function ProjectSettingsPage() {
  const { t } = useTranslation();
  const { projectId = "" } = useParams();
  const loadProject = useCallback((signal: AbortSignal) => readProject(projectId, signal), [projectId]);
  const { state: project, reload: reloadProject, refresh: refreshProject } = useLoad(loadProject);
  const { refreshSelectedProject } = useProjects();
  const loadSettings = useCallback((signal: AbortSignal) => readProjectSettings(projectId, signal), [projectId]);
  const { state: settings, reload: reloadSettings, refresh: refreshSettings } = useLoad(loadSettings);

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
      <MembersSection key={summary.projectId} projectId={summary.projectId} projectName={summary.name} newMemberRole={settings.value.rules.newMemberRole} curatableKinds={settings.value.curatableItemKinds} permitted={permittedActions} />
      <GroupsSection key={`groups-${summary.projectId}`} projectId={summary.projectId} permitted={permittedActions} onChanged={permissionsChanged} />
      <RulesSections key={summary.projectId} projectId={summary.projectId} settings={settings.value} permitted={permittedActions} onChanged={() => { refreshSettings(); permissionsChanged(); }} />
      <ExportSection key={`export-${summary.projectId}`} projectId={summary.projectId} canRelease={permittedActions.has("propose_change")} />
      {permittedActions.has("manage_members") ? <PermissionHistoryPanel key={summary.projectId} projectId={summary.projectId} /> : null}
    </div>
  );
}
