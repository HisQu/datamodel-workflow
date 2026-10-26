import { useCallback, useId, useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import { addProjectMember, listProjectMembers, PROJECT_ROLE_CHOICES, readProject, type ProjectRole } from "../../api/projectsApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { useLoad } from "../../shared/loading/useLoad";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import LoadingIndicator from "../../ui/feedback/LoadingIndicator";
import { FORM_CARD_TIGHT_CLASS, FORM_CONTROL_CLASS, FORM_SELECT_CLASS } from "../../ui/styles/formStyles";
import InvitationForm from "./InvitationForm";
import Chip from "../../ui/feedback/Chip";
import Field from "../../ui/forms/Field";

/**
 * The chosen project's members, for those who manage them (F-11): the list, adding an
 * existing account by email, and inviting someone new into the project. Built
 * provisionally, awaiting acceptance: it offers what the server's `manage_members` allows.
 */
export default function ProjectMembersPanel({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const loadProject = useCallback((signal: AbortSignal) => readProject(projectId, signal), [projectId]);
  const { state: project } = useLoad(loadProject);
  const loadMembers = useCallback((signal: AbortSignal) => listProjectMembers(projectId, signal), [projectId]);
  const { state: members, reload } = useLoad(loadMembers);

  if (project.status !== "loaded" || !project.value.permittedActions.has("manage_members")) {
    return null;
  }
  return (
    <section className="space-y-3" aria-labelledby={`members-${projectId}`}>
      <h3 id={`members-${projectId}`} className="app-title text-base font-semibold">
        {t("projects.members.title", { project: project.value.project.name })}
      </h3>
      {members.status === "loading" ? <LoadingIndicator label={t("common.loading")} /> : null}
      {members.status === "failed" ? <ErrorNotice error={members.error} onRetry={reload} /> : null}
      {members.status === "loaded" ? (
        <ul className="app-divide-y text-sm">
          {members.value.map((member) => (
            <li key={member.userId} className="flex items-baseline justify-between gap-3 py-2">
              <span className="min-w-0">
                <span className="font-semibold">{member.displayName}</span>{" "}
                <span className="app-text-muted break-all">{member.email}</span>
              </span>
              <Chip className="shrink-0">{t(`permissionHistory.roles.${member.role}`)}</Chip>
            </li>
          ))}
        </ul>
      ) : null}
      <AddMemberForm projectId={projectId} onAdded={reload} />
      <InvitationForm projectId={projectId} />
    </section>
  );
}

function AddMemberForm({ projectId, onAdded }: { projectId: string; onAdded: () => void }) {
  const { t } = useTranslation();
  const fieldId = useId();
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<ProjectRole>("contributor");
  const { state, submit } = useSubmission();

  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    submit(async () => {
      await addProjectMember(projectId, email.trim(), role);
      setEmail("");
      onAdded();
    });
  };

  return (
    <form onSubmit={handleSubmit} className={FORM_CARD_TIGHT_CLASS}>
      <h4 className="app-title text-base font-semibold">{t("projects.members.add.title")}</h4>
      <div>
        <Field id={`${fieldId}-email`} label={t("projects.members.add.email")}>
          {(control) => (
            <input
              {...control}
              type="email"
              className={FORM_CONTROL_CLASS}
              value={email}
              onChange={(event) => { setEmail(event.target.value); }}
              required
            />
          )}
        </Field>
      </div>
      <div>
        <Field id={`${fieldId}-role`} label={t("projects.members.role")}>
          {(control) => (
            <select {...control} className={FORM_SELECT_CLASS} value={role} onChange={(event) => { setRole(event.target.value as ProjectRole); }}>
              {PROJECT_ROLE_CHOICES.map((choice) => (
                <option key={choice} value={choice}>{t(`permissionHistory.roles.${choice}`)}</option>
              ))}
            </select>
          )}
        </Field>
      </div>
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
      <AppButton type="submit" variant="secondary" size="sm" disabled={state.status === "submitting" || email.trim() === ""}>
        {state.status === "submitting" ? t("login.pleaseWait") : t("projects.members.add.submit")}
      </AppButton>
    </form>
  );
}
