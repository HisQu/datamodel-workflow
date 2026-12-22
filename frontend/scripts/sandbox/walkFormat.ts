// The walk file's format, read and checked before a browser starts (drive.ts says what it holds):
// its segments and actions, the seed's accounts and its named pages. Moved from drive.ts.
import fs from "node:fs";
import path from "node:path";
import { type RowSelectors } from "./rowLayout.ts";
import { hidePasswords, OWN_PASSWORD } from "./walkOutput.ts";

type AriaRole = "button" | "link" | "tab" | "option" | "menuitem" | "checkbox" | "radio";
const ARIA_ROLES: readonly AriaRole[] = ["button", "link", "tab", "option", "menuitem", "checkbox", "radio"];
const DEFAULT_LOCALE = "de-DE";
const DEFAULT_WIDTH = 1280;
const DEFAULT_HEIGHT = 1000;
// A fill of this types the segment person's email (OWN_PASSWORD: their password).
export const OWN_EMAIL = "@email";
const SIGNED_OUT = "signed out";

/** Where a fill types: the field by its label, or a CSS selector. */
export type Field =
  | { readonly by: "label"; readonly label: string; readonly nth: number }
  | { readonly by: "selector"; readonly selector: string; readonly nth: number };
/** A file an attach sets: its name and content, as the walk carries it. */
interface Attached {
  readonly name: string;
  readonly content: Buffer;
}
/** What a click, hover or place is aimed at: a text (or /regex/) with an optional role, or a CSS selector. */
export type Aim =
  | {
      readonly by: "text";
      readonly text: string;
      readonly role: AriaRole | undefined;
      readonly exact: boolean;
      readonly nth: number;
    }
  | { readonly by: "selector"; readonly selector: string; readonly nth: number };
export type Step =
  | { readonly kind: "goto"; readonly path: string }
  | { readonly kind: "press"; readonly key: string }
  | { readonly kind: "wait"; readonly ms: number }
  | { readonly kind: "click"; readonly aim: Aim; readonly optional: boolean }
  | { readonly kind: "hover"; readonly aim: Aim }
  | { readonly kind: "place"; readonly aim: Aim }
  | { readonly kind: "mark"; readonly aim: Aim }
  | { readonly kind: "fill"; readonly value: string; readonly field: Field }
  | { readonly kind: "select"; readonly option: string; readonly field: Field }
  | { readonly kind: "attach"; readonly files: readonly Attached[]; readonly field: Field; readonly optional: boolean }
  | {
      readonly kind: "until";
      readonly aim: Aim;
      readonly within: number;
      readonly gone: boolean;
      readonly clicking: string | undefined;
    }
  | {
      readonly kind: "drop";
      readonly address: string;
      readonly method: string | undefined;
      readonly first: string | undefined;
    }
  | {
      readonly kind: "respond";
      readonly address: string;
      readonly method: string | undefined;
      readonly status: number;
      readonly body: Buffer;
    }
  | { readonly kind: "whole"; readonly selectors: RowSelectors; readonly gap: number };
interface Action {
  readonly step: Step;
  // Milliseconds to wait after the step, before its dump and shot.
  readonly pause: number;
  readonly shot: string | undefined;
  readonly full: boolean;
  readonly clip: string | undefined;
  readonly dump: boolean;
}
export interface Segment {
  // A name in the seed's accounts, or undefined: signed out.
  readonly person: string | undefined;
  // "start": "signed out" beside "as": the context opens without the person's API sign-in, for the sign-in form.
  readonly signedOutAtStart: boolean;
  readonly locale: string;
  readonly width: number;
  readonly height: number;
  // The app theme the browser keeps (`THEME_STORAGE_KEY` in src/theme/themeTypes.ts); undefined: the app's default.
  readonly theme: string | undefined;
  readonly actions: readonly Action[];
}
export interface Account {
  readonly email: string;
  readonly password: string;
}
export interface SegmentResult {
  readonly person: string | null;
  readonly actions: number;
  readonly completed: number;
  readonly failed?: { readonly action: number; readonly error: string };
}

type Fields = Readonly<Record<string, unknown>>;

function isFields(value: unknown): value is Fields {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export function fieldsOf(value: unknown, what: string): Fields {
  if (!isFields(value)) throw new Error(`${what} is a JSON object`);
  return value;
}

function optionalText(fields: Fields, key: string): string | undefined {
  const value = fields[key];
  if (value === undefined) return undefined;
  if (typeof value !== "string") throw new Error(`"${key}" is a text`);
  return value;
}

function text(fields: Fields, key: string): string {
  const value = optionalText(fields, key);
  if (value === undefined) throw new Error(`"${key}" is missing`);
  return value;
}

function count(fields: Fields, key: string, fallback: number): number {
  const value = fields[key] ?? fallback;
  if (typeof value !== "number" || !Number.isInteger(value) || value < 0) throw new Error(`"${key}" is a whole number`);
  return value;
}

function flag(fields: Fields, key: string): boolean {
  const value = fields[key] ?? false;
  if (typeof value !== "boolean") throw new Error(`"${key}" is true or false`);
  return value;
}

function field(fields: Fields): Field {
  const nth = count(fields, "nth", 0);
  const selector = optionalText(fields, "selector");
  if (selector !== undefined) return { by: "selector", selector, nth };
  return { by: "label", label: text(fields, "label"), nth };
}

function ariaRole(fields: Fields): AriaRole | undefined {
  const value = optionalText(fields, "role");
  if (value === undefined) return undefined;
  const found = ARIA_ROLES.find((role) => role === value);
  if (found === undefined) throw new Error(`"role" is one of ${ARIA_ROLES.join(", ")}`);
  return found;
}

/** `key` holds a text to aim at, or true with a "selector". */
function aim(fields: Fields, key: string): Aim {
  const nth = count(fields, "nth", 0);
  if (fields[key] === true) return { by: "selector", selector: text(fields, "selector"), nth };
  return { by: "text", text: text(fields, key), role: ariaRole(fields), exact: flag(fields, "exact"), nth };
}

/** The files an attach names, by the contents its "files" carry for each name. */
function attached(fields: Fields): Attached[] {
  const given = fields["attach"];
  const names: unknown[] = Array.isArray(given) ? given : [given];
  const carried = fieldsOf(fields["files"] ?? {}, `"files"`);
  if (names.length === 0) throw new Error(`"attach" names at least one file`);
  return names.map((name) => {
    if (typeof name !== "string" || name === "") throw new Error(`"attach" names a file, or a list of files`);
    const content = carried[name];
    if (typeof content !== "string")
      throw new Error(`"files" carries no ${name}: \`just sandbox walk\` reads it from the walk's folder`);
    return { name: path.basename(name), content: Buffer.from(content, "base64") };
  });
}

// An action object holds exactly one of these; "wait" beside one is a pause after it, alone it waits.
const ACTION_KEYS = [
  "goto",
  "press",
  "click",
  "hover",
  "place",
  "mark",
  "fill",
  "select",
  "attach",
  "until",
  "drop",
  "respond",
  "whole",
] as const;
type ActionKey = (typeof ACTION_KEYS)[number] | "wait";

function step(fields: Fields, kind: ActionKey): Step {
  switch (kind) {
    case "goto":
      return { kind, path: text(fields, kind) };
    case "press":
      return { kind, key: text(fields, kind) };
    case "wait":
      return { kind, ms: count(fields, kind, 0) };
    case "click":
      return { kind, aim: aim(fields, kind), optional: flag(fields, "optional") };
    case "hover":
      return { kind, aim: aim(fields, kind) };
    case "place":
      return { kind, aim: aim(fields, kind) };
    case "mark":
      return { kind, aim: aim(fields, kind) };
    case "fill":
      return { kind, value: text(fields, kind), field: field(fields) };
    case "select":
      return { kind, option: text(fields, kind), field: field(fields) };
    case "attach":
      return { kind, files: attached(fields), field: field(fields), optional: flag(fields, "optional") };
    case "drop":
      return {
        kind,
        address: text(fields, kind),
        method: optionalText(fields, "method"),
        first: optionalText(fields, "first"),
      };
    case "respond": {
      const answer = fields["answer"];
      if (typeof answer !== "string")
        throw new Error(`"with" names the file that answers; \`just sandbox walk\` carries it in "answer"`);
      return {
        kind,
        address: text(fields, kind),
        method: optionalText(fields, "method"),
        status: count(fields, "status", 200),
        body: Buffer.from(answer),
      };
    }
    case "whole": {
      const selectors = {
        row: text(fields, kind),
        items: text(fields, "items"),
        view: text(fields, "view"),
        next: text(fields, "next"),
        nth: count(fields, "nth", 0),
      };
      return { kind, selectors, gap: count(fields, "gap", 24) };
    }
    case "until": {
      const within = count(fields, "within", 0);
      if (within === 0) throw new Error(`"within" is the most milliseconds it waits`);
      return {
        kind,
        aim: aim(fields, kind),
        within,
        gone: flag(fields, "gone"),
        clicking: optionalText(fields, "clicking"),
      };
    }
  }
}

function action(value: unknown, where: string): Action {
  const fields = fieldsOf(value, where);
  try {
    const kinds = ACTION_KEYS.filter((key) => key in fields);
    if (kinds.length > 1) throw new Error(`one action per object, not ${kinds.join(" and ")}`);
    const kind = kinds[0] ?? ("wait" in fields ? "wait" : undefined);
    if (kind === undefined) throw new Error(`no action this driver knows in ${Object.keys(fields).join(", ")}`);
    const clip = optionalText(fields, "clip");
    if (
      clip !== undefined &&
      (clip.trim() === "" || flag(fields, "full") || optionalText(fields, "shot") === undefined)
    ) {
      throw new Error("clip requires a nonempty selector and a shot, without full");
    }
    return {
      step: step(fields, kind),
      pause: kind === "wait" ? 0 : count(fields, "wait", 0),
      shot: optionalText(fields, "shot"),
      full: flag(fields, "full"),
      clip,
      dump: flag(fields, "dump"),
    };
  } catch (error) {
    throw new Error(`${where}: ${error instanceof Error ? error.message : String(error)}`, { cause: error });
  }
}

export function segments(walk: unknown): Segment[] {
  const listed = fieldsOf(walk, "the walk")["segments"];
  if (!Array.isArray(listed)) throw new Error("the walk's segments are a list");
  const planned = listed.map((value: unknown, index): Segment => {
    const where = `segment ${String(index + 1)}`;
    const fields = fieldsOf(value, where);
    const person = optionalText(fields, "as");
    if (person === "") throw new Error(`${where}: "as" names a person the seed made`);
    const actions = fields["actions"];
    if (!Array.isArray(actions)) throw new Error(`${where}: "actions" is a list`);
    const start = optionalText(fields, "start");
    if (start !== undefined && (start !== SIGNED_OUT || person === undefined))
      throw new Error(`${where}: "start" is "${SIGNED_OUT}", beside "as"`);
    const own = actions.some((entry: unknown) =>
      [OWN_EMAIL, OWN_PASSWORD].includes(String(fieldsOf(entry, where)["fill"])),
    );
    if (person === undefined && own)
      throw new Error(`${where}: "${OWN_EMAIL}" and "${OWN_PASSWORD}" need a person ("as")`);
    return {
      person,
      signedOutAtStart: start === SIGNED_OUT,
      locale: optionalText(fields, "locale") ?? DEFAULT_LOCALE,
      width: count(fields, "width", DEFAULT_WIDTH),
      height: count(fields, "height", DEFAULT_HEIGHT),
      theme: optionalText(fields, "theme"),
      actions: actions.map((entry: unknown, number) => action(entry, `${where}, action ${String(number + 1)}`)),
    };
  });
  const shots = planned.flatMap((segment) =>
    segment.actions.flatMap((planned) => (planned.shot === undefined ? [] : [planned.shot])),
  );
  const twice = shots.find((shot, index) => shots.indexOf(shot) !== index);
  if (twice !== undefined) throw new Error(`the shot "${twice}" is named twice; each names its file`);
  return planned;
}

/** The people the seed made, by the names its walks sign in as. Reading them registers their passwords, so no text
 * the walk writes after it carries one; a file that isn't JSON is named without quoting it. */
export function accounts(file: string): Map<string, Account> {
  let read: unknown;
  try {
    read = JSON.parse(fs.readFileSync(file, "utf8"));
  } catch {
    throw new Error("the accounts file is not readable JSON");
  }
  const people = fieldsOf(read, "the accounts");
  const found = new Map(
    Object.keys(people).map((name): [string, Account] => {
      const person = fieldsOf(people[name], `the account of ${name}`);
      return [name, { email: text(person, "email"), password: text(person, "password") }];
    }),
  );
  hidePasswords([...found.values()].map((account) => account.password));
  return found;
}

/** The pages a staged seed names (name: path), for "@name" in a goto. */
export function pages(file: string | undefined): Map<string, string> {
  if (file === undefined) return new Map();
  const named = fieldsOf(JSON.parse(fs.readFileSync(file, "utf8")), "the pages");
  return new Map(Object.keys(named).map((name) => [name, text(named, name)]));
}

/** "/pattern/flags" is a regular expression; anything else, a text. */
export function matcher(value: string): string | RegExp {
  const found = /^\/(.*)\/([a-z]*)$/s.exec(value);
  return found?.[1] === undefined ? value : new RegExp(found[1], found[2]);
}
