import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useAuth } from "../auth/AuthContext";

const API_BASE = ["localhost", "127.0.0.1", "0.0.0.0"].includes(window.location.hostname)
  ? "http://localhost:8000"
  : "";

type Me = { id: string; username: string; email: string; email_verified: boolean };

const Profile: React.FC = () => {
  const { t } = useTranslation();
  const { fetchJSON, logout, isAuthenticated, authInitialized } = useAuth();
  const [me, setMe] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<string | null>(null);
  const [resendState, setResendState] = useState<"idle" | "sending" | "sent" | "error">("idle");
  const [resendMsg, setResendMsg] = useState<string | null>(null);
  const navigate = useNavigate();

  useEffect(() => {
    if (!authInitialized) {
      return;
    }

    if (!isAuthenticated) {
      setLoading(false);
      setErr(t("profile.notLoggedIn"));
      return;
    }

    const run = async () => {
      try {
        const data = await fetchJSON<Me>(`${API_BASE}/auth/me`);
        setMe(data);
      } catch {
        setErr(t("profile.loadFailed"));
      } finally {
        setLoading(false);
      }
    };

    void run();
  }, [fetchJSON, isAuthenticated, authInitialized, t]);

  const handleResend = async () => {
    if (!me) return;
    setResendState("sending");
    setResendMsg(null);
    try {
      await fetchJSON(`${API_BASE}/auth/verify-email/request`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: me.email }),
      });
      setResendState("sent");
      setResendMsg(t("profile.resendSent"));
    } catch {
      setResendState("error");
      setResendMsg(t("profile.resendFailed"));
    }
  };

  const handleLogout = async () => {
    try {
      await logout();
    } finally {
      navigate("/login");
    }
  };

  if (loading) {
    return <div className="flex min-h-screen items-center justify-center text-gray-600">{t("profile.loading")}</div>;
  }

  if (err) {
    return <div className="flex min-h-screen items-center justify-center text-red-600">{err}</div>;
  }

  if (!isAuthenticated) {
    return (
      <div className="flex min-h-screen items-center justify-center text-gray-600">
        {t("profile.checkingAuth")}
      </div>
    );
  }

  if (!me) return null;

  return (
    <div className="flex min-h-screen items-center justify-center bg-gray-50">
      <div className="w-full max-w-lg rounded-xl border bg-white p-6 shadow">
        <h1 className="mb-4 text-xl font-semibold">{t("profile.title")}</h1>

        <div className="space-y-2 text-sm">
          <div>
            <span className="font-medium">{t("profile.username")}:</span> {me.username}
          </div>
          <div>
            <span className="font-medium">{t("profile.email")}:</span> {me.email}
          </div>
          <div>
            <span className="font-medium">{t("profile.status")}:</span>{" "}
            {me.email_verified ? (
              <span className="inline-block rounded bg-green-100 px-2 py-0.5 text-green-700">
                {t("profile.verified")}
              </span>
            ) : (
              <span className="inline-block rounded bg-amber-100 px-2 py-0.5 text-amber-700">
                {t("profile.unverified")}
              </span>
            )}
          </div>
        </div>

        {!me.email_verified && (
          <div className="mt-4">
            <button
              onClick={handleResend}
              disabled={resendState === "sending" || resendState === "sent"}
              className="w-full rounded bg-amber-600 px-3 py-2 text-white hover:bg-amber-700 disabled:opacity-60"
            >
              {resendState === "sending"
                ? t("profile.resendSending")
                : resendState === "sent"
                  ? t("profile.resendDone")
                  : t("profile.resendAction")}
            </button>
            {resendMsg && (
              <div className={`mt-2 text-sm ${resendState === "error" ? "text-red-600" : "text-gray-700"}`}>
                {resendMsg}
              </div>
            )}
          </div>
        )}

        <div className="mt-6 flex items-center justify-between">
          <a href="/" className="text-sm text-blue-600 underline">
            {t("profile.back")}
          </a>
          <button onClick={handleLogout} className="rounded bg-red-600 px-3 py-2 text-white hover:bg-red-700">
            {t("profile.logout")}
          </button>
        </div>
      </div>
    </div>
  );
};

export default Profile;
