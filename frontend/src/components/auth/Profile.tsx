import React, { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useAuth } from "../../auth/AuthContext";
import { apiUrl } from "../../config/api";
import AppButton from "../ui/AppButton";
import DefinitionListItem from "../ui/DefinitionListItem";
import StatusMessage from "../ui/StatusMessage";
import ConnectionsPanel from "./ConnectionsPanel";
import LocalRunnerPanel from "./LocalRunnerPanel";
import AccountPortrait from "./AccountPortrait";
import {
  FORM_CONTROL_CLASS,
  FORM_HELP_TEXT_CLASS,
  FORM_LABEL_WITH_SPACING_CLASS,
} from "../ui/formStyles";

type IssueReportState = "idle" | "sending" | "sent" | "error";
const portraitErrorKeys: Record<string, string> = {
  portrait_upload_too_large: "profile.portraitTooLarge",
  portrait_dimensions_too_large: "profile.portraitTooLarge",
  portrait_thumbnail_too_large: "profile.portraitTooLarge",
  portrait_image_invalid: "profile.portraitInvalid",
  portrait_file_required: "profile.portraitRequired",
};

interface ProfileProps {
  embedded?: boolean;
  backPath?: string;
}

const Profile: React.FC<ProfileProps> = ({ embedded = false, backPath = "/" }) => {
  const { t } = useTranslation();
  const { fetchJSON, logout, isAuthenticated, authInitialized, userId, account: me,
    accountLoadFailed, savePortrait, removePortrait } = useAuth();
  const [portraitBusy, setPortraitBusy] = useState(false);
  const [portraitError, setPortraitError] = useState<string | null>(null);
  const portraitOwnerRef = useRef(userId);
  portraitOwnerRef.current = userId;
  const [resendState, setResendState] = useState<"idle" | "sending" | "sent" | "error">("idle");
  const [resendMsg, setResendMsg] = useState<string | null>(null);
  const [issueFormOpen, setIssueFormOpen] = useState(false);
  const [issueTitle, setIssueTitle] = useState("");
  const [issueBody, setIssueBody] = useState("");
  const [issueState, setIssueState] = useState<IssueReportState>("idle");
  const [issueMessage, setIssueMessage] = useState<string | null>(null);
  const navigate = useNavigate();
  const location = useLocation();
  const portraitMessage = (error: unknown, fallback: string) => {
    if (!(error instanceof Error)) return t(fallback);
    const detail = error.message.replace(/^HTTP \d+: /, "");
    return portraitErrorKeys[detail] ? t(portraitErrorKeys[detail]) : error.message;
  };

  useEffect(() => {
    setPortraitBusy(false); setPortraitError(null);
    setIssueFormOpen(false); setIssueTitle(""); setIssueBody(""); setIssueMessage(null);
  }, [userId]);

  const handlePortraitUpload = async (file: File | undefined) => {
    if (!file) return;
    const owner = userId;
    setPortraitBusy(true); setPortraitError(null);
    try { await savePortrait(file); }
    catch (error) { if (portraitOwnerRef.current === owner) setPortraitError(
      portraitMessage(error, "profile.portraitSaveFailed")); }
    finally { if (portraitOwnerRef.current === owner) setPortraitBusy(false); }
  };
  const handlePortraitRemove = async () => {
    const owner = userId;
    setPortraitBusy(true); setPortraitError(null);
    try { await removePortrait(); }
    catch (error) { if (portraitOwnerRef.current === owner) setPortraitError(
      portraitMessage(error, "profile.portraitRemoveFailed")); }
    finally { if (portraitOwnerRef.current === owner) setPortraitBusy(false); }
  };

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

  const handleIssueSubmit = async () => {
    const title = issueTitle.trim();
    const body = issueBody.trim();
    if (!title) {
      setIssueState("error");
      setIssueMessage(t("profile.issueTitleRequired"));
      return;
    }

    if (!body) {
      setIssueState("error");
      setIssueMessage(t("profile.issueBodyRequired"));
      return;
    }

    setIssueState("sending");
    setIssueMessage(null);
    try {
      const response = await fetchJSON<{
        success?: boolean;
        message?: string;
        issue_url?: string;
      }>(apiUrl("/api/issues/report"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title,
          body,
        }),
      });

      setIssueState("sent");
      setIssueTitle("");
      setIssueBody("");
      setIssueMessage(response.message || t("profile.issueReportSent"));
    } catch (error) {
      setIssueState("error");
      setIssueMessage(
        error instanceof Error ? error.message : t("profile.issueReportFailed")
      );
    }
  };

  const shellClass = embedded
    ? "app-main h-full p-6"
    : "app-main flex min-h-screen items-center justify-center p-6";

  const cardClass = embedded
    ? "app-card w-full max-w-2xl p-6 shadow-sm"
    : "app-card w-full max-w-lg p-6 shadow";

  if (!authInitialized || (isAuthenticated && !me && !accountLoadFailed)) {
    return (
      <div className={shellClass}>
        <div className="app-text-muted">{t("profile.loading")}</div>
      </div>
    );
  }

  if (!isAuthenticated || accountLoadFailed) {
    return (
      <div className={shellClass}>
        <div className="w-full max-w-lg">
          <StatusMessage tone="error">{t(!isAuthenticated ? "profile.notLoggedIn" : "profile.loadFailed")}</StatusMessage>
        </div>
      </div>
    );
  }

  if (!me || (userId && me.id !== userId)) return null;

  return (
    <div className={shellClass}>
      <div className={cardClass}>
        <div className="mb-5 flex items-center justify-between gap-3">
          <h1 className="app-title text-xl font-semibold">{t("profile.title")}</h1>
          <AppButton onClick={handleLogout} variant="dangerSolid" size="sm">
            {t("profile.logout")}
          </AppButton>
        </div>

        <div className="mb-4 flex items-center gap-4">
          <AccountPortrait src={me.portrait_data_url} username={me.username} large
            alt={t("profile.portraitAlt", { username: me.username })} />
          <div className="space-y-2">
            <label className={FORM_LABEL_WITH_SPACING_CLASS} htmlFor="profile-portrait">
              {t("profile.portraitUpload")}</label>
            <input id="profile-portrait" type="file" accept="image/jpeg,image/png,image/webp"
              disabled={portraitBusy} onChange={event => {
                const file = event.currentTarget.files?.[0];
                event.currentTarget.value = "";
                void handlePortraitUpload(file);
              }} />
            {me.portrait_data_url && <AppButton size="sm" variant="danger" disabled={portraitBusy}
              onClick={() => void handlePortraitRemove()}>{t("profile.portraitRemove")}</AppButton>}
          </div>
        </div>
        {portraitBusy && <p role="status" className="app-text-muted text-sm">{t("profile.portraitSaving")}</p>}
        {portraitError && <StatusMessage tone="error" className="mb-3">{portraitError}</StatusMessage>}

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

        <ConnectionsPanel key={me.id} ownerId={me.id} fetchJSON={fetchJSON} />
        <LocalRunnerPanel key={`runner-${me.id}`} ownerId={me.id} fetchJSON={fetchJSON} />

        <div className="mt-6 border-t pt-5" style={{ borderColor: "var(--app-border)" }}>
          <div className="flex items-center justify-between gap-3">
            <div>
              <h2 className="app-title text-base font-semibold">
                {t("profile.issueReportTitle")}
              </h2>
              <p className="app-text-muted mt-1 text-sm">
                {t("profile.issueReportHint")}
              </p>
            </div>
            <AppButton
              onClick={() => {
                setIssueFormOpen((open) => !open);
                setIssueMessage(null);
                setIssueState("idle");
              }}
              variant="secondary"
              size="sm"
            >
              {t("profile.reportIssue")}
            </AppButton>
          </div>

          {issueFormOpen ? (
            <div className="mt-4 space-y-3">
              <div>
                <label htmlFor="profile-issue-title" className={FORM_LABEL_WITH_SPACING_CLASS}>
                  {t("profile.issueTitleLabel")}
                </label>
                <input
                  id="profile-issue-title"
                  type="text"
                  value={issueTitle}
                  onChange={(event) => setIssueTitle(event.target.value)}
                  maxLength={120}
                  className={FORM_CONTROL_CLASS}
                  placeholder={t("profile.issueTitlePlaceholder")}
                  disabled={issueState === "sending"}
                />
              </div>
              <div>
                <label htmlFor="profile-issue-report" className={FORM_LABEL_WITH_SPACING_CLASS}>
                  {t("profile.issueBodyLabel")}
                </label>
                <textarea
                  id="profile-issue-report"
                  value={issueBody}
                  onChange={(event) => setIssueBody(event.target.value)}
                  rows={7}
                  className={FORM_CONTROL_CLASS}
                  placeholder={t("profile.issueBodyPlaceholder")}
                  disabled={issueState === "sending"}
                />
                <p className={FORM_HELP_TEXT_CLASS}>{t("profile.issueBodyHelp")}</p>
              </div>
              <div className="flex justify-end gap-2">
                <AppButton
                  onClick={() => {
                    setIssueFormOpen(false);
                    setIssueTitle("");
                    setIssueBody("");
                    setIssueMessage(null);
                    setIssueState("idle");
                  }}
                  variant="ghost"
                  size="sm"
                  disabled={issueState === "sending"}
                >
                  {t("common.cancel")}
                </AppButton>
                <AppButton
                  onClick={handleIssueSubmit}
                  variant="primary"
                  size="sm"
                  disabled={issueState === "sending" || !issueTitle.trim() || !issueBody.trim()}
                >
                  {issueState === "sending"
                    ? t("profile.issueReportSending")
                    : t("profile.issueReportSubmit")}
                </AppButton>
              </div>
            </div>
          ) : null}

          {issueMessage ? (
            <StatusMessage
              tone={issueState === "error" ? "error" : "success"}
              className="mt-3"
            >
              {issueMessage}
            </StatusMessage>
          ) : null}
        </div>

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
