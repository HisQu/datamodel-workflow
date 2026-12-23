import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useSession } from "../../session/sessionContext";
import { isAllowed } from "../../api/access/decisions";
import { sessionDecision } from "../../session/sessionMachine";
import { HOME_PATH, placeAddress } from "../../shared/routing/appPaths";
import { useWorkspace } from "../../shell/workspace";
import AppButton from "../../ui/buttons/AppButton";
import EmptyState from "../../ui/feedback/EmptyState";
import LoadStatus from "../../ui/feedback/LoadStatus";
import NewProjectDialog from "../create/NewProjectDialog";
import { useProjects } from "../projectContext";
import ProjectList from "./ProjectList";

/**
 * `/projects`, "All projects…" in the project menu (web-app.md WA-5): the projects the user
 * can see, each with its settings, and a new project where the session permits
 * `create_project`. Members, rules and history are in each project's settings. The DMW core
 * is greyed out and only administrators open it (F62); each project shows that it inherits
 * the DMW basis (F63). Choosing one opens it in this tab (Q-37); "Current" marks the project
 * last worked in.
 */
export default function AllProjectsPage() {
  const { t } = useTranslation();
  const { session } = useSession();
  const workspace = useWorkspace();
  const { projects, reloadProjects } = useProjects();
  const [creating, setCreating] = useState(false);
  const listsEveryProject = session.status === "signedIn" && session.session.listsEveryProject;
  const createDecision = sessionDecision(session, "create_project");

  return (
    <div className="max-w-2xl space-y-6 p-4">
      <div className="flex items-center justify-between gap-3">
        <h2 className="app-title text-xl font-bold">{t("projects.title")}</h2>
        <AppButton
          variant="primary"
          size="sm"
          requires={createDecision}
          onClick={() => {
            setCreating(true);
          }}
        >
          {t("projects.menu.newProject")}
        </AppButton>
      </div>
      <LoadStatus state={projects} loadingLabel={t("common.loading")} onRetry={reloadProjects} />
      {projects.status === "loaded" && projects.value.length === 0 ? (
        <EmptyState>{t(emptyTextKey(listsEveryProject, isAllowed(createDecision)))}</EmptyState>
      ) : null}
      {projects.status === "loaded" && projects.value.length > 0 ? (
        <ProjectList
          projects={projects.value}
          onChoose={(projectId) => {
            workspace.open(placeAddress(projectId, HOME_PATH));
          }}
        />
      ) : null}
      {creating ? (
        <NewProjectDialog
          onClose={() => {
            setCreating(false);
          }}
        />
      ) : null}
    </div>
  );
}

function emptyTextKey(listsEveryProject: boolean, mayCreateProjects: boolean): string {
  if (listsEveryProject) return "projects.emptyForAdministrator";
  return mayCreateProjects ? "projects.emptyForProjectCreator" : "projects.emptyForMember";
}
