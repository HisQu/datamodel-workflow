import type { SecretStore } from "./secretStore.js";

/**
 * Finds an API key by name at the moment of a provider request (connector.md CN-9). The
 * key is held only for that request and never goes to the server, a result, a log or an
 * agent's environment.
 */
export interface ApiKeyResolver {
  resolveApiKey(keyName: string): Promise<string | null>;
  isApiKeyPresent(keyName: string): Promise<boolean>;
}

/**
 * The account keychain's client side (connector.md CN-10, ADR-0010) comes in M4. This is
 * its seam: an encrypted account keychain will be consulted after the OS keychain.
 */
export interface AccountKeychainClient {
  lookUpApiKey(keyName: string): Promise<string | null>;
}

export const noAccountKeychain: AccountKeychainClient = {
  lookUpApiKey: () => Promise.resolve(null),
};

export class LocalFirstApiKeyResolver implements ApiKeyResolver {
  constructor(
    private readonly localKeys: SecretStore,
    private readonly accountKeychain: AccountKeychainClient = noAccountKeychain,
  ) {}

  async resolveApiKey(keyName: string): Promise<string | null> {
    return this.localKeys.read(keyName) ?? (await this.accountKeychain.lookUpApiKey(keyName));
  }

  async isApiKeyPresent(keyName: string): Promise<boolean> {
    return (await this.resolveApiKey(keyName)) !== null;
  }
}
