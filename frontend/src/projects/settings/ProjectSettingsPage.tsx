import { Fragment, useCallback } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";
import { listInvitationGroups, type Group } from "../../api/groupsApi";
import { listPeopleWithAccess, readProject } from "../../api/projectsApi";
import { readProjectSettings } from "../../api/settingsApi";
import { useProjects } from "../projectContext";
import { useOpenedProject } from "../useOpenedProject";
import { useLoad } from "../../shared/loading/useLoad";
import LoadStatus from "../../ui/feedback/LoadStatus";
import { RELEASE_ACTION } from "../../features/knowledgeData/releases/releasePermission";
import DangerZoneSection from "./danger/DangerZoneSection";
import ExportSection from "./export/ExportSection";
import GroupsSection from "./groups/GroupsSection";
import PermissionHistoryPanel from "./history/PermissionHistoryPanel";
import MembersSection from "./members/MembersSection";
import RulesSections from "./rules/RulesSections";

/**
 * `/projects/<id>/settings`: what belongs to one project (web-app.md WA-5): members, their
 * roles and curations, the groups it gives roles (F18), the project's rules, what the
 * installation sets, its export (F11), the permission history, and last the danger zone for
 * deleting it (F121). Opening it makes its project the chosen one, so the project menu names
 * the project whose settings show.
 */
export default function ProjectSettingsPage() {
  const { t } = useTranslation();
  const { projectId = "" } = useParams();
  const loadProject = useCallback((signal: AbortSignal) => readProject(projectId, signal), [projectId]);
  const { state: project, reload: reloadProject, refresh: refreshProject } = useLoad(loadProject);
  const { refreshSelectedProject } = useProjects();
  const loadSettings = useCallback((signal: AbortSignal) => readProjectSettings(projectId, signal), [projectId]);
  const { state: settings, reload: reloadSettings, refresh: refreshSettings } = useLoad(loadSettings);
  const loadPeople = useCallback((signal: AbortSignal) => listPeopleWithAccess(projectId, signal), [projectId]);
  const people = useLoad(loadPeople);
  // The groups an invitation from here may name, for those who may invite (F133).
  const mayInvite = project.status === "loaded" && project.value.permittedActions.has("manage_members");
  const loadInvitationGroups = useCallback(
    (signal: AbortSignal) => (mayInvite ? listInvitationGroups(projectId, signal) : Promise.resolve<readonly Group[]>([])),
    [projectId, mayInvite],
  );
  const invitationGroups = useLoad(loadInvitationGroups);

  // Only a project the user may see, so a mistyped address doesn't replace the choice.
  useOpenedProject(project.status === "loaded" ? project.value.project.projectId : null);

  // Roles, groups, curation and rules decide what everyone may do here (F17, F18, F133): each
  // change reads again what the user may do, who holds what, and which groups to invite into.
  const permissionsChanged = () => {
    refreshProject();
    refreshSelectedProject();
    people.refresh();
    invitationGroups.refresh();
  };

  if (project.status !== "loaded") return <LoadStatus state={project} loadingLabel={t("common.loading")} onRetry={reloadProject} />;
  if (settings.status !== "loaded") return <LoadStatus state={settings} loadingLabel={t("common.loading")} onRetry={reloadSettings} />;
  const { project: summary, permittedActions } = project.value;
  return (
    <div className="max-w-4xl space-y-8 p-4">
      <header className="space-y-1">
        <h2 className="app-title text-xl font-bold">{t("projects.settings.title", { project: summary.name })}</h2>
      </header>
      {/* One key for every section: another project starts them all afresh. */}
      <Fragment key={summary.projectId}>
        <MembersSection projectId={summary.projectId} people={people} invitationGroups={invitationGroups} newMemberRole={settings.value.rules.newMemberRole} curatableKinds={settings.value.curatableItemKinds} permitted={permittedActions} onChanged={permissionsChanged} />
        <GroupsSection projectId={summary.projectId} curatableKinds={settings.value.curatableItemKinds} permitted={permittedActions} onChanged={permissionsChanged} />
        <RulesSections projectId={summary.projectId} settings={settings.value} permitted={permittedActions} onChanged={() => { refreshSettings(); permissionsChanged(); }} />
        <ExportSection projectId={summary.projectId} canRelease={permittedActions.has(RELEASE_ACTION)} />
        {permittedActions.has("manage_members") ? <PermissionHistoryPanel projectId={summary.projectId} /> : null}
        {permittedActions.has("delete_project") ? (
          <DangerZoneSection projectId={summary.projectId} projectName={summary.name} restoreDays={settings.value.installation.deletedProjectRestoreDays} />
        ) : null}
      </Fragment>
    </div>
  );
}
