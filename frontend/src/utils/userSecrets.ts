export type ApiProvider = "openai" | "google" | "kisski";

export type UserSecretMetadata = {
  provider: ApiProvider;
  last_four: string;
  status: "valid" | "invalid" | "not_checked";
};

const LEGACY_API_KEY_STORAGE_PREFIX = "datamodel-workflow:api-key:";
const LEGACY_API_KEY_STATUS_STORAGE_PREFIX =
  "datamodel-workflow:api-key-status:";
export const USER_SECRETS_CHANGED_EVENT = "datamodel-workflow:user-secrets-changed";

export const API_PROVIDERS: { value: ApiProvider; label: string }[] = [
  { value: "openai", label: "OpenAI" },
  { value: "google", label: "Google" },
  { value: "kisski", label: "KISSKI" },
];

export function clearLegacyApiKeyStorage(): void {
  if (typeof window === "undefined") {
    return;
  }
  API_PROVIDERS.forEach((provider) => {
    window.sessionStorage.removeItem(`${LEGACY_API_KEY_STORAGE_PREFIX}${provider.value}`);
    window.sessionStorage.removeItem(`${LEGACY_API_KEY_STATUS_STORAGE_PREFIX}${provider.value}`);
  });
}

export function notifyUserSecretsChanged(): void {
  window.dispatchEvent(new Event(USER_SECRETS_CHANGED_EVENT));
}
