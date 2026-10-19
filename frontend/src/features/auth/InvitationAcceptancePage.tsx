import { useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import { useLocation, useNavigate } from "react-router";
import { acceptInvitation } from "../../api/accountsApi";
import { HOME_PATH } from "../../app/appPaths";
import ErrorNotice from "../../errors/ErrorNotice";
import { useSession } from "../../session/sessionContext";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import StatusMessage from "../../ui/feedback/StatusMessage";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS } from "../../ui/styles/formStyles";
import AuthCardPage from "./AuthCardPage";
import BackToSignInLink from "./BackToSignInLink";
import NewPasswordFields from "./NewPasswordFields";

/** The token may come in the fragment, `/invitation#token=…`, which browsers never send to a server. */
const TOKEN_FRAGMENT_PARAMETER = "token";

function tokenFromFragment(hash: string): string {
  return new URLSearchParams(hash.startsWith("#") ? hash.slice(1) : hash).get(TOKEN_FRAGMENT_PARAMETER) ?? "";
}

/**
 * `/invitation`: accept an invitation. It creates the account (and the project membership
 * the invitation names), then signs in. DMW sends no email in the MVP; the inviter passes
 * the token on.
 */
export default function InvitationAcceptancePage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const location = useLocation();
  const { signIn } = useSession();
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
      const account = await acceptInvitation({ acceptanceToken: acceptanceToken.trim(), displayName, password });
      await signIn({ email: account.email, password });
      await navigate(HOME_PATH, { replace: true });
    });
  };

  return (
    <AuthCardPage title={t("invitation.title")}>
      <p className="app-text-muted mb-4 text-sm">{t("invitation.intro")}</p>
      <form onSubmit={handleSubmit}>
        <fieldset disabled={state.status === "submitting"}>
          <label htmlFor="invitation-token" className={FORM_LABEL_CLASS}>{t("invitation.token")}</label>
          <input
            id="invitation-token"
            type="password"
            className={`mb-3 ${FORM_CONTROL_CLASS}`}
            value={acceptanceToken}
            onChange={(event) => {
              setAcceptanceToken(event.target.value);
            }}
            autoComplete="off"
            required
          />
          <label htmlFor="invitation-name" className={FORM_LABEL_CLASS}>{t("newAccount.displayName")}</label>
          <input
            id="invitation-name"
            className={`mb-3 ${FORM_CONTROL_CLASS}`}
            value={displayName}
            onChange={(event) => {
              setDisplayName(event.target.value);
            }}
            autoComplete="name"
            required
          />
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
      <BackToSignInLink />
    </AuthCardPage>
  );
}
