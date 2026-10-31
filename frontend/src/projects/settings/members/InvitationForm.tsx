import { useCallback, useId, useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import type { AccountRole } from "../../../api/accountsApi";
import { listInvitationGroups } from "../../../api/groupsApi";
import { invite, type IssuedInvitation } from "../../../api/invitationsApi";
import { listProjects, PROJECT_ROLE_CHOICES, type ProjectRole } from "../../../api/projectsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import { FORM_CARD_TIGHT_CLASS, FORM_CONTROL_CLASS, FORM_HELP_TEXT_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import Field from "../../../ui/forms/Field";
import GroupChoiceField from "../groups/GroupChoiceField";
import InvitationLink from "./InvitationLink";

/**
 * Invites a person to DMW by email (administrators, F-11), with what they get once they
 * accept: an account role, the groups they join and, if chosen, a project and role (F133).
 * An administrator's invitation needs no approval. Into one project, the members section's
 * field invites instead (F15). DMW sends no mail yet: the form shows the acceptance link once,
 * for the inviter to send on.
 */
export default function InvitationForm({ onInvited }: { onInvited: () => void }) {
  const { t } = useTranslation();
  const fieldId = useId();
  const [email, setEmail] = useState("");
  const [accountRole, setAccountRole] = useState<AccountRole>("member");
  const [groups, setGroups] = useState<readonly string[]>([]);
  const [projectId, setProjectId] = useState("");
  const [projectRole, setProjectRole] = useState<ProjectRole>("contributor");
  const [issued, setIssued] = useState<IssuedInvitation | null>(null);
  const { state, submit } = useSubmission();
  // The groups this invitation may name, as the server says, for the project chosen or none.
  // While the offer loads the choice stays as it is and nothing is sent; once it is in, a group
  // chosen for another project falls away.
  const loadGroups = useCallback((signal: AbortSignal) => listInvitationGroups(projectId === "" ? null : projectId, signal), [projectId]);
  const { state: offer, reload: reloadOffer } = useLoad(loadGroups);
  const chosenGroups = offer.status === "loaded" ? groups.filter((id) => offer.value.some((group) => group.groupId === id)) : groups;
  const loadProjects = useCallback((signal: AbortSignal) => listProjects(signal), []);
  const { state: projects } = useLoad(loadProjects);
  // The installation's own project changes only through releases (F62).
  const offered = projects.status === "loaded" ? projects.value.filter((project) => !project.installationOwned) : [];

  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (offer.status !== "loaded") return;
    submit(async () => {
      setIssued(await invite({
        email: email.trim(),
        accountRole,
        membership: projectId === "" ? null : { projectId, role: projectRole },
        groups: chosenGroups,
      }));
      setEmail("");
      onInvited();
    });
  };

  return (
    <form onSubmit={handleSubmit} className={FORM_CARD_TIGHT_CLASS}>
      <div className="grid gap-3 sm:grid-cols-2">
        <Field id={`${fieldId}-email`} label={t("projects.invitation.email")}>
          {(control) => (
            <input {...control} type="email" className={FORM_CONTROL_CLASS} value={email} onChange={(event) => { setEmail(event.target.value); }} required />
          )}
        </Field>
        <Field id={`${fieldId}-account-role`} label={t("profile.accountRole")}>
          {(control) => (
            <select {...control} className={FORM_SELECT_CLASS} value={accountRole} onChange={(event) => { setAccountRole(event.target.value as AccountRole); }}>
              <option value="member">{t("profile.accountRoles.member")}</option>
              <option value="administrator">{t("profile.accountRoles.administrator")}</option>
            </select>
          )}
        </Field>
        <Field id={`${fieldId}-project`} label={t("projects.invitation.project")}>
          {(control) => (
            <select {...control} className={FORM_SELECT_CLASS} value={projectId} onChange={(event) => { setProjectId(event.target.value); }}>
              <option value="">{t("projects.invitation.noProject")}</option>
              {offered.map((project) => <option key={project.projectId} value={project.projectId}>{project.name}</option>)}
            </select>
          )}
        </Field>
        {projectId === "" ? null : (
          <Field id={`${fieldId}-project-role`} label={t("projects.invitation.role")}>
            {(control) => (
              <select {...control} className={FORM_SELECT_CLASS} value={projectRole} onChange={(event) => { setProjectRole(event.target.value as ProjectRole); }}>
                {PROJECT_ROLE_CHOICES.map((role) => <option key={role} value={role}>{t(`permissionHistory.roles.${role}`)}</option>)}
              </select>
            )}
          </Field>
        )}
      </div>
      <LoadStatus state={offer} loadingLabel={t("common.loading")} onRetry={reloadOffer} compact={true} />
      {offer.status === "loaded" ? (
        <GroupChoiceField legend={t("projects.invitation.groups")} none={t("administration.installation.serverKeyGroupsNone")}
          groupIds={chosenGroups} groups={offer.value} offered={null}
          onChange={setGroups} />
      ) : null}
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
      <AppButton type="submit" variant="primary" size="sm" disabled={state.status === "submitting" || email.trim() === "" || offer.status !== "loaded"}>
        {state.status === "submitting" ? t("login.pleaseWait") : t("projects.invitation.submit")}
      </AppButton>
      {issued !== null ? <InvitationLink issued={issued} /> : <p className={FORM_HELP_TEXT_CLASS}>{t("projects.invitation.noMail")}</p>}
    </form>
  );
}
