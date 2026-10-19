import type { SecretStore } from "../../src/secrets/secretStore.js";

/** A secret store for tests; holds fictional values only. */
export class InMemorySecretStore implements SecretStore {
  private readonly values = new Map<string, string>();

  read(account: string): string | null {
    return this.values.get(account) ?? null;
  }

  write(account: string, secret: string): void {
    this.values.set(account, secret);
  }

  remove(account: string): boolean {
    return this.values.delete(account);
  }

  listAccounts(): string[] {
    return [...this.values.keys()];
  }
}
