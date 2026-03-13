import React, { useState } from "react";
import { useTranslation } from "react-i18next";

const API_BASE = ["localhost", "127.0.0.1", "0.0.0.0"].includes(window.location.hostname)
  ? "http://localhost:8000"
  : "";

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
      const res = await fetch(`${API_BASE}/auth/password-reset/request`, {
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
    <div className="flex min-h-screen items-center justify-center bg-gray-50">
      <form onSubmit={submit} className="w-full max-w-sm rounded-xl border bg-white p-6 shadow">
        <h1 className="mb-3 text-xl font-semibold">{t("forgot.title")}</h1>
        <label className="mb-1 block text-sm">{t("forgot.email")}</label>
        <input
          type="email"
          className="mb-3 w-full rounded border px-3 py-2"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />
        <button
          type="submit"
          disabled={state === "sending"}
          className="w-full rounded bg-black px-3 py-2 text-white hover:opacity-90 disabled:opacity-50"
        >
          {state === "sending" ? t("login.pleaseWait") : t("forgot.requestLink")}
        </button>
        {msg && (
          <div className={`mt-3 text-sm ${state === "error" ? "text-red-600" : "text-gray-700"}`}>
            {msg}
          </div>
        )}
        <a href="/" className="mt-4 inline-block text-sm text-blue-600 underline">
          {t("forgot.back")}
        </a>
      </form>
    </div>
  );
};

export default ForgotPassword;
