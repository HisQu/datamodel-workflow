import React, { useState } from "react";
import {
  CheckCircleIcon,
  ExclamationCircleIcon,
} from "@heroicons/react/20/solid";
import { CheckIcon, TrashIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import { apiUrl } from "../../config/api";
import { useAuth } from "../../auth/AuthContext";
import { useUserSecrets } from "../../hooks/useUserSecrets";
import {
  API_PROVIDERS,
  ApiProvider,
  notifyUserSecretsChanged,
  UserSecretMetadata,
} from "../../utils/userSecrets";
import AppButton from "../ui/AppButton";
import StatusMessage from "../ui/StatusMessage";
import {
  FORM_CONTROL_CLASS,
  FORM_HELP_TEXT_CLASS,
  FORM_LABEL_WITH_SPACING_CLASS,
} from "../ui/formStyles";

interface ApiKeySettingsProps {
  className: string;
}

export default function ApiKeySettings({ className }: ApiKeySettingsProps) {
  const { t } = useTranslation();
  const { fetchJSON } = useAuth();
  const { secrets: storedSecrets, setSecrets: setStoredSecrets } = useUserSecrets();
  const [selectedProvider, setSelectedProvider] =
    useState<ApiProvider>("openai");
  const [apiKeyInput, setApiKeyInput] = useState("");
  const [validationState, setValidationState] = useState<"idle" | "validating">(
    "idle",
  );
  const [message, setMessage] = useState<string | null>(null);
  const [messageTone, setMessageTone] = useState<"success" | "error">("success");

  const storedProviders = storedSecrets
    .map((secret) => ({
      ...secret,
      label:
        API_PROVIDERS.find((provider) => provider.value === secret.provider)
          ?.label || secret.provider,
    }))
    .sort((left, right) => left.label.localeCompare(right.label));
  const availableProviders = API_PROVIDERS.filter(
    (provider) => !storedSecrets.some((secret) => secret.provider === provider.value),
  );
  const providerForNewKey = availableProviders.some(
    (provider) => provider.value === selectedProvider,
  )
    ? selectedProvider
    : availableProviders[0]?.value;

  const handleSave = async () => {
    if (!providerForNewKey) return;

    const apiKey = apiKeyInput.trim();
    if (!apiKey) {
      setMessage(t("profile.apiKeys.enterKeyFirst"));
      setMessageTone("error");
      return;
    }

    setValidationState("validating");
    setMessage(null);
    try {
      const response = await fetchJSON<{
        success?: boolean;
        error?: string | null;
        secret?: UserSecretMetadata;
      }>(apiUrl(`/api/user-secrets/${providerForNewKey}`), {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ api_key: apiKey }),
      });
      if (!response.success || !response.secret) {
        setMessage(
          t("profile.apiKeys.validationInvalid", {
            reason: response.error || t("profile.apiKeys.validationUnknownReason"),
          }),
        );
        setMessageTone("error");
        return;
      }

      setStoredSecrets((previous) => [
        ...previous.filter((secret) => secret.provider !== response.secret!.provider),
        response.secret!,
      ]);
      notifyUserSecretsChanged();
      setApiKeyInput("");
      setMessage(t("profile.apiKeys.validationValid"));
      setMessageTone("success");
    } catch (error) {
      setMessage(
        t("profile.apiKeys.validationInvalid", {
          reason:
            error instanceof Error
              ? error.message
              : t("profile.apiKeys.validationUnknownReason"),
        }),
      );
      setMessageTone("error");
    } finally {
      setValidationState("idle");
    }
  };

  const handleRemove = async (provider: ApiProvider) => {
    try {
      await fetchJSON(apiUrl(`/api/user-secrets/${provider}`), { method: "DELETE" });
      setStoredSecrets((previous) =>
        previous.filter((secret) => secret.provider !== provider),
      );
      notifyUserSecretsChanged();
      setSelectedProvider(provider);
      setApiKeyInput("");
      setMessage(t("profile.apiKeys.sessionRemoved"));
      setMessageTone("success");
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : t("profile.apiKeys.validationUnknownReason"),
      );
      setMessageTone("error");
    }
  };

  return (
    <section className={className}>
      <div>
        <h2 className="app-title text-base font-semibold">
          {t("profile.apiKeys.title")}
        </h2>
        <p className="app-text-muted mt-1 text-sm">{t("profile.apiKeys.hint")}</p>
      </div>

      <div className="mt-4 space-y-4">
        {storedProviders.length > 0 ? (
          <div className="space-y-2">
            {storedProviders.map((provider) => (
              <div
                key={provider.provider}
                className="app-card-muted flex items-center justify-between gap-3 p-3"
              >
                <div className="flex min-w-0 items-center gap-2">
                  <p className="truncate text-sm font-semibold">{provider.label}</p>
                  <span className="app-text-muted inline-flex shrink-0 items-center">
                    {provider.status === "valid" ? (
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
                          provider.status === "invalid"
                            ? t("profile.apiKeys.testStatusInvalid")
                            : t("profile.apiKeys.testStatusNotChecked")
                        }
                        title={
                          provider.status === "invalid"
                            ? t("profile.apiKeys.testStatusInvalid")
                            : t("profile.apiKeys.testStatusNotChecked")
                        }
                      />
                    )}
                  </span>
                </div>
                <span className="app-text-muted text-xs">
                  •••• {provider.last_four}
                </span>
                <AppButton
                  onClick={() => void handleRemove(provider.provider)}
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
          <p className="app-text-muted text-sm">{t("profile.apiKeys.noneStored")}</p>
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
                  setMessage(null);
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
              <label htmlFor="profile-api-key" className={FORM_LABEL_WITH_SPACING_CLASS}>
                {t("profile.apiKeys.apiKey")}
              </label>
              <input
                id="profile-api-key"
                type="password"
                value={apiKeyInput}
                onChange={(event) => setApiKeyInput(event.target.value)}
                onKeyDown={(event) => {
                  if (
                    event.key === "Enter" &&
                    !event.nativeEvent.isComposing &&
                    validationState !== "validating"
                  ) {
                    event.preventDefault();
                    void handleSave();
                  }
                }}
                className={FORM_CONTROL_CLASS}
                autoComplete="off"
              />
            </div>

            <div className="flex justify-end">
              <AppButton
                onClick={handleSave}
                variant="primary"
                size="sm"
                disabled={!apiKeyInput.trim() || validationState === "validating"}
                aria-label={t("profile.apiKeys.save")}
                title={t("profile.apiKeys.save")}
              >
                {validationState === "validating" ? (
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

        {message ? <StatusMessage tone={messageTone}>{message}</StatusMessage> : null}
      </div>
    </section>
  );
}
