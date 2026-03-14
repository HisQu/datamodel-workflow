import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useAuth } from "../../auth/AuthContext";
import AppButton from "../ui/AppButton";
import AuthPageSwitcher from "../ui/AuthPageSwitcher";
import LanguageThemeControls from "../ui/LanguageThemeControls";
import StatusMessage from "../ui/StatusMessage";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS } from "../ui/formStyles";

const LoginForm: React.FC = () => {
  const { t } = useTranslation();
  const { login, register, isAuthenticated } = useAuth();
  const navigate = useNavigate();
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
      setErr(e?.message || t("login.failed"));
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

        <label className={FORM_LABEL_CLASS}>{t("login.password")}</label>
        <input
          type="password"
          className={`mb-3 ${FORM_CONTROL_CLASS}`}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoComplete={mode === "login" ? "current-password" : "new-password"}
          required
        />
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
