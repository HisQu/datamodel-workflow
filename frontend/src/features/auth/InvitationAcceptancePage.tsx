import { useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import { useLocation } from "react-router";
import { acceptInvitation } from "../../api/accountsApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import StatusMessage from "../../ui/feedback/StatusMessage";
import { FORM_CONTROL_CLASS } from "../../ui/styles/formStyles";
import AuthCardPage from "./AuthCardPage";
import BackToSignInLink from "./BackToSignInLink";
import NewPasswordFields from "./NewPasswordFields";
import Field from "../../ui/forms/Field";

/** The token may come in the fragment, `/invitation#token=…`, which browsers never send to a server. */
const TOKEN_FRAGMENT_PARAMETER = "token";

function tokenFromFragment(hash: string): string {
  return new URLSearchParams(hash.startsWith("#") ? hash.slice(1) : hash).get(TOKEN_FRAGMENT_PARAMETER) ?? "";
}

/**
 * `/invitation`: accept an invitation. It creates the account (and the project membership
 * the invitation names), then mails a verification link. The inviter passes the token on.
 */
export default function InvitationAcceptancePage() {
  const { t } = useTranslation();
  const location = useLocation();
  const { state, submit } = useSubmission();
  const [acceptanceToken, setAcceptanceToken] = useState(() => tokenFromFragment(location.hash));
  const [displayName, setDisplayName] = useState("");
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [mismatch, setMismatch] = useState(false);

  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (password !== confirmation) {
      setMismatch(true);
      return;
    }
    setMismatch(false);
    submit(async () => {
      await acceptInvitation({ acceptanceToken: acceptanceToken.trim(), displayName, password });
      setPassword("");
      setConfirmation("");
    });
  };

  return (
    <AuthCardPage title={t("invitation.title")}>
      <p className="app-text-muted mb-4 text-sm">{t("invitation.intro")}</p>
      {state.status === "succeeded" ? <StatusMessage tone="success">{t("invitation.checkEmail")}</StatusMessage> : (
      <form onSubmit={handleSubmit}>
        <fieldset disabled={state.status === "submitting"}>
          <Field id="invitation-token" label={t("invitation.token")}>
            {(control) => (
              <input
                {...control}
                type="password"
                className={`mb-3 ${FORM_CONTROL_CLASS}`}
                value={acceptanceToken}
                onChange={(event) => {
                  setAcceptanceToken(event.target.value);
                }}
                autoComplete="off"
                required
              />
            )}
          </Field>
          <Field id="invitation-name" label={t("newAccount.displayName")}>
            {(control) => (
              <input
                {...control}
                className={`mb-3 ${FORM_CONTROL_CLASS}`}
                value={displayName}
                onChange={(event) => {
                  setDisplayName(event.target.value);
                }}
                autoComplete="name"
                required
              />
            )}
          </Field>
          <NewPasswordFields
            idPrefix="invitation"
            password={password}
            confirmation={confirmation}
            onPasswordChange={setPassword}
            onConfirmationChange={setConfirmation}
          />
          {mismatch ? <StatusMessage tone="error" className="mb-3">{t("newAccount.passwordMismatch")}</StatusMessage> : null}
          {state.status === "failed" ? <ErrorNotice error={state.error} className="mb-3" /> : null}
          <AppButton type="submit" className="w-full" variant="primary">
            {state.status === "submitting" ? t("login.pleaseWait") : t("invitation.submit")}
          </AppButton>
        </fieldset>
      </form>
      )}
      <BackToSignInLink />
    </AuthCardPage>
  );
}
