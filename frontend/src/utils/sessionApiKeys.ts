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
  // API keys and validation state must not survive the submit request. Clear
  // values created by older frontend versions, too.
  clearLegacyApiKeyStorage();
  return "not_checked";
}

export function clearLegacyApiKeyStorage(): void {
  API_PROVIDERS.forEach((provider) => {
    window.sessionStorage.removeItem(getApiKeyStorageKey(provider.value));
    window.sessionStorage.removeItem(getApiKeyStatusStorageKey(provider.value));
  });
}

export function notifySessionApiKeysChanged(): void {
  window.dispatchEvent(new Event(API_KEY_SESSION_STORAGE_EVENT));
}

export function hasValidSessionApiKeyState(): boolean {
  clearLegacyApiKeyStorage();
  return false;
}
