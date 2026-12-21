// What a walk writes as text: every stdout and stderr line, and walk.json (#338). All of it passes through here, and
// each password of the seed's accounts in it becomes "@password", whatever carried it: a fill's error, a later call
// log, a page or console error. drive.ts writes text nowhere else (walkOutput.test.mjs reads it to check).
import { OWN_PASSWORD } from "./ownPassword.ts";

const passwords = new Set<string>();

/** The seed's passwords, hidden in everything written from now on. */
export function hidePasswords(seed: Iterable<string>): void {
  for (const password of seed) if (password !== "") passwords.add(password);
}

function redacted(text: string): string {
  let shown = text;
  for (const password of passwords) shown = shown.split(password).join(OWN_PASSWORD);
  return shown;
}

/** One line on stdout. */
export function say(line: string, write: (text: string) => unknown = (text) => process.stdout.write(text)): void {
  write(`${redacted(line)}\n`);
}

/** One line on stderr. */
export function complain(line: string, write: (text: string) => unknown = (text) => process.stderr.write(text)): void {
  write(`${redacted(line)}\n`);
}

/** walk.json's text for a verdict: each of its strings redacted before it is written as JSON. */
export function verdictText(verdict: unknown): string {
  return JSON.stringify(verdict, (_key, value: unknown) => (typeof value === "string" ? redacted(value) : value));
}
