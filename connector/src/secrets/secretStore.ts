/**
 * The `SecretStore` port (connector.md CN-9): secrets of one service, by account name.
 * Values are read at the moment they are needed and never logged.
 */
export interface SecretStore {
  read(account: string): string | null;
  write(account: string, secret: string): void;
  /** Returns whether something was removed. */
  remove(account: string): boolean;
  /** Account names only. */
  listAccounts(): string[];
}

/** No usable OS keychain: the connector stops with a clear error (fail closed, Q-48). */
export class SecretStoreUnavailableError extends Error {
  constructor(cause: unknown) {
    super(
      "No usable operating-system keychain (Windows Credential Manager, macOS Keychain or Secret Service). " +
        "The connector keeps keys only there and does not fall back to files (Q-48).",
      { cause },
    );
  }
}

/** Service names in the OS keychain. */
export const secretServices = {
  apiKeys: "dmw-connector",
  deviceKeys: "dmw-connector-device",
} as const;
