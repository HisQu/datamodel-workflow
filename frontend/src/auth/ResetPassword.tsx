import React, { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { apiUrl } from "../config/api";
import AppButton from "../components/ui/AppButton";
import StatusMessage from "../components/ui/StatusMessage";
import { FORM_CONTROL_CLASS } from "../components/ui/formStyles";

const PASSWORD_MIN_LENGTH = 8;
const PASSWORD_MAX_LENGTH = 200;

const ResetPassword: React.FC = () => {
  const { t } = useTranslation();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const token = searchParams.get("token") || "";
  const [pwd, setPwd] = useState("");
  const [pwd2, setPwd2] = useState("");
  const [state, setState] = useState<"idle" | "submitting" | "ok" | "error">("idle");
  const [msg, setMsg] = useState("");

  useEffect(() => {
    if (!token) {
      setState("error");
      setMsg(t("reset.noToken"));
    }
  }, [token, t]);

  useEffect(() => {
    if (state === "ok") {
      const timer = setTimeout(() => {
        navigate("/login");
      }, 3000);
      return () => clearTimeout(timer);
    }
  }, [state, navigate]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (pwd !== pwd2) {
      setMsg(t("reset.passwordMismatch"));
      return;
    }
    setState("submitting");
    setMsg("");
    try {
      const res = await fetch(apiUrl("/auth/password-reset/confirm"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ token, new_password: pwd }),
      });
      if (!res.ok) throw new Error(String(res.status));
      setState("ok");
      setMsg(t("reset.successMessage"));
    } catch {
      setState("error");
      setMsg(t("reset.invalidToken"));
    }
  };

  const handleLoginRedirect = () => {
    navigate("/login");
  };

  return (
    <div className="app-surface-muted flex min-h-screen items-center justify-center p-6">
      <form onSubmit={submit} className="app-card w-full max-w-sm p-6 shadow-sm">
        <h1 className="app-title mb-3 text-xl font-semibold">{t("reset.title")}</h1>

        {state === "ok" ? (
          <div className="text-center">
            <div className="app-status-text-success mb-4">
              <svg className="mx-auto mb-2 h-12 w-12" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
              </svg>
              {t("reset.successTitle")}
            </div>
            <p className="app-text-muted mb-4 text-sm">{msg}</p>
            <AppButton
              type="button"
              onClick={handleLoginRedirect}
              className="w-full"
              variant="primary"
            >
              {t("reset.loginNow")}
            </AppButton>
          </div>
        ) : (
          <>
            <input
              type="password"
              placeholder={t("reset.newPassword")}
              className={`mb-1 ${FORM_CONTROL_CLASS}`}
              value={pwd}
              onChange={(e) => setPwd(e.target.value)}
              minLength={PASSWORD_MIN_LENGTH}
              maxLength={PASSWORD_MAX_LENGTH}
              required
              disabled={state === "submitting"}
            />
            <p className="app-text-muted mb-3 text-xs">
              {t("reset.passwordRequirement", { count: PASSWORD_MIN_LENGTH })}
            </p>
            <input
              type="password"
              placeholder={t("reset.confirmPassword")}
              className={`mb-3 ${FORM_CONTROL_CLASS}`}
              value={pwd2}
              onChange={(e) => setPwd2(e.target.value)}
              minLength={PASSWORD_MIN_LENGTH}
              maxLength={PASSWORD_MAX_LENGTH}
              required
              disabled={state === "submitting"}
            />
            <AppButton
              type="submit"
              disabled={state === "submitting" || !token}
              className="w-full"
              variant="primary"
            >
              {state === "submitting" ? t("login.pleaseWait") : t("reset.submit")}
            </AppButton>
            {msg ? (
              <StatusMessage tone={state === "error" ? "error" : "success"} className="mt-3">
                {msg}
              </StatusMessage>
            ) : null}
            <Link to="/login" className="app-link mt-4 inline-block text-sm underline">
              {t("reset.backToLogin")}
            </Link>
          </>
        )}
      </form>
    </div>
  );
};

export default ResetPassword;
