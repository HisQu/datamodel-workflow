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
/**
 * A user's folder (`C:\Users\…`, `/home/…`, `/Users/…`). Its name may hold a space or an apostrophe, so it is only
 * certain to end at a separator, a double quote, a backtick or the line's end, and on Windows at a colon, which a
 * Windows name cannot hold and a POSIX one can.
 */
const userFolders = new RegExp(String.raw`(?:[A-Za-z]:\\(?:Users|Documents and Settings)\\[^\\/:"${"`"}\r\n]+|(?<![\w.])\/(?:home|Users)\/[^\\/"${"`"}\r\n]+)(?:[\\/]${restOfPath})?`, "gi");
/** A quote that opens a path. */
const quotedPathStart = /([`'"])(?=[A-Za-z]:[\\/]|\\\\|\/|~[\\/])/;

/**
 * The text with each quoted path gone, from its opening quote to the last same quote on its line: a name's apostrophe
 * may be another closing candidate (`'C:\Users\Faye O' Vale\…'`), so only the last is a certain end. A path with no
 * closing quote runs to the line's end.
 */
function withoutQuotedPaths(text: string): string {
  const opening = quotedPathStart.exec(text);
  if (opening === null) return text;
  const afterOpening = opening.index + 1;
  const toLineEnd = text.slice(afterOpening).search(/[\r\n]/);
  const lineEnd = toLineEnd < 0 ? text.length : afterOpening + toLineEnd;
  const closing = text.lastIndexOf(opening[1] ?? "", lineEnd - 1);
  const pathEnd = closing >= afterOpening ? closing + 1 : lineEnd;
  return `${text.slice(0, opening.index)}[path]${withoutQuotedPaths(text.slice(pathEnd))}`;
}

/**
 * A message as the server and the web app may show it, on one line of at most `maximumLength` characters. Keys,
 * tokens and a URL's user and password go first, so no path inside one can cut it short. Then every local path: a
 * quoted one whole; a user's folder with its name; the home folder by name; an unquoted path with the words after a
 * space that go on as a path. Where a path's end is uncertain, it goes up to the last possible end: safety before the
 * sentence. The one cleaner of a failure's text (tools, agents' failures).
 */
export function safeOneLine(message: string, maximumLength: number): string {
  const home = os.homedir();
  const homeFolders = home === "" ? null : new RegExp([home, home.replaceAll("\\", "/")].map((folder) => folder.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|"), "gi");
  const quoted = withoutQuotedPaths(redactText(message).replace(/\b([a-z][a-z0-9+.-]*:\/\/)[^\s/@]+@/gi, "$1"));
  // A path's closing punctuation is the sentence's: `uv (C:\…\uv.exe) does not start`.
  const pathOf = (match: string): string => `[path]${/[).,;:]+$/.exec(match)?.[0] ?? ""}`;
  const oneLine = (homeFolders === null ? quoted : quoted.replace(homeFolders, "[path]"))
    .replace(userFolders, pathOf)
    .replace(localPaths, pathOf)
    .replace(new RegExp(String.raw`\[path\][\\/]${restOfPath}`, "g"), pathOf)
    .replace(/\s+/g, " ")
    .trim();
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
