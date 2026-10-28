/**
 * The API keys as the PC's own page shows them (DR-C-08, F49, F85): each key the PC's API routes
 * use, which providers it is for, and whether it is stored. The key is typed on this PC, into
 * its own page, checked with the provider and kept in the OS keychain; it never reaches the DMW
 * server or a log.
 */
export interface ApiKeyPageEntry {
  /** The key's name in the keychain, as the routes name it. */
  readonly key_name: string;
  /** Who the key is for: each route's API kind and host, never its id alone. */
  readonly providers: readonly { readonly api: string; readonly host: string }[];
  readonly stored: boolean;
}

/** What came of saving a key: stored, or refused by the provider (nothing is stored then). */
export type ApiKeySaving = { readonly outcome: "stored" } | { readonly outcome: "refused"; readonly detail: string };

/** What the page may do with the PC's API keys: show them, and store one the provider accepts. */
export interface ApiKeyControl {
  entries(): readonly ApiKeyPageEntry[];
  /** `null` for a key no route of this PC uses. */
  save(keyName: string, key: string): Promise<ApiKeySaving | null>;
}

/** The longest key the page takes; provider keys are far shorter. */
const MAXIMUM_KEY_LENGTH = 4096;

/** Parses a write to the key part of the page; `null` if it is not one. */
export function apiKeyActionOf(path: string, body: unknown): { readonly key_name: string; readonly key: string } | null {
  if (path !== "/api/keys/save" || body === null || typeof body !== "object") return null;
  const fields = body as Record<string, unknown>;
  const keyName = fields["key_name"];
  const key = typeof fields["key"] === "string" ? fields["key"].trim() : "";
  if (typeof keyName !== "string" || keyName.length === 0 || keyName.length > 64) return null;
  return key.length === 0 || key.length > MAXIMUM_KEY_LENGTH ? null : { key_name: keyName, key };
}
