import React, { useEffect, useState } from "react";
import { Link, useNavigate, useLocation } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useAuth } from "../../auth/AuthContext";
import AppButton from "../ui/AppButton";
import AuthPageSwitcher from "../ui/AuthPageSwitcher";
import LanguageThemeControls from "../ui/LanguageThemeControls";
import StatusMessage from "../ui/StatusMessage";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS } from "../ui/formStyles";
import { ApiError } from "../../utils/apiError";
import { ModalShell } from "../ui";

const PASSWORD_MIN_LENGTH = 8;
const PASSWORD_MAX_LENGTH = 200;

const LoginForm: React.FC = () => {
  const { t } = useTranslation();
  const { login, logout, register, isAuthenticated } = useAuth();
  const [authDialogOpen, setAuthDialogOpen] = useState(false);
  const [authDialogMsg, setAuthDialogMsg] = useState("");
  const navigate = useNavigate();
  const location = useLocation();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [loginField, setLoginField] = useState("");
  const [password, setPassword] = useState("");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);


  useEffect(() => {
    if (isAuthenticated) {
      navigate("/app");
    }
  }, [isAuthenticated, navigate]);

  useEffect(() => {
  if (location.pathname !== "/login") {
      setErr(null);
    }
  }, [location.pathname]);
  

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    setLoading(true);
    try {
      if (mode === "login") {
        await login(loginField, password);
      } else {
        await register(username, email, password);
        await login(email || username, password);
      }
    } catch (e: any) {
      if (e instanceof ApiError && e.status === 403) {
        await logout(); // prevent auto refresh from keeping user in "logged in but unauthorized" state
        setAuthDialogMsg(t("backendMessages.auth.account_not_authorized"));
        setAuthDialogOpen(true);
        return;
      }
      setErr(e instanceof Error ? e.message : t("login.failed"));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="app-surface-muted app-auth-shell">
      <div className="app-auth-toolbar app-auth-panel-width">
        <AuthPageSwitcher
          to="/"
          direction="left"
          label={t("app.toLanding")}
          className="shrink-0"
          compact={true}
        />
        <LanguageThemeControls
          compact={true}
          showLabels={false}
          showSymbols={true}
          slim={true}
          subtle={true}
          layout="inline"
        />
      </div>
      <div className="app-auth-panel-wrap app-auth-panel-width">
      <form onSubmit={onSubmit} className="app-card w-full p-6 shadow-sm">
        <h1 className="app-title mb-4 text-xl font-semibold">
          {mode === "login" ? t("login.title") : t("login.registerTitle")}
        </h1>

        {mode === "login" ? (
          <>
            <label className={FORM_LABEL_CLASS}>{t("login.emailOrUsername")}</label>
            <input
              className={`mb-3 ${FORM_CONTROL_CLASS}`}
              value={loginField}
              onChange={(e) => setLoginField(e.target.value)}
              autoComplete="username"
              required
            />
          </>
        ) : (
          <>
            <label className={FORM_LABEL_CLASS}>{t("login.username")}</label>
            <input
              className={`mb-3 ${FORM_CONTROL_CLASS}`}
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
            />
            <label className={FORM_LABEL_CLASS}>{t("login.email")}</label>
            <input
              type="email"
              className={`mb-3 ${FORM_CONTROL_CLASS}`}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </>
        )}
        {authDialogOpen ? (
          <ModalShell
            title={t("login.failed")}
            onClose={() => setAuthDialogOpen(false)}
            size="md"
            footer={
              <div className="flex justify-end gap-2">
                <AppButton variant="secondary" onClick={() => { setAuthDialogOpen(false); navigate("/"); }}>
                  {t("app.toLanding")}
                </AppButton>
                <AppButton variant="primary" onClick={() => setAuthDialogOpen(false)}>
                  {t("common.close")}
                </AppButton>
              </div>
            }
          >
            <p className="app-text-muted">{authDialogMsg}</p>
          </ModalShell>
        ) : null}

        <label className={FORM_LABEL_CLASS}>{t("login.password")}</label>
        <input
          type="password"
          className={`${mode === "register" ? "mb-1" : "mb-3"} ${FORM_CONTROL_CLASS}`}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoComplete={mode === "login" ? "current-password" : "new-password"}
          minLength={mode === "register" ? PASSWORD_MIN_LENGTH : undefined}
          maxLength={mode === "register" ? PASSWORD_MAX_LENGTH : undefined}
          required
        />
        {mode === "register" ? (
          <p className="app-text-muted mb-3 text-xs">
            {t("login.passwordRequirement", { count: PASSWORD_MIN_LENGTH })}
          </p>
        ) : null}
        <div className="mb-3 text-right">
          <Link to="/forgot" className="app-link text-sm underline">
            {t("login.forgotPassword")}
          </Link>
        </div>

        {err ? (
          <StatusMessage tone="error" className="mb-3">
            {err}
          </StatusMessage>
        ) : null}

        <AppButton
          type="submit"
          disabled={loading}
          className="w-full"
          variant="primary"
        >
          {loading
            ? t("login.pleaseWait")
            : mode === "login"
              ? t("login.submit")
              : t("login.registerSubmit")}
        </AppButton>

        <div className="mt-4 text-sm">
          {mode === "login" ? (
            <span>
              {t("login.noAccount")} {" "}
              <button
                type="button"
                className="app-link underline"
                onClick={() => setMode("register")}
              >
                {t("login.registerNow")}
              </button>
            </span>
          ) : (
            <span>
              {t("login.hasAccount")} {" "}
              <button
                type="button"
                className="app-link underline"
                onClick={() => setMode("login")}
              >
                {t("login.backToLogin")}
              </button>
            </span>
          )}
        </div>
      </form>
      </div>
    </div>
  );
};

export default LoginForm;
