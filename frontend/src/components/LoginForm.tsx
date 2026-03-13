import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useAuth } from "../auth/AuthContext";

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
    <div className="flex h-screen items-center justify-center bg-gray-50">
      <form onSubmit={onSubmit} className="w-full max-w-sm rounded-xl border bg-white p-6 shadow-sm">
        <h1 className="mb-4 text-xl font-semibold">
          {mode === "login" ? t("login.title") : t("login.registerTitle")}
        </h1>

        {mode === "login" ? (
          <>
            <label className="mb-1 block text-sm">{t("login.emailOrUsername")}</label>
            <input
              className="mb-3 w-full rounded border px-3 py-2"
              value={loginField}
              onChange={(e) => setLoginField(e.target.value)}
              autoComplete="username"
              required
            />
          </>
        ) : (
          <>
            <label className="mb-1 block text-sm">{t("login.username")}</label>
            <input
              className="mb-3 w-full rounded border px-3 py-2"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
            />
            <label className="mb-1 block text-sm">{t("login.email")}</label>
            <input
              type="email"
              className="mb-3 w-full rounded border px-3 py-2"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </>
        )}

        <label className="mb-1 block text-sm">{t("login.password")}</label>
        <input
          type="password"
          className="mb-3 w-full rounded border px-3 py-2"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoComplete={mode === "login" ? "current-password" : "new-password"}
          required
        />
        <div className="mb-3 text-right">
          <a href="/forgot" className="text-sm text-blue-600 underline">
            {t("login.forgotPassword")}
          </a>
        </div>

        {err && <div className="mb-3 text-sm text-red-600">{err}</div>}

        <button
          type="submit"
          disabled={loading}
          className="w-full rounded bg-black px-3 py-2 text-white hover:opacity-90 disabled:opacity-50"
        >
          {loading
            ? t("login.pleaseWait")
            : mode === "login"
              ? t("login.submit")
              : t("login.registerSubmit")}
        </button>

        <div className="mt-4 text-sm">
          {mode === "login" ? (
            <span>
              {t("login.noAccount")} {" "}
              <button
                type="button"
                className="text-blue-600 underline"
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
                className="text-blue-600 underline"
                onClick={() => setMode("login")}
              >
                {t("login.backToLogin")}
              </button>
            </span>
          )}
        </div>
      </form>
    </div>
  );
};

export default LoginForm;
