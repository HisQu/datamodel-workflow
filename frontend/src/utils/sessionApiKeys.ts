export type ApiProvider = "openai" | "google" | "kisski";
export type ApiKeyValidationStatus = "valid" | "invalid" | "not_checked";

export const API_KEY_SESSION_STORAGE_PREFIX = "datamodel-workflow:api-key:";
export const API_KEY_STATUS_SESSION_STORAGE_PREFIX =
  "datamodel-workflow:api-key-status:";
export const API_KEY_SESSION_STORAGE_EVENT = "datamodel-workflow:api-keys-changed";

export const API_PROVIDERS: { value: ApiProvider; label: string }[] = [
  { value: "openai", label: "OpenAI" },
  { value: "google", label: "Google" },
  { value: "kisski", label: "KISSKI" },
];

export const emptySessionProviderKeys = (): Record<ApiProvider, string> => ({
  openai: "",
  google: "",
  kisski: "",
});

export const emptyApiKeyStatuses = (): Record<ApiProvider, ApiKeyValidationStatus> => ({
  openai: "not_checked",
  google: "not_checked",
  kisski: "not_checked",
});

export function getApiKeyStorageKey(provider: ApiProvider): string {
  return `${API_KEY_SESSION_STORAGE_PREFIX}${provider}`;
}

export function getApiKeyStatusStorageKey(provider: ApiProvider): string {
  return `${API_KEY_STATUS_SESSION_STORAGE_PREFIX}${provider}`;
}

export function readApiKeyStatus(provider: ApiProvider): ApiKeyValidationStatus {
  const storedStatus = window.sessionStorage.getItem(getApiKeyStatusStorageKey(provider));
  if (storedStatus === "valid" || storedStatus === "invalid") {
    return storedStatus;
  }
  return "not_checked";
}

export function notifySessionApiKeysChanged(): void {
  window.dispatchEvent(new Event(API_KEY_SESSION_STORAGE_EVENT));
}

export function hasValidSessionApiKeyState(): boolean {
  let hasValidKey = false;
  let hasInvalidOrUncheckedKey = false;

  API_PROVIDERS.forEach((provider) => {
    const apiKey = window.sessionStorage.getItem(getApiKeyStorageKey(provider.value))?.trim();
    if (!apiKey) {
      return;
    }

    const status = readApiKeyStatus(provider.value);
    if (status === "valid") {
      hasValidKey = true;
    } else {
      hasInvalidOrUncheckedKey = true;
    }
  });

  return hasValidKey && !hasInvalidOrUncheckedKey;
}
