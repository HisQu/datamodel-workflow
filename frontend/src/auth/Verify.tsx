import React, { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

const API_BASE = ["localhost", "127.0.0.1", "0.0.0.0"].includes(window.location.hostname)
  ? "http://localhost:8000"
  : "";

const VerifyEmail: React.FC = () => {
  const { t } = useTranslation();
  const [status, setStatus] = useState<"pending" | "ok" | "error">("pending");
  const [message, setMessage] = useState(t("verify.wait"));

  useEffect(() => {
    const sp = new URLSearchParams(window.location.search);
    const token = sp.get("token");
    if (!token) {
      setStatus("error");
      setMessage(t("verify.noToken"));
      return;
    }
    const run = async () => {
      try {
        const res = await fetch(`${API_BASE}/auth/verify-email/confirm`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          credentials: "include",
          body: JSON.stringify({ token }),
        });
        if (!res.ok) {
          const txt = await res.text();
          throw new Error(txt || `HTTP ${res.status}`);
        }
        setStatus("ok");
        setMessage(t("verify.success"));
      } catch (e: any) {
        setStatus("error");
        setMessage(t("verify.invalid"));
        console.error(e);
      }
    };
    void run();
  }, [t]);

  return (
    <div className="flex min-h-screen items-center justify-center bg-gray-50">
      <div className="w-full max-w-md rounded-xl border bg-white p-6 shadow">
        <h1 className="mb-2 text-xl font-semibold">{t("verify.title")}</h1>
        <p
          className={`mb-4 ${
            status === "error" ? "text-red-600" : status === "ok" ? "text-green-600" : "text-gray-600"
          }`}
        >
          {message}
        </p>
        <a href="/" className="inline-block rounded bg-black px-4 py-2 text-white hover:opacity-90">
          {t("verify.toApp")}
        </a>
      </div>
    </div>
  );
};

export default VerifyEmail;
