import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";

const API_BASE = ["localhost", "127.0.0.1", "0.0.0.0"].includes(window.location.hostname)
  ? "http://localhost:8000"
  : "";

const ResetPassword: React.FC = () => {
  const { t } = useTranslation();
  const sp = new URLSearchParams(window.location.search);
  const navigate = useNavigate();
  const token = sp.get("token") || "";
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
        navigate("/");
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
      const res = await fetch(`${API_BASE}/auth/password-reset/confirm`, {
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
    navigate("/");
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-gray-50">
      <form onSubmit={submit} className="w-full max-w-sm rounded-xl border bg-white p-6 shadow">
        <h1 className="mb-3 text-xl font-semibold">{t("reset.title")}</h1>

        {state === "ok" ? (
          <div className="text-center">
            <div className="mb-4 text-green-600">
              <svg className="mx-auto mb-2 h-12 w-12" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
              </svg>
              {t("reset.successTitle")}
            </div>
            <p className="mb-4 text-sm text-gray-600">{msg}</p>
            <button
              type="button"
              onClick={handleLoginRedirect}
              className="w-full rounded bg-black px-3 py-2 text-white hover:opacity-90"
            >
              {t("reset.loginNow")}
            </button>
          </div>
        ) : (
          <>
            <input
              type="password"
              placeholder={t("reset.newPassword")}
              className="mb-3 w-full rounded border px-3 py-2"
              value={pwd}
              onChange={(e) => setPwd(e.target.value)}
              required
              disabled={state === "submitting"}
            />
            <input
              type="password"
              placeholder={t("reset.confirmPassword")}
              className="mb-3 w-full rounded border px-3 py-2"
              value={pwd2}
              onChange={(e) => setPwd2(e.target.value)}
              required
              disabled={state === "submitting"}
            />
            <button
              type="submit"
              disabled={state === "submitting" || !token}
              className="w-full rounded bg-black px-3 py-2 text-white hover:opacity-90 disabled:opacity-50"
            >
              {state === "submitting" ? t("login.pleaseWait") : t("reset.submit")}
            </button>
            {msg && (
              <div className={`mt-3 text-sm ${state === "error" ? "text-red-600" : "text-gray-700"}`}>
                {msg}
              </div>
            )}
            <a href="/" className="mt-4 inline-block text-sm text-blue-600 underline">
              {t("reset.backToLogin")}
            </a>
          </>
        )}
      </form>
    </div>
  );
};

export default ResetPassword;
