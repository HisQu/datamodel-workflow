// The second line of defence (connector.md CN-13): values shaped like keys or DMW tokens
// are replaced before anything is written. The first line is never passing them to a log.

import os from "node:os";

const redactionPatterns: readonly { readonly name: string; readonly pattern: RegExp }[] = [
  { name: "dmw_token", pattern: /\bdmw[smid]_[A-Za-z0-9_-]{8,}/g },
  { name: "bearer", pattern: /\bBearer\s+[A-Za-z0-9._~+/=-]{8,}/gi },
  { name: "provider_key", pattern: /\b(?:sk|pk|rk|ak)-[A-Za-z0-9_-]{12,}/g },
  { name: "anthropic_key", pattern: /\bsk-ant-[A-Za-z0-9_-]{12,}/g },
  { name: "google_key", pattern: /\bAIza[0-9A-Za-z_-]{30,}/g },
  { name: "private_key", pattern: /-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----/g },
];

export function redactText(text: string): string {
  let redacted = text;
  for (const { name, pattern } of redactionPatterns) {
    redacted = redacted.replace(pattern, `[redacted:${name}]`);
  }
  return redacted;
}

/** The rest of a path: up to a space or quote, and on over a space where the next word goes on with a separator (`Ada Lovelace\DMW`). */
const restOfPath = String.raw`[^\s"'${"`"}]*(?: [^\s"'${"`"}\\/]+[\\/][^\s"'${"`"}]*)*`;
const localPaths = new RegExp(String.raw`(?:[A-Za-z]:\\|\\\\|(?<![\w.])\/(?:home|Users|tmp|var|private|root|mnt|opt|srv|media)\/)${restOfPath}`, "g");
/** Another user's Windows profile folder: its name may hold a space or an apostrophe (`C:\Users\Alice O'Brien\…`), so all of it goes. */
const profileFolders = /[A-Za-z]:\\(?:Users|Documents and Settings)\\[^\\"`\r\n]+(?:\\[^\s"'`]*)?/gi;
/**
 * A quoted path, whole, up to the next quote. The first pass takes only quotes that end a word, so a name's
 * apostrophe (`'C:\Users\Alice O'Brien\…'`) is left to `profileFolders`; the second takes the rest.
 */
const quotedPaths = /([`'"])(?:[A-Za-z]:[\\/]|\\\\|\/|~[\\/])[^`'"\r\n]*\1/g;
const wordEndingQuotedPaths = /([`'"])(?:[A-Za-z]:[\\/]|\\\\|\/|~[\\/])[^`'"\r\n]*\1(?![\p{L}\d])/gu;

/**
 * A message as the server and the web app may show it: keys and tokens redacted, local paths
 * and a URL's user and password removed, on one line of at most `maximumLength` characters.
 * A quoted path goes whole, an unquoted one with the words after a space that go on as a path,
 * and the home folder and any Windows profile folder by name, so a user name with a space or
 * an apostrophe goes too. The one cleaner of a failure's text (tools, agents' failures).
 */
export function safeOneLine(message: string, maximumLength: number): string {
  const home = os.homedir();
  const homeFolders = home === "" ? null : new RegExp([home, home.replaceAll("\\", "/")].map((folder) => folder.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|"), "gi");
  const quoted = message.replace(wordEndingQuotedPaths, "[path]");
  // A path's closing punctuation is the sentence's: `uv (C:\…\uv.exe) does not start`.
  const pathOf = (match: string): string => `[path]${/[).,;:]+$/.exec(match)?.[0] ?? ""}`;
  const withoutPaths = (homeFolders === null ? quoted : quoted.replace(homeFolders, "[path]"))
    .replace(profileFolders, pathOf)
    .replace(quotedPaths, "[path]")
    .replace(localPaths, pathOf)
    .replace(new RegExp(String.raw`\[path\][\\/]${restOfPath}`, "g"), pathOf)
    .replace(/\b([a-z][a-z0-9+.-]*:\/\/)[^\s/@]+@/gi, "$1");
  const oneLine = redactText(withoutPaths).replace(/\s+/g, " ").trim();
  return oneLine.length > maximumLength ? `${oneLine.slice(0, maximumLength - 1)}…` : oneLine;
}

/** Redacts every string inside a JSON-like value, keys included. */
export function redactValue(value: unknown): unknown {
  if (typeof value === "string") return redactText(value);
  if (Array.isArray(value)) return value.map(redactValue);
  if (value !== null && typeof value === "object") {
    return Object.fromEntries(
      Object.entries(value).map(([key, entry]) => [redactText(key), redactValue(entry)]),
    );
  }
  return value;
}
