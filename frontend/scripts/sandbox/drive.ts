// The sandbox's walk driver (scripts/sandbox_runner/README.md): each segment of a walk, signed in
// as its person, in headless Chromium against a sandbox's origin. Shots go to <out>/shots as
// <shot>.png, the walk's verdict to <out>/walk.json, and TEXT, CONTROLS, URL, PAGE ERROR and
// CONSOLE ERROR lines to stdout. Moved from wf-sandbox's drive.mjs. Never headed, never the
// default browser, never prints a password.
//
//   node scripts/sandbox/drive.ts <walk.json> --origin <origin> --accounts <accounts.json> --out <folder>
//                                 [--pages <pages.json>]
//
// A segment's person ("as": a name in the seed's accounts; none runs signed out), locale (default
// de-DE) and window (width default 1280, height 1000) pick its browser context: the first segment
// with a combination opens it and signs in, later ones go on where it left off. A person the seed
// didn't make is refused before the browser starts. The walk stops at the first action that
// fails, with failed-<segment>.png and
// the page's controls. A shot name used twice in a walk is refused before anything starts.
// Actions, in order, one per object; any may add "wait": ms (a pause after it), "shot": "name"
// ("full": true grows the window to the tallest scrolling pane first, since the app scrolls
// inside its panes) and "dump": true:
//   {"goto": "/path" or "@page", a page the seed names}  {"reload": true}  {"press": "Enter"}  {"wait": ms}
//   {"click": "text or /regex/i", "role"?: "button|link|tab|option|menuitem|checkbox|radio",
//    "nth"?: 0, "exact"?: false, "optional"?: false, "timeout"?: 10000}, or {"click": true, "selector": "css", ...}
//   {"hover": "text or /regex/i", "nth"?}, or {"hover": true, "selector": "css", "nth"?}
//   {"fill": "value", "label"? | "placeholder"? | "selector"?, "nth"?}   {"type": ...as fill, key by key}
//   {"select": "value", "label": "..."}
//   {"waitText": "text or /regex/", "timeout"?: 60000}   {"waitGone": ...as waitText}
//   {"text": "css", "max"?: 3000}   {"scrollText": "text", "exact"?, "nth"?}
//   {"scrollBottom": true}   {"openDetails": true}
import fs from "node:fs";
import path from "node:path";
import { parseArgs } from "node:util";
import { chromium, type Browser, type Locator, type Page } from "playwright-core";

type AriaRole = "button" | "link" | "tab" | "option" | "menuitem" | "checkbox" | "radio";
const ARIA_ROLES: readonly AriaRole[] = ["button", "link", "tab", "option", "menuitem", "checkbox", "radio"];
const DEFAULT_LOCALE = "de-DE";
const DEFAULT_WIDTH = 1280;
const DEFAULT_HEIGHT = 1000;
// A full shot's window never grows past this, however tall a pane's content is.
const FULL_HEIGHT_CAP = 8000;

interface Target {
  readonly label: string | undefined;
  readonly placeholder: string | undefined;
  readonly selector: string | undefined;
  readonly nth: number;
}
/** What a click or hover is aimed at: a text (or /regex/) with an optional role, or a CSS selector. */
type Aim =
  | { readonly by: "text"; readonly text: string; readonly role: AriaRole | undefined; readonly exact: boolean; readonly nth: number }
  | { readonly by: "selector"; readonly selector: string; readonly nth: number };
type Step =
  | { readonly kind: "goto"; readonly path: string }
  | { readonly kind: "reload" | "scrollBottom" | "openDetails" }
  | { readonly kind: "press"; readonly key: string }
  | { readonly kind: "wait"; readonly ms: number }
  | { readonly kind: "click"; readonly aim: Aim; readonly optional: boolean; readonly timeout: number }
  | { readonly kind: "hover"; readonly aim: Aim }
  | { readonly kind: "fill" | "type"; readonly value: string; readonly target: Target }
  | { readonly kind: "select"; readonly value: string; readonly label: string }
  | { readonly kind: "waitText" | "waitGone"; readonly text: string; readonly timeout: number }
  | { readonly kind: "text"; readonly selector: string; readonly max: number }
  | { readonly kind: "scrollText"; readonly text: string; readonly exact: boolean; readonly nth: number };
interface Action {
  readonly step: Step;
  // Milliseconds to wait after the step, before its dump and shot.
  readonly pause: number;
  readonly shot: string | undefined;
  readonly full: boolean;
  readonly dump: boolean;
}
interface Segment {
  // A name in the seed's accounts, or undefined: signed out.
  readonly person: string | undefined;
  readonly locale: string;
  readonly width: number;
  readonly height: number;
  readonly actions: readonly Action[];
}
interface Account {
  readonly email: string;
  readonly password: string;
}
interface SegmentResult {
  readonly person: string | null;
  readonly actions: number;
  readonly completed: number;
  readonly failed?: { readonly action: number; readonly error: string };
}

type Fields = Readonly<Record<string, unknown>>;

function isFields(value: unknown): value is Fields {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function fieldsOf(value: unknown, what: string): Fields {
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

function target(fields: Fields): Target {
  return {
    label: optionalText(fields, "label"),
    placeholder: optionalText(fields, "placeholder"),
    selector: optionalText(fields, "selector"),
    nth: count(fields, "nth", 0),
  };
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

// An action object holds exactly one of these; "wait" beside one is a pause after it, alone it waits.
const ACTION_KEYS = [
  "goto", "reload", "scrollBottom", "openDetails", "press", "click", "hover",
  "fill", "type", "select", "waitText", "waitGone", "text", "scrollText",
] as const;
type ActionKey = (typeof ACTION_KEYS)[number] | "wait";

function step(fields: Fields, kind: ActionKey): Step {
  switch (kind) {
    case "goto": return { kind, path: text(fields, kind) };
    case "reload": case "scrollBottom": case "openDetails": return { kind };
    case "press": return { kind, key: text(fields, kind) };
    case "wait": return { kind, ms: count(fields, kind, 0) };
    case "click": return { kind, aim: aim(fields, kind), optional: flag(fields, "optional"), timeout: count(fields, "timeout", 10000) };
    case "hover": return { kind, aim: aim(fields, kind) };
    case "fill": case "type": return { kind, value: text(fields, kind), target: target(fields) };
    case "select": return { kind, value: text(fields, kind), label: text(fields, "label") };
    case "waitText": case "waitGone": return { kind, text: text(fields, kind), timeout: count(fields, "timeout", 60000) };
    case "text": return { kind, selector: text(fields, kind), max: count(fields, "max", 3000) };
    case "scrollText": return { kind, text: text(fields, kind), exact: flag(fields, "exact"), nth: count(fields, "nth", 0) };
  }
}

function action(value: unknown, where: string): Action {
  const fields = fieldsOf(value, where);
  try {
    const kinds = ACTION_KEYS.filter((key) => key in fields);
    if (kinds.length > 1) throw new Error(`one action per object, not ${kinds.join(" and ")}`);
    const kind = kinds[0] ?? ("wait" in fields ? "wait" : undefined);
    if (kind === undefined) throw new Error(`no action this driver knows in ${Object.keys(fields).join(", ")}`);
    return {
      step: step(fields, kind),
      pause: kind === "wait" ? 0 : count(fields, "wait", 0),
      shot: optionalText(fields, "shot"),
      full: flag(fields, "full"),
      dump: flag(fields, "dump"),
    };
  } catch (error) {
    throw new Error(`${where}: ${error instanceof Error ? error.message : String(error)}`, { cause: error });
  }
}

function segments(walk: unknown): Segment[] {
  const listed = fieldsOf(walk, "the walk")["segments"];
  if (!Array.isArray(listed)) throw new Error("the walk's segments are a list");
  const planned = listed.map((value: unknown, index): Segment => {
    const where = `segment ${String(index + 1)}`;
    const fields = fieldsOf(value, where);
    const person = optionalText(fields, "as");
    if (person === "") throw new Error(`${where}: "as" names a person the seed made`);
    const actions = fields["actions"];
    if (!Array.isArray(actions)) throw new Error(`${where}: "actions" is a list`);
    return {
      person,
      locale: optionalText(fields, "locale") ?? DEFAULT_LOCALE,
      width: count(fields, "width", DEFAULT_WIDTH),
      height: count(fields, "height", DEFAULT_HEIGHT),
      actions: actions.map((entry: unknown, number) => action(entry, `${where}, action ${String(number + 1)}`)),
    };
  });
  const shots = planned.flatMap((segment) => segment.actions.flatMap((planned) => (planned.shot === undefined ? [] : [planned.shot])));
  const twice = shots.find((shot, index) => shots.indexOf(shot) !== index);
  if (twice !== undefined) throw new Error(`the shot "${twice}" is named twice; each names its file`);
  return planned;
}

/** The people the seed made, by the names its walks sign in as. */
function accounts(file: string): Map<string, Account> {
  const people = fieldsOf(JSON.parse(fs.readFileSync(file, "utf8")), "the accounts");
  return new Map(Object.keys(people).map((name) => {
    const person = fieldsOf(people[name], `the account of ${name}`);
    return [name, { email: text(person, "email"), password: text(person, "password") }];
  }));
}

/** The pages a staged seed names (name: path), for "@name" in a goto. */
function pages(file: string | undefined): Map<string, string> {
  if (file === undefined) return new Map();
  const named = fieldsOf(JSON.parse(fs.readFileSync(file, "utf8")), "the pages");
  return new Map(Object.keys(named).map((name) => [name, text(named, name)]));
}

/** "/pattern/flags" is a regular expression; anything else, a text. */
function matcher(value: string): string | RegExp {
  const found = /^\/(.*)\/([a-z]*)$/s.exec(value);
  return found?.[1] === undefined ? value : new RegExp(found[1], found[2]);
}

function say(line: string): void {
  process.stdout.write(`${line}\n`);
}

function located(page: Page, where: Target): Locator {
  if (where.selector !== undefined) return page.locator(where.selector).nth(where.nth);
  if (where.placeholder !== undefined) return page.getByPlaceholder(matcher(where.placeholder)).nth(where.nth);
  if (where.label !== undefined) return page.getByLabel(matcher(where.label)).nth(where.nth);
  throw new Error("fill and type name their field by label, placeholder or selector");
}

function aimed(page: Page, at: Aim): Locator {
  if (at.by === "selector") return page.locator(at.selector).nth(at.nth);
  const found = at.role === undefined
    ? page.getByText(matcher(at.text), { exact: at.exact })
    : page.getByRole(at.role, { name: matcher(at.text), exact: at.exact });
  return found.nth(at.nth);
}

async function controls(page: Page): Promise<void> {
  const found = await page.evaluate(() => {
    const visible = (element: Element): boolean => {
      const box = element.getBoundingClientRect();
      return box.width > 0 && box.height > 0 && getComputedStyle(element).visibility !== "hidden";
    };
    // The first name that isn't empty, as a person reads the control.
    const name = (element: Element): string =>
      (element.getAttribute("aria-label") || (element instanceof HTMLElement ? element.innerText : "") || element.getAttribute("placeholder") || "")
        .trim().replace(/\s+/g, " ").slice(0, 80);
    const selector = "button, a[href], input, textarea, select, [role=tab], [role=option], [role=menuitem], [role=checkbox], [role=radio], [role=combobox]";
    return [...document.querySelectorAll(selector)].filter(visible).map((element) => {
      const disabled = element instanceof HTMLButtonElement && element.disabled ? "(disabled)" : "";
      return `${element.getAttribute("role") ?? element.tagName.toLowerCase()}${disabled}: ${name(element)}`;
    });
  });
  say(`CONTROLS: ${JSON.stringify([...new Set(found)])}`);
}

/** The shot; a full one first grows the window to the tallest pane's content, then restores it. */
async function shoot(page: Page, file: string, full: boolean, segment: Segment): Promise<void> {
  await page.waitForTimeout(500);
  if (!full) {
    await page.screenshot({ path: file });
    return;
  }
  const tallest = await page.evaluate(() =>
    Math.max(...[...document.querySelectorAll("*")].map((element) => element.scrollHeight - element.clientHeight + window.innerHeight)));
  await page.setViewportSize({ width: segment.width, height: Math.min(Math.max(tallest, segment.height), FULL_HEIGHT_CAP) });
  await page.waitForTimeout(300);
  await page.screenshot({ path: file, fullPage: true });
  await page.setViewportSize({ width: segment.width, height: segment.height });
}

async function run(page: Page, origin: string, named: Map<string, string>, todo: Step): Promise<void> {
  switch (todo.kind) {
    case "goto": {
      const address = todo.path.startsWith("@") ? named.get(todo.path.slice(1)) : todo.path;
      if (address === undefined) throw new Error(`the seed names no page ${todo.path}`);
      await page.goto(origin + address, { waitUntil: "networkidle" });
      return;
    }
    case "reload": await page.reload({ waitUntil: "networkidle" }); return;
    case "press": await page.keyboard.press(todo.key); return;
    case "wait": await page.waitForTimeout(todo.ms); return;
    case "click":
      try {
        await aimed(page, todo.aim).click({ timeout: todo.timeout });
      } catch (error) {
        if (!todo.optional) throw error;
        say(`optional click went on: ${error instanceof Error ? (error.message.split("\n")[0] ?? "") : String(error)}`);
      }
      return;
    case "hover": await aimed(page, todo.aim).hover(); return;
    case "fill": await located(page, todo.target).fill(todo.value); return;
    case "type": {
      const field = located(page, todo.target);
      await field.click();
      await field.pressSequentially(todo.value, { delay: 80 });
      return;
    }
    case "select": await page.getByLabel(matcher(todo.label)).selectOption(todo.value); return;
    case "waitText": await page.getByText(matcher(todo.text)).first().waitFor({ timeout: todo.timeout }); return;
    case "waitGone": await page.getByText(matcher(todo.text)).first().waitFor({ state: "hidden", timeout: todo.timeout }); return;
    case "text": say(`TEXT: ${(await page.locator(todo.selector).first().innerText()).slice(0, todo.max)}`); return;
    case "scrollText": await page.getByText(matcher(todo.text), { exact: todo.exact }).nth(todo.nth).scrollIntoViewIfNeeded(); return;
    case "scrollBottom":
      await page.evaluate(() => {
        for (const element of document.querySelectorAll("*")) if (element.scrollHeight > element.clientHeight + 20) element.scrollTop = element.scrollHeight;
        window.scrollTo(0, document.body.scrollHeight);
      });
      return;
    case "openDetails":
      await page.evaluate(() => { for (const details of document.querySelectorAll("details")) details.open = true; });
      return;
  }
}

/** A page in a new context for the segment, signed in as its person's account if it has one. */
async function openedPage(browser: Browser, origin: string, account: Account | undefined, segment: Segment): Promise<Page> {
  const context = await browser.newContext({ viewport: { width: segment.width, height: segment.height }, locale: segment.locale });
  if (account !== undefined) {
    const signIn = await context.request.post(`${origin}/api/accounts/sessions`, {
      data: { email: account.email, password: account.password, transport: "cookie" },
    });
    if (!signIn.ok()) throw new Error(`sign-in failed: ${String(signIn.status())}`);
  }
  const page = await context.newPage();
  page.on("pageerror", (error) => { say(`PAGE ERROR: ${error.message.slice(0, 300)}`); });
  page.on("console", (message) => { if (message.type() === "error") say(`CONSOLE ERROR: ${message.text().slice(0, 300)}`); });
  return page;
}

interface Walk {
  readonly file: string;
  readonly origin: string;
  readonly accounts: string;
  readonly pages: string | undefined;
  readonly out: string;
}

async function walk(given: Walk): Promise<SegmentResult[]> {
  const planned = segments(JSON.parse(fs.readFileSync(given.file, "utf8")));
  const people = accounts(given.accounts);
  const named = pages(given.pages);
  const unseeded = planned.find((segment) => segment.person !== undefined && !people.has(segment.person));
  if (unseeded?.person !== undefined) throw new Error(`the seed made no ${unseeded.person}, and this walk signs in as one`);
  const shots = path.join(given.out, "shots");
  fs.mkdirSync(shots, { recursive: true });
  const browser = await chromium.launch({ headless: true, ...(process.env["CHECK_CHROMIUM"] ? { executablePath: process.env["CHECK_CHROMIUM"] } : {}) });
  const opened = new Map<string, Page>();
  const results: SegmentResult[] = [];
  try {
    for (const [index, segment] of planned.entries()) {
      const account = segment.person === undefined ? undefined : people.get(segment.person);
      const context = `${segment.person ?? "signed out"} ${segment.locale} ${String(segment.width)}x${String(segment.height)}`;
      const page = opened.get(context) ?? await openedPage(browser, given.origin, account, segment);
      opened.set(context, page);
      say(`SEGMENT ${String(index + 1)}: ${context}`);
      let completed = 0;
      try {
        for (const planned of segment.actions) {
          await run(page, given.origin, named, planned.step);
          if (planned.pause > 0) await page.waitForTimeout(planned.pause);
          if (planned.dump) await controls(page);
          if (planned.shot !== undefined) await shoot(page, path.join(shots, `${planned.shot}.png`), planned.full, segment);
          completed += 1;
        }
        results.push({ person: segment.person ?? null, actions: segment.actions.length, completed });
      } catch (error) {
        const message = error instanceof Error ? (error.message.split("\n")[0] ?? "") : String(error);
        say(`ACTION FAILED: ${message}`);
        await page.screenshot({ path: path.join(shots, `failed-${String(index + 1)}.png`) });
        await controls(page);
        results.push({ person: segment.person ?? null, actions: segment.actions.length, completed, failed: { action: completed + 1, error: message } });
        break;
      } finally {
        say(`URL: ${page.url()}`);
      }
    }
  } finally {
    await browser.close();
  }
  return results;
}

const { values, positionals } = parseArgs({
  allowPositionals: true,
  options: { origin: { type: "string" }, accounts: { type: "string" }, out: { type: "string" }, pages: { type: "string" } },
});
const [walkFile] = positionals;
if (walkFile === undefined || values.origin === undefined || values.accounts === undefined || values.out === undefined) {
  console.error("usage: node scripts/sandbox/drive.ts <walk.json> --origin <origin> --accounts <accounts.json> --out <folder> [--pages <pages.json>]");
  process.exit(2);
}
const results = await walk({ file: walkFile, origin: values.origin, accounts: values.accounts, pages: values.pages, out: values.out });
fs.writeFileSync(path.join(values.out, "walk.json"), JSON.stringify({ segments: results }));
const passed = results.length > 0 && results.every((result) => result.failed === undefined);
process.exit(passed ? 0 : 1);
