import { useEffect, useState, type SubmitEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link, useLocation, useNavigate } from "react-router";
import { registerAccount } from "../../api/accountsApi";
import { appPaths, HOME_PATH } from "../../app/appPaths";
import type { ReturnAfterSignIn } from "../../app/RequireSession";
import ErrorNotice from "../../errors/ErrorNotice";
import ComingInMilestone from "../../milestones/ComingInMilestone";
import { useSession } from "../../session/sessionContext";
import { useSubmission } from "../../shared/state/useSubmission";
import AppButton from "../../ui/buttons/AppButton";
import LanguageThemeControls from "../../ui/controls/LanguageThemeControls";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS } from "../../ui/styles/formStyles";
import AuthPageSwitcher from "./AuthPageSwitcher";
import { PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH } from "./passwordRules";

type LoginMode = "signIn" | "register";

function returnPathOf(state: unknown): string {
  const returnTo = (state as Partial<ReturnAfterSignIn> | null)?.returnTo;
  return typeof returnTo === "string" && returnTo.startsWith("/") ? returnTo : HOME_PATH;
}

export default function LoginForm() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const location = useLocation();
  const { session, signIn } = useSession();
  const { state: submission, submit } = useSubmission();
  const [mode, setMode] = useState<LoginMode>("signIn");
  const [login, setLogin] = useState("");
  const [password, setPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("");
  const returnPath = returnPathOf(location.state);
  const accountsUnavailable = session.status === "accountsUnavailable";
  const submitting = submission.status === "submitting";

  useEffect(() => {
    if (session.status === "signedIn") {
      void navigate(returnPath, { replace: true });
    }
  }, [navigate, returnPath, session.status]);

  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    submit(async () => {
      if (mode === "register") {
        await registerAccount({ displayName, email, password });
        await signIn({ login: email, password });
        return;
      }
      await signIn({ login, password });
    });
  };

  return (
    <div className="app-surface-muted app-auth-shell">
      <div className="app-auth-toolbar app-auth-panel-width">
        <AuthPageSwitcher to="/" direction="left" label={t("app.toLanding")} className="shrink-0" compact={true} />
        <LanguageThemeControls compact={true} showLabels={false} showSymbols={true} slim={true} subtle={true} layout="inline" />
      </div>
      <div className="app-auth-panel-wrap app-auth-panel-width">
        <form onSubmit={handleSubmit} className="app-card w-full p-6 shadow-sm">
          <h1 className="app-title mb-4 text-xl font-semibold">
            {mode === "signIn" ? t("login.title") : t("login.registerTitle")}
          </h1>

          {accountsUnavailable ? (
            <div className="mb-4 space-y-3">
              <ComingInMilestone feature="accounts" />
              <AppButton type="button" variant="primary" className="w-full" onClick={() => void navigate(returnPath)}>
                {t("login.continueWithoutAccount")}
              </AppButton>
            </div>
          ) : null}

          <fieldset disabled={accountsUnavailable || submitting}>
            {mode === "signIn" ? (
              <>
                <label htmlFor="login-name" className={FORM_LABEL_CLASS}>{t("login.emailOrUsername")}</label>
                <input
                  id="login-name"
                  className={`mb-3 ${FORM_CONTROL_CLASS}`}
                  value={login}
                  onChange={(event) => {
                    setLogin(event.target.value);
                  }}
                  autoComplete="username"
                  required
                />
              </>
            ) : (
              <>
                <label htmlFor="register-name" className={FORM_LABEL_CLASS}>{t("login.username")}</label>
                <input
                  id="register-name"
                  className={`mb-3 ${FORM_CONTROL_CLASS}`}
                  value={displayName}
                  onChange={(event) => {
                    setDisplayName(event.target.value);
                  }}
                  required
                />
                <label htmlFor="register-email" className={FORM_LABEL_CLASS}>{t("login.email")}</label>
                <input
                  id="register-email"
                  type="email"
                  className={`mb-3 ${FORM_CONTROL_CLASS}`}
                  value={email}
                  onChange={(event) => {
                    setEmail(event.target.value);
                  }}
                  autoComplete="email"
                  required
                />
              </>
            )}

            <label htmlFor="login-password" className={FORM_LABEL_CLASS}>{t("login.password")}</label>
            <input
              id="login-password"
              type="password"
              className={`${mode === "register" ? "mb-1" : "mb-3"} ${FORM_CONTROL_CLASS}`}
              value={password}
              onChange={(event) => {
                setPassword(event.target.value);
              }}
              autoComplete={mode === "signIn" ? "current-password" : "new-password"}
              minLength={mode === "register" ? PASSWORD_MIN_LENGTH : undefined}
              maxLength={mode === "register" ? PASSWORD_MAX_LENGTH : undefined}
              required
            />
            {mode === "register" ? (
              <p className="app-text-muted mb-3 text-xs">{t("login.passwordRequirement", { count: PASSWORD_MIN_LENGTH })}</p>
            ) : null}
            <div className="mb-3 text-right">
              <Link to={appPaths.forgotPassword()} className="app-link text-sm underline">
                {t("login.forgotPassword")}
              </Link>
            </div>

            {submission.status === "failed" ? <ErrorNotice error={submission.error} className="mb-3" /> : null}

            <AppButton type="submit" className="w-full" variant="primary">
              {submitting ? t("login.pleaseWait") : mode === "signIn" ? t("login.submit") : t("login.registerSubmit")}
            </AppButton>

            <div className="mt-4 text-sm">
              {mode === "signIn" ? t("login.noAccount") : t("login.hasAccount")}{" "}
              <button
                type="button"
                className="app-link underline"
                onClick={() => {
                  setMode(mode === "signIn" ? "register" : "signIn");
                }}
              >
                {mode === "signIn" ? t("login.registerNow") : t("login.backToLogin")}
              </button>
            </div>
          </fieldset>
        </form>
      </div>
    </div>
  );
}
