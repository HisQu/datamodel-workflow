import { useId, useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import type { AccountRole } from "../../../api/accountsApi";
import { invite, type IssuedInvitation } from "../../../api/invitationsApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import { FORM_CARD_TIGHT_CLASS, FORM_CONTROL_CLASS, FORM_HELP_TEXT_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import Field from "../../../ui/forms/Field";
import InvitationLink from "./InvitationLink";

/**
 * Invites a person to DMW by email, with an account role (administrators, F-11). Into a
 * project, the members section's one field invites instead (F15). DMW sends no mail yet: the
 * form shows the acceptance link once, for the inviter to send on.
 */
export default function InvitationForm() {
  const { t } = useTranslation();
  const fieldId = useId();
  const [email, setEmail] = useState("");
  const [accountRole, setAccountRole] = useState<AccountRole>("member");
  const [issued, setIssued] = useState<IssuedInvitation | null>(null);
  const { state, submit } = useSubmission();

  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    submit(async () => {
      setIssued(await invite({ email: email.trim(), accountRole, membership: null }));
      setEmail("");
    });
  };

  return (
    <form onSubmit={handleSubmit} className={FORM_CARD_TIGHT_CLASS}>
      <h3 className="app-title text-base font-semibold">{t("projects.invitation.titleWithoutProject")}</h3>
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
      {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
      <AppButton type="submit" variant="primary" size="sm" disabled={state.status === "submitting" || email.trim() === ""}>
        {state.status === "submitting" ? t("login.pleaseWait") : t("projects.invitation.submit")}
      </AppButton>
      {issued !== null ? <InvitationLink issued={issued} /> : <p className={FORM_HELP_TEXT_CLASS}>{t("projects.invitation.noMail")}</p>}
    </form>
  );
}
