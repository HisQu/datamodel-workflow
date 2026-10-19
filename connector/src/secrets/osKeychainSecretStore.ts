// The one place that knows @napi-rs/keyring (NFR-12).
import { Entry, findCredentials } from "@napi-rs/keyring";

import { SecretStoreUnavailableError, type SecretStore } from "./secretStore.js";

export class OsKeychainSecretStore implements SecretStore {
  constructor(private readonly service: string) {}

  read(account: string): string | null {
    return this.guard(() => new Entry(this.service, account).getPassword());
  }

  write(account: string, secret: string): void {
    this.guard(() => {
      new Entry(this.service, account).setPassword(secret);
    });
  }

  remove(account: string): boolean {
    return this.guard(() => new Entry(this.service, account).deletePassword());
  }

  listAccounts(): string[] {
    // findCredentials returns the values too; they are dropped here, immediately.
    return this.guard(() => findCredentials(this.service).map((credential) => credential.account)).sort();
  }

  private guard<T>(operation: () => T): T {
    try {
      return operation();
    } catch (error) {
      throw new SecretStoreUnavailableError(error);
    }
  }
}
