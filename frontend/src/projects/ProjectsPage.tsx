import { useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import { createProject } from "../api/projectsApi";
import ErrorNotice from "../errors/ErrorNotice";
import { useSession } from "../session/sessionContext";
import { sessionPermits } from "../session/sessionMachine";
import { useSubmission } from "../shared/state/useSubmission";
import AppButton from "../ui/buttons/AppButton";
import LoadingIndicator from "../ui/feedback/LoadingIndicator";
import { classNames } from "../ui/styles/classNames";
import { FORM_CARD_TIGHT_CLASS, FORM_CONTROL_CLASS } from "../ui/styles/formStyles";
import InvitationForm from "./members/InvitationForm";
import ProjectMembersPanel from "./members/ProjectMembersPanel";
import PermissionHistoryPanel from "./PermissionHistoryPanel";
import { useProjects } from "./projectContext";
import Chip from "../ui/feedback/Chip";
import Field from "../ui/forms/Field";

/**
 * `/projects`: the projects the user can see, which one is chosen, the chosen one's members
 * and permission history (for those who manage its members), inviting someone to DMW
 * (administrators, `manage_accounts`), and a new project where the session permits
 * `create_project` (administrators, and members unless the installation switched it off).
 */
export default function ProjectsPage() {
  const { t } = useTranslation();
  const { session } = useSession();
  const { projects, selectedProjectId, selectProject, reloadProjects } = useProjects();
  const isAdministrator = session.status === "signedIn" && session.session.account.accountRole === "administrator";
  const mayCreateProjects = sessionPermits(session, "create_project");
  const mayManageAccounts = sessionPermits(session, "manage_accounts");

  return (
    <div className="max-w-2xl space-y-6 p-4">
      <h2 className="app-title text-xl font-bold">{t("projects.title")}</h2>
      {projects.status === "loading" ? <LoadingIndicator label={t("common.loading")} /> : null}
      {projects.status === "failed" ? <ErrorNotice error={projects.error} onRetry={reloadProjects} /> : null}
      {projects.status === "loaded" && projects.value.length === 0 ? (
        <p className="app-text-muted text-sm">
          {t(emptyTextKey(isAdministrator, mayCreateProjects))}
        </p>
      ) : null}
      {projects.status === "loaded" && projects.value.length > 0 ? (
        <ul className="space-y-1">
          {projects.value.map((project) => (
            <li key={project.projectId}>
              <button
                type="button"
                className={classNames(
                  "app-nav-item flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-sm font-semibold",
                  project.projectId === selectedProjectId && "app-nav-item-active",
                )}
                aria-pressed={project.projectId === selectedProjectId}
                onClick={() => {
                  selectProject(project.projectId);
                }}
              >
                <span className="truncate">{project.name}</span>
                {project.projectId === selectedProjectId ? (
                  <Chip className="shrink-0 font-normal">{t("projects.chosen")}</Chip>
                ) : null}
              </button>
            </li>
          ))}
        </ul>
      ) : null}
      {selectedProjectId !== null ? <ProjectMembersPanel key={`members-${selectedProjectId}`} projectId={selectedProjectId} /> : null}
      {selectedProjectId !== null ? <PermissionHistoryPanel key={selectedProjectId} projectId={selectedProjectId} /> : null}
      {mayManageAccounts ? <InvitationForm projectId={null} /> : null}
      {mayCreateProjects ? <CreateProjectForm onCreated={(projectId) => { reloadProjects(); selectProject(projectId); }} /> : null}
    </div>
  );
}

function emptyTextKey(isAdministrator: boolean, mayCreateProjects: boolean): string {
  if (isAdministrator) {
    return "projects.emptyForAdministrator";
  }
  return mayCreateProjects ? "projects.emptyForProjectCreator" : "projects.emptyForMember";
}

function CreateProjectForm({ onCreated }: { onCreated: (projectId: string) => void }) {
  const { t } = useTranslation();
  const [name, setName] = useState("");
  const { state, submit } = useSubmission();

  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    submit(async () => {
      const project = await createProject(name.trim());
      setName("");
      onCreated(project.projectId);
    });
  };

  return (
    <form onSubmit={handleSubmit} className={FORM_CARD_TIGHT_CLASS}>
      <h3 className="app-title text-base font-semibold">{t("projects.create.title")}</h3>
      <div>
        <Field id="new-project-name" label={t("projects.create.name")}>
          {(control) => (
            <input
              {...control}
              className={FORM_CONTROL_CLASS}
              value={name}
              onChange={(event) => {
                setName(event.target.value);
              }}
              required
            />
          )}
        </Field>
      </div>
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
      <AppButton type="submit" variant="primary" size="sm" disabled={state.status === "submitting" || name.trim() === ""}>
        {state.status === "submitting" ? t("login.pleaseWait") : t("projects.create.submit")}
      </AppButton>
    </form>
  );
}
