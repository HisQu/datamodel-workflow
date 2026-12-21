// Every text a walk writes, and the passwords it hides in each. A walk may type its person's own password
// ("@password"), and a password is a credential even on a disposable stack. So each stdout and stderr line
// (say, complain) and the verdict (writeVerdict) pass this module, which puts "@password" in place of every password
// of the seed's accounts, whatever carried it: a Playwright error, its call log, a page's error or console line.
// The accounts reader registers them as it reads them (walkFormat.ts). Nothing else in the driver writes text,
// apart from a clipped shot's metadata (walkOutput.test.mjs).
import fs from "node:fs";
import path from "node:path";

export const OWN_PASSWORD = "@password";

// The seed's passwords, longest first, so a password inside a longer one never leaves the longer one's rest.
let passwords: readonly string[] = [];

export function hidePasswords(seed: Iterable<string>): void {
  const known = new Set([...passwords, ...seed].filter((password) => password !== ""));
  passwords = [...known].sort((a, b) => b.length - a.length);
}

function hidden(text: string): string {
  let shown = text;
  for (const password of passwords) shown = shown.split(password).join(OWN_PASSWORD);
  return shown;
}

/** The text's lines, split only after its passwords are hidden, so a password over several lines goes whole. */
export function lines(text: string): string[] {
  return hidden(text).split("\n");
}

/** The text on one line of at most `length` characters, its passwords hidden before its spaces close up or it is
 * cut. */
export function cut(text: string, length: number): string {
  return hidden(text).trim().replace(/\s+/g, " ").slice(0, length);
}

/** A value as JSON, each string in it hidden first, so escaping never changes a password before it is found. */
export function jsonText(value: unknown): string {
  return JSON.stringify(value, (_key, item: unknown) => (typeof item === "string" ? hidden(item) : item));
}

export function say(line: string, write: (text: string) => unknown = (text) => process.stdout.write(text)): void {
  write(`${hidden(line)}\n`);
}

export function complain(line: string, write: (text: string) => unknown = (text) => process.stderr.write(text)): void {
  write(`${hidden(line)}\n`);
}

/** The walk's verdict, <out>/walk.json. */
export function writeVerdict(out: string, verdict: unknown): void {
  fs.writeFileSync(path.join(out, "walk.json"), jsonText(verdict));
}
