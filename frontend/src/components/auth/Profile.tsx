import React, { useEffect, useState } from "react";
import {
  CheckCircleIcon,
  ExclamationCircleIcon,
} from "@heroicons/react/20/solid";
import { CheckIcon, TrashIcon } from "@heroicons/react/24/outline";
import { useLocation, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useAuth } from "../../auth/AuthContext";
import { apiUrl } from "../../config/api";
import {
  API_PROVIDERS,
  ApiKeyValidationStatus,
  ApiProvider,
  emptyApiKeyStatuses,
  emptySessionProviderKeys,
  getApiKeyStatusStorageKey,
  getApiKeyStorageKey,
  notifySessionApiKeysChanged,
  readApiKeyStatus,
} from "../../utils/sessionApiKeys";
import AppButton from "../ui/AppButton";
import DefinitionListItem from "../ui/DefinitionListItem";
import StatusMessage from "../ui/StatusMessage";
import {
  FORM_CONTROL_CLASS,
  FORM_HELP_TEXT_CLASS,
  FORM_LABEL_WITH_SPACING_CLASS,
} from "../ui/formStyles";

type Me = {
  id: string;
  username: string;
  email: string;
  email_verified: boolean;
};

const PROFILE_NOT_LOGGED_IN_ERROR = "__profile_not_logged_in__";
const PROFILE_LOAD_FAILED_ERROR = "__profile_load_failed__";
type IssueReportState = "idle" | "sending" | "sent" | "error";

interface ProfileProps {
  embedded?: boolean;
  backPath?: string;
}

const Profile: React.FC<ProfileProps> = ({
  embedded = false,
  backPath = "/",
}) => {
  const { t } = useTranslation();
  const { fetchJSON, logout, isAuthenticated, authInitialized } = useAuth();
  const [me, setMe] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<string | null>(null);
  const [resendState, setResendState] = useState<
    "idle" | "sending" | "sent" | "error"
  >("idle");
  const [resendMsg, setResendMsg] = useState<string | null>(null);
  const [issueFormOpen, setIssueFormOpen] = useState(false);
  const [issueTitle, setIssueTitle] = useState("");
  const [issueBody, setIssueBody] = useState("");
  const [issueState, setIssueState] = useState<IssueReportState>("idle");
  const [issueMessage, setIssueMessage] = useState<string | null>(null);
  const [selectedProvider, setSelectedProvider] =
    useState<ApiProvider>("openai");
  const [apiKeyInput, setApiKeyInput] = useState("");
  const [sessionProviderKeys, setSessionProviderKeys] = useState<
    Record<ApiProvider, string>
  >(() => emptySessionProviderKeys());
  const [apiKeyStatuses, setApiKeyStatuses] = useState<
    Record<ApiProvider, ApiKeyValidationStatus>
  >(() => emptyApiKeyStatuses());
  const [apiKeyValidationState, setApiKeyValidationState] = useState<
    "idle" | "validating"
  >("idle");
  const [apiKeyMessage, setApiKeyMessage] = useState<string | null>(null);
  const [apiKeyMessageTone, setApiKeyMessageTone] = useState<
    "success" | "error"
  >("success");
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

  useEffect(() => {
    const storedKeys = emptySessionProviderKeys();
    const storedStatuses = emptyApiKeyStatuses();
    API_PROVIDERS.forEach((provider) => {
      storedKeys[provider.value] =
        window.sessionStorage.getItem(getApiKeyStorageKey(provider.value)) || "";
      storedStatuses[provider.value] = readApiKeyStatus(provider.value);
    });
    setSessionProviderKeys(storedKeys);
    setApiKeyStatuses(storedStatuses);
  }, []);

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
        error instanceof Error ? error.message : t("profile.issueReportFailed"),
      );
    }
  };

  const storedProviderKeys = API_PROVIDERS.filter(
    (provider) => sessionProviderKeys[provider.value],
  );
  const availableProviders = API_PROVIDERS.filter(
    (provider) => !sessionProviderKeys[provider.value],
  );
  const selectedProviderIsAvailable = availableProviders.some(
    (provider) => provider.value === selectedProvider,
  );
  const providerForNewKey =
    selectedProviderIsAvailable && availableProviders.length > 0
      ? selectedProvider
      : availableProviders[0]?.value;

  // Speichert den Key bewusst nur im Browser-Session-Storage, nicht auf dem Server.
  // Dadurch bleibt er nach einem Reload im selben Tab verfuegbar und verschwindet mit der Session.
  const handleApiKeySave = async () => {
    if (!providerForNewKey) {
      return;
    }

    const trimmedApiKey = apiKeyInput.trim();
    if (!trimmedApiKey) {
      setApiKeyMessage(t("profile.apiKeys.enterKeyFirst"));
      setApiKeyMessageTone("error");
      return;
    }

    setApiKeyValidationState("validating");
    setApiKeyMessage(null);

    try {
      const response = await fetchJSON<{
        success?: boolean;
        provider?: ApiProvider;
        valid?: boolean;
        available_model_count?: number;
        error?: string | null;
        message?: string | null;
      }>(apiUrl("/api/api-keys/validate"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          provider: providerForNewKey,
          api_key: trimmedApiKey,
        }),
      });
      if (!response.valid) {
        setApiKeyMessage(
          response.message ||
            t("profile.apiKeys.validationInvalid", {
              reason: t("profile.apiKeys.validationUnknownReason"),
            }),
        );
        setApiKeyMessageTone("error");
        return;
      }
    } catch (error) {
      setApiKeyMessage(
        t("profile.apiKeys.validationInvalid", {
          reason:
            error instanceof Error
              ? error.message
              : t("profile.apiKeys.validationUnknownReason"),
        }),
      );
      setApiKeyMessageTone("error");
      return;
    } finally {
      setApiKeyValidationState("idle");
    }

    window.sessionStorage.setItem(
      getApiKeyStorageKey(providerForNewKey),
      trimmedApiKey,
    );
    window.sessionStorage.setItem(
      getApiKeyStatusStorageKey(providerForNewKey),
      "valid",
    );
    notifySessionApiKeysChanged();

    setSessionProviderKeys((previous) => ({
      ...previous,
      [providerForNewKey]: trimmedApiKey,
    }));
    setApiKeyStatuses((previous) => ({
      ...previous,
      [providerForNewKey]: "valid",
    }));
    setApiKeyInput("");

    const nextProvider = availableProviders.find(
      (provider) => provider.value !== providerForNewKey,
    );
    if (nextProvider) {
      setSelectedProvider(nextProvider.value);
    }
    setApiKeyMessage(t("profile.apiKeys.validationValid"));
    setApiKeyMessageTone("success");
  };

  // Entfernt den Sitzungsstatus fuer einen Provider. Falls der Provider spaeter
  // erneut genutzt werden soll, erscheint er dadurch wieder im Eingabeformular.
  const handleApiKeyRemove = (provider: ApiProvider) => {
    window.sessionStorage.removeItem(getApiKeyStorageKey(provider));
    window.sessionStorage.removeItem(getApiKeyStatusStorageKey(provider));
    notifySessionApiKeysChanged();
    setSessionProviderKeys((previous) => ({
      ...previous,
      [provider]: "",
    }));
    setApiKeyStatuses((previous) => ({
      ...previous,
      [provider]: "not_checked",
    }));
    setSelectedProvider(provider);
    setApiKeyInput("");
    setApiKeyMessage(t("profile.apiKeys.sessionRemoved"));
    setApiKeyMessageTone("success");
  };

  const shellClass = embedded
    ? "app-main h-full p-6"
    : "app-main flex min-h-screen justify-center p-6";

  const contentClass =
    "grid w-full max-w-5xl grid-cols-1 items-start gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(320px,420px)]";

  const cardClass = embedded
    ? "app-card w-full p-6 shadow-sm"
    : "app-card w-full p-6 shadow";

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
    return <div className={shellClass}>{t("profile.checkingAuth")}</div>;
  }

  if (!me) return null;

  return (
    <div className={shellClass}>
      <div className={contentClass}>
        <div className={cardClass}>
          <div className="mb-5 flex items-center justify-between gap-3">
            <h1 className="app-title text-xl font-semibold">
              {t("profile.title")}
            </h1>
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
                <StatusMessage
                  tone={resendState === "error" ? "error" : "success"}
                  className="mt-3"
                >
                  {resendMsg}
                </StatusMessage>
              ) : null}
            </div>
          )}

          <div
            className="mt-6 border-t pt-5"
            style={{ borderColor: "var(--app-border)" }}
          >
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
                  <label
                    htmlFor="profile-issue-title"
                    className={FORM_LABEL_WITH_SPACING_CLASS}
                  >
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
                  <label
                    htmlFor="profile-issue-report"
                    className={FORM_LABEL_WITH_SPACING_CLASS}
                  >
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
                  <p className={FORM_HELP_TEXT_CLASS}>
                    {t("profile.issueBodyHelp")}
                  </p>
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
                    disabled={
                      issueState === "sending" ||
                      !issueTitle.trim() ||
                      !issueBody.trim()
                    }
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
        <div className={cardClass}>
          <div>
            <h2 className="app-title text-base font-semibold">
              {t("profile.apiKeys.title")}
            </h2>
            <p className="app-text-muted mt-1 text-sm">
              {t("profile.apiKeys.hint")}
            </p>
          </div>

          <div className="mt-4 space-y-4">
            {storedProviderKeys.length > 0 ? (
              <div className="space-y-2">
                {storedProviderKeys.map((provider) => (
                  <div
                    key={provider.value}
                    className="app-card-muted flex items-center justify-between gap-3 p-3"
                  >
                    <div className="flex min-w-0 items-center gap-2">
                      <p className="truncate text-sm font-semibold">
                        {provider.label}
                      </p>
                      <span className="app-text-muted inline-flex shrink-0 items-center">
                        {apiKeyStatuses[provider.value] === "valid" ? (
                          <CheckCircleIcon
                            className="h-4 w-4"
                            style={{ color: "var(--app-success)" }}
                            aria-label={t("profile.apiKeys.testStatusValid")}
                            title={t("profile.apiKeys.testStatusValid")}
                          />
                        ) : (
                          <ExclamationCircleIcon
                            className="h-4 w-4"
                            style={{ color: "var(--app-danger)" }}
                            aria-label={
                              apiKeyStatuses[provider.value] === "invalid"
                                ? t("profile.apiKeys.testStatusInvalid")
                                : t("profile.apiKeys.testStatusNotChecked")
                            }
                            title={
                              apiKeyStatuses[provider.value] === "invalid"
                                ? t("profile.apiKeys.testStatusInvalid")
                                : t("profile.apiKeys.testStatusNotChecked")
                            }
                          />
                        )}
                      </span>
                    </div>
                    <AppButton
                      onClick={() => handleApiKeyRemove(provider.value)}
                      variant="ghost"
                      size="xs"
                      aria-label={t("profile.apiKeys.removeProvider", {
                        provider: provider.label,
                      })}
                      title={t("profile.apiKeys.removeProvider", {
                        provider: provider.label,
                      })}
                    >
                      <TrashIcon className="h-4 w-4" aria-hidden="true" />
                    </AppButton>
                  </div>
                ))}
              </div>
            ) : (
              <p className="app-text-muted text-sm">
                {t("profile.apiKeys.noneStored")}
              </p>
            )}

            {availableProviders.length > 0 ? (
              <div
                className="space-y-3 border-t pt-4"
                style={{ borderColor: "var(--app-border)" }}
              >
                <div>
                  <label
                    htmlFor="profile-api-provider"
                    className={FORM_LABEL_WITH_SPACING_CLASS}
                  >
                    {t("profile.apiKeys.provider")}
                  </label>
                  <select
                    id="profile-api-provider"
                    value={providerForNewKey}
                    onChange={(event) => {
                      setSelectedProvider(event.target.value as ApiProvider);
                      setApiKeyMessage(null);
                    }}
                    className={FORM_CONTROL_CLASS}
                  >
                    {availableProviders.map((provider) => (
                      <option key={provider.value} value={provider.value}>
                        {provider.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label
                    htmlFor="profile-api-key"
                    className={FORM_LABEL_WITH_SPACING_CLASS}
                  >
                    {t("profile.apiKeys.apiKey")}
                  </label>
                  <input
                    id="profile-api-key"
                    type="password"
                    value={apiKeyInput}
                    onChange={(event) => setApiKeyInput(event.target.value)}
                    className={FORM_CONTROL_CLASS}
                    placeholder={t("profile.apiKeys.apiKeyPlaceholder")}
                  />
                </div>

                <div className="flex justify-end">
                  <AppButton
                    onClick={handleApiKeySave}
                    variant="primary"
                    size="sm"
                    disabled={
                      !apiKeyInput.trim() ||
                      apiKeyValidationState === "validating"
                    }
                    aria-label={t("profile.apiKeys.save")}
                    title={t("profile.apiKeys.save")}
                  >
                    {apiKeyValidationState === "validating" ? (
                      t("profile.apiKeys.validating")
                    ) : (
                      <CheckIcon className="h-4 w-4" aria-hidden="true" />
                    )}
                  </AppButton>
                </div>
              </div>
            ) : (
              <p className={FORM_HELP_TEXT_CLASS}>
                {t("profile.apiKeys.allProvidersStored")}
              </p>
            )}

            {apiKeyMessage ? (
              <StatusMessage tone={apiKeyMessageTone} className="mt-3">
                {apiKeyMessage}
              </StatusMessage>
            ) : null}
          </div>
        </div>
      </div>
    </div>
  );
};

export default Profile;
