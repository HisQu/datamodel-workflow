import { useId, useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import type { AccountRole } from "../../../api/accountsApi";
import { invitationLink, invite, type IssuedInvitation } from "../../../api/invitationsApi";
import { PROJECT_ROLE_CHOICES, type ProjectRole } from "../../../api/projectsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import CopyReference from "../../../ui/content/CopyReference";
import { FORM_CARD_TIGHT_CLASS, FORM_CONTROL_CLASS, FORM_HELP_TEXT_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import Field from "../../../ui/forms/Field";

interface InvitationFormProps {
  /** Invite into this project, with a project role; `null` invites to DMW only (administrators). */
  readonly projectId: string | null;
  /** The project's role for new members (ST-1), preselected. */
  readonly initialProjectRole?: ProjectRole;
}

/**
 * Invites a person by email (F-11). Into a project, the inviter picks the project role;
 * without one, an administrator picks the account role. DMW sends no mail yet: the form
 * shows the acceptance link once, for the inviter to send on.
 */
export default function InvitationForm({ projectId, initialProjectRole = "contributor" }: InvitationFormProps) {
  const { t, i18n } = useTranslation();
  const fieldId = useId();
  const [email, setEmail] = useState("");
  const [projectRole, setProjectRole] = useState<ProjectRole>(initialProjectRole);
  // A changed project default preselects anew; an issued link, shown only once, stays.
  const [shownDefault, setShownDefault] = useState(initialProjectRole);
  if (shownDefault !== initialProjectRole) {
    setShownDefault(initialProjectRole);
    setProjectRole(initialProjectRole);
  }
  const [accountRole, setAccountRole] = useState<AccountRole>("member");
  const [issued, setIssued] = useState<IssuedInvitation | null>(null);
  const { state, submit } = useSubmission();

  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    submit(async () => {
      setIssued(
        await invite({
          email: email.trim(),
          accountRole: projectId === null ? accountRole : "member",
          membership: projectId === null ? null : { projectId, role: projectRole },
        }),
      );
      setEmail("");
    });
  };

  return (
    <form onSubmit={handleSubmit} className={FORM_CARD_TIGHT_CLASS}>
      <h3 className="app-title text-base font-semibold">
        {t(projectId === null ? "projects.invitation.titleWithoutProject" : "projects.invitation.title")}
      </h3>
      <div>
        <Field id={`${fieldId}-email`} label={t("projects.invitation.email")}>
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
      {projectId === null ? (
        <div>
          <Field id={`${fieldId}-account-role`} label={t("profile.accountRole")}>
            {(control) => (
              <select
                {...control}
                className={FORM_SELECT_CLASS}
                value={accountRole}
                onChange={(event) => { setAccountRole(event.target.value as AccountRole); }}
              >
                <option value="member">{t("profile.accountRoles.member")}</option>
                <option value="administrator">{t("profile.accountRoles.administrator")}</option>
              </select>
            )}
          </Field>
        </div>
      ) : (
        <div>
          <Field id={`${fieldId}-project-role`} label={t("projects.members.role")}>
            {(control) => (
              <select
                {...control}
                className={FORM_SELECT_CLASS}
                value={projectRole}
                onChange={(event) => { setProjectRole(event.target.value as ProjectRole); }}
              >
                {PROJECT_ROLE_CHOICES.map((role) => (
                  <option key={role} value={role}>{t(`permissionHistory.roles.${role}`)}</option>
                ))}
              </select>
            )}
          </Field>
        </div>
      )}
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
      <AppButton type="submit" variant="primary" size="sm" disabled={state.status === "submitting" || email.trim() === ""}>
        {state.status === "submitting" ? t("login.pleaseWait") : t("projects.invitation.submit")}
      </AppButton>
      {issued !== null ? (
        <InvitationLink issued={issued} language={i18n.language} />
      ) : (
        <p className={FORM_HELP_TEXT_CLASS}>{t("projects.invitation.noMail")}</p>
      )}
    </form>
  );
}

function InvitationLink({ issued, language }: { issued: IssuedInvitation; language: string }) {
  const { t } = useTranslation();
  const link = invitationLink(issued.acceptanceToken, window.location.origin);
  return (
    <div className="app-card-muted space-y-2 p-3 text-sm" role="status">
      <p>{t("projects.invitation.issued", { email: issued.email, expiresAt: formatDateTime(issued.expiresAt, language) })}</p>
      <div className="flex items-center gap-2">
        <input className={FORM_CONTROL_CLASS} value={link} readOnly aria-label={t("projects.invitation.link")} onFocus={(event) => { event.target.select(); }} />
        <CopyReference value={link} label={t("projects.invitation.copyLink")} />
      </div>
      <p className={FORM_HELP_TEXT_CLASS}>{t("projects.invitation.shownOnce")}</p>
    </div>
  );
}
