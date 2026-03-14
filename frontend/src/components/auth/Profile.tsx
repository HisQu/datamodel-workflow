import React, { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useAuth } from "../../auth/AuthContext";
import { apiUrl } from "../../config/api";
import AppButton from "../ui/AppButton";
import DefinitionListItem from "../ui/DefinitionListItem";
import StatusMessage from "../ui/StatusMessage";

type Me = { id: string; username: string; email: string; email_verified: boolean };
const PROFILE_NOT_LOGGED_IN_ERROR = "__profile_not_logged_in__";
const PROFILE_LOAD_FAILED_ERROR = "__profile_load_failed__";

interface ProfileProps {
  embedded?: boolean;
  backPath?: string;
}

const Profile: React.FC<ProfileProps> = ({ embedded = false, backPath = "/" }) => {
  const { t } = useTranslation();
  const { fetchJSON, logout, isAuthenticated, authInitialized } = useAuth();
  const [me, setMe] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<string | null>(null);
  const [resendState, setResendState] = useState<"idle" | "sending" | "sent" | "error">("idle");
  const [resendMsg, setResendMsg] = useState<string | null>(null);
  const navigate = useNavigate();
  const location = useLocation();

  useEffect(() => {
    if (!authInitialized) {
      return;
    }

    if (!isAuthenticated) {
      setLoading(false);
      setErr(PROFILE_NOT_LOGGED_IN_ERROR);
      return;
    }

    const run = async () => {
      try {
        const data = await fetchJSON<Me>(apiUrl("/auth/me"));
        setMe(data);
      } catch {
        setErr(PROFILE_LOAD_FAILED_ERROR);
      } finally {
        setLoading(false);
      }
    };

    void run();
  }, [fetchJSON, isAuthenticated, authInitialized]);

  const handleResend = async () => {
    if (!me) return;
    setResendState("sending");
    setResendMsg(null);
    try {
      await fetchJSON(apiUrl("/auth/verify-email/request"), {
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

  const shellClass = embedded
    ? "app-main h-full p-6"
    : "app-main flex min-h-screen items-center justify-center p-6";

  const cardClass = embedded
    ? "app-card w-full max-w-2xl p-6 shadow-sm"
    : "app-card w-full max-w-lg p-6 shadow";

  if (loading) {
    return (
      <div className={shellClass}>
        <div className="app-text-muted">{t("profile.loading")}</div>
      </div>
    );
  }

  if (err) {
    const errorMessage =
      err === PROFILE_NOT_LOGGED_IN_ERROR
        ? t("profile.notLoggedIn")
        : err === PROFILE_LOAD_FAILED_ERROR
        ? t("profile.loadFailed")
        : err;
    return (
      <div className={shellClass}>
        <div className="w-full max-w-lg">
          <StatusMessage tone="error">{errorMessage}</StatusMessage>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return (
      <div className={shellClass}>
        {t("profile.checkingAuth")}
      </div>
    );
  }

  if (!me) return null;

  return (
    <div className={shellClass}>
      <div className={cardClass}>
        <div className="mb-5 flex items-center justify-between gap-3">
          <h1 className="app-title text-xl font-semibold">{t("profile.title")}</h1>
          <AppButton onClick={handleLogout} variant="dangerSolid" size="sm">
            {t("profile.logout")}
          </AppButton>
        </div>

        <dl className="app-divide-y">
          <DefinitionListItem term={t("profile.username")}>
            {me.username}
          </DefinitionListItem>
          <DefinitionListItem term={t("profile.email")}>
            {me.email}
          </DefinitionListItem>
          <DefinitionListItem term={t("profile.status")}>
              {me.email_verified ? (
                <span className="app-chip app-chip-success inline-flex px-2 py-0.5 text-xs font-medium">
                  {t("profile.verified")}
                </span>
              ) : (
                <span className="app-chip app-chip-warning inline-flex px-2 py-0.5 text-xs font-medium">
                  {t("profile.unverified")}
                </span>
              )}
          </DefinitionListItem>
        </dl>

        {!me.email_verified && (
          <div className="mt-4">
            <AppButton
              onClick={handleResend}
              disabled={resendState === "sending" || resendState === "sent"}
              className="w-full"
              variant="secondary"
            >
              {resendState === "sending"
                ? t("profile.resendSending")
                : resendState === "sent"
                  ? t("profile.resendDone")
                  : t("profile.resendAction")}
            </AppButton>
            {resendMsg ? (
              <StatusMessage tone={resendState === "error" ? "error" : "success"} className="mt-3">
                {resendMsg}
              </StatusMessage>
            ) : null}
          </div>
        )}

        <div className="mt-6 flex items-center justify-between">
          <AppButton
            onClick={() =>
              navigate({
                pathname: backPath,
                search: location.search,
              })
            }
            variant="ghost"
            size="sm"
          >
            {t("profile.back")}
          </AppButton>
        </div>
      </div>
    </div>
  );
};

export default Profile;
