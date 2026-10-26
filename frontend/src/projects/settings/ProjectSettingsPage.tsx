import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router";
import { readProject } from "../../api/projectsApi";
import { appPaths } from "../../shared/routing/appPaths";
import { useLoad } from "../../shared/loading/useLoad";
import LoadStatus from "../../ui/feedback/LoadStatus";
import PermissionHistoryPanel from "./history/PermissionHistoryPanel";
import MembersSection from "./members/MembersSection";
import RulesSections from "./rules/RulesSections";

/**
 * `/projects/<id>/settings`: what belongs to one project (web-app.md WA-5): members, their
 * roles and curations, the project's rules, the installation's defaults, and the
 * permission history. Opening it does not switch the chosen project; the heading names it.
 */
export default function ProjectSettingsPage() {
  const { t } = useTranslation();
  const { projectId = "" } = useParams();
  const load = useCallback((signal: AbortSignal) => readProject(projectId, signal), [projectId]);
  const { state, reload } = useLoad(load);

  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />;
  const { project, permittedActions } = state.value;
  return (
    <div className="max-w-4xl space-y-8 p-4">
      <header className="space-y-1">
        <Link to={appPaths.projects()} className="app-link text-sm">{t("projects.settings.allProjects")}</Link>
        <h2 className="app-title text-xl font-bold">{t("projects.settings.title", { project: project.name })}</h2>
      </header>
      <MembersSection key={project.projectId} projectId={project.projectId} projectName={project.name} permitted={permittedActions} />
      <RulesSections key={project.projectId} projectId={project.projectId} permitted={permittedActions} />
      {permittedActions.has("manage_members") ? <PermissionHistoryPanel key={project.projectId} projectId={project.projectId} /> : null}
    </div>
  );
}
