import React, { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { apiUrl } from "../config/api";
import AppButton from "../components/ui/AppButton";
import StatusMessage from "../components/ui/StatusMessage";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS } from "../components/ui/formStyles";

const ForgotPassword: React.FC = () => {
  const { t } = useTranslation();
  const [email, setEmail] = useState("");
  const [state, setState] = useState<"idle" | "sending" | "sent" | "error">("idle");
  const [msg, setMsg] = useState<string>("");

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setState("sending");
    setMsg("");
    try {
      const res = await fetch(apiUrl("/auth/password-reset/request"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email }),
        credentials: "include",
      });
      if (!res.ok) throw new Error(String(res.status));
      setState("sent");
      setMsg(t("forgot.sent"));
    } catch {
      setState("error");
      setMsg(t("forgot.failed"));
    }
  };

  return (
    <div className="app-surface-muted flex min-h-screen items-center justify-center p-6">
      <form onSubmit={submit} className="app-card w-full max-w-sm p-6 shadow-sm">
        <h1 className="app-title mb-3 text-xl font-semibold">{t("forgot.title")}</h1>
        <label className={FORM_LABEL_CLASS}>{t("forgot.email")}</label>
        <input
          type="email"
          className={`mb-3 ${FORM_CONTROL_CLASS}`}
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />
        <AppButton
          type="submit"
          disabled={state === "sending"}
          className="w-full"
          variant="primary"
        >
          {state === "sending" ? t("login.pleaseWait") : t("forgot.requestLink")}
        </AppButton>
        {msg ? (
          <StatusMessage tone={state === "error" ? "error" : "success"} className="mt-3">
            {msg}
          </StatusMessage>
        ) : null}
        <Link to="/login" className="app-link mt-4 inline-block text-sm underline">
          {t("forgot.back")}
        </Link>
      </form>
    </div>
  );
};

export default ForgotPassword;
