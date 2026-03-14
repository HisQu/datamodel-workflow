import React, { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router-dom";
import { apiUrl } from "../config/api";
import AppButton from "../components/ui/AppButton";

const VerifyEmail: React.FC = () => {
  const { t } = useTranslation();
  const [searchParams] = useSearchParams();
  const [status, setStatus] = useState<"pending" | "ok" | "error">("pending");
  const [message, setMessage] = useState(t("verify.wait"));

  useEffect(() => {
    const token = searchParams.get("token");
    if (!token) {
      setStatus("error");
      setMessage(t("verify.noToken"));
      return;
    }
    const run = async () => {
      try {
        const res = await fetch(apiUrl("/auth/verify-email/confirm"), {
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
  }, [searchParams, t]);

  return (
    <div className="app-surface-muted flex min-h-screen items-center justify-center p-6">
      <div className="app-card w-full max-w-md p-6 shadow-sm">
        <h1 className="app-title mb-2 text-xl font-semibold">{t("verify.title")}</h1>
        <p
          className={`mb-4 ${
            status === "error"
              ? "app-status-text-error"
              : status === "ok"
              ? "app-status-text-success"
              : "app-text-muted"
          }`}
        >
          {message}
        </p>
        <Link to="/login">
          <AppButton variant="primary">{t("verify.toApp")}</AppButton>
        </Link>
      </div>
    </div>
  );
};

export default VerifyEmail;
