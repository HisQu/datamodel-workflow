// The sandbox's walk driver (scripts/sandbox_runner/README.md): each segment of a walk, signed in
// as its role, in headless Chromium against a sandbox's origin. Shots go to <out>/shots, the
// walk's verdict to <out>/walk.json, and TEXT, CONTROLS and URL lines to stdout. Moved from
// wf-sandbox's drive.mjs. Never headed, never the default browser, never prints a password.
//
//   node scripts/sandbox/drive.ts <walk.json> --origin <origin> --accounts <accounts.json> --out <folder>
//
// A role's first segment opens its browser context in the segment's locale (default de-DE); its
// later segments go on in that context, at the page where the last one ended. The walk stops at
// the first action that fails, with a screenshot and the page's controls.
// Actions, in order; any may add "shot": "name" (with "full": true for the whole page) and "dump": true:
//   {"goto": "/path"}  {"reload": true}  {"press": "Enter"}  {"wait": ms}
//   {"click": "text or /regex/i", "role"?: "button|link|tab|option|menuitem|checkbox|radio",
//    "nth"?: 0, "exact"?: false, "optional"?: false, "timeout"?: 10000}
//   {"fill": "value", "label"? | "placeholder"? | "selector"?, "nth"?}   {"type": ...as fill, key by key}
//   {"select": "value", "label": "..."}
//   {"waitText": "text or /regex/", "timeout"?: 60000}   {"waitGone": ...as waitText}
//   {"text": "css", "max"?: 3000}   {"scrollText": "text", "exact"?, "nth"?}
//   {"scrollBottom": true}   {"openDetails": true}
import fs from "node:fs";
import path from "node:path";
import { parseArgs } from "node:util";
import { chromium, type Browser, type Locator, type Page } from "playwright-core";

type Role = "administrator" | "historian";
type AriaRole = "button" | "link" | "tab" | "option" | "menuitem" | "checkbox" | "radio";
const ROLES: readonly Role[] = ["administrator", "historian"];
const ARIA_ROLES: readonly AriaRole[] = ["button", "link", "tab", "option", "menuitem", "checkbox", "radio"];
const DEFAULT_LOCALE = "de-DE";

interface Target {
  readonly label: string | undefined;
  readonly placeholder: string | undefined;
  readonly selector: string | undefined;
  readonly nth: number;
}
type Step =
  | { readonly kind: "goto"; readonly path: string }
  | { readonly kind: "reload" | "scrollBottom" | "openDetails" }
  | { readonly kind: "press"; readonly key: string }
  | { readonly kind: "wait"; readonly ms: number }
  | {
      readonly kind: "click";
      readonly text: string;
      readonly role: AriaRole | undefined;
      readonly nth: number;
      readonly exact: boolean;
      readonly optional: boolean;
      readonly timeout: number;
    }
  | { readonly kind: "fill" | "type"; readonly value: string; readonly target: Target }
  | { readonly kind: "select"; readonly value: string; readonly label: string }
  | { readonly kind: "waitText" | "waitGone"; readonly text: string; readonly timeout: number }
  | { readonly kind: "text"; readonly selector: string; readonly max: number }
  | { readonly kind: "scrollText"; readonly text: string; readonly exact: boolean; readonly nth: number };
interface Action {
  readonly step: Step;
  readonly shot: string | undefined;
  readonly full: boolean;
  readonly dump: boolean;
}
interface Segment {
  readonly role: Role;
  readonly locale: string;
  readonly actions: readonly Action[];
}
interface Account {
  readonly email: string;
  readonly password: string;
}
interface SegmentResult {
  readonly role: Role;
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

function step(fields: Fields): Step {
  if ("goto" in fields) return { kind: "goto", path: text(fields, "goto") };
  if ("reload" in fields) return { kind: "reload" };
  if ("scrollBottom" in fields) return { kind: "scrollBottom" };
  if ("openDetails" in fields) return { kind: "openDetails" };
  if ("press" in fields) return { kind: "press", key: text(fields, "press") };
  if ("wait" in fields) return { kind: "wait", ms: count(fields, "wait", 0) };
  if ("click" in fields) {
    return {
      kind: "click",
      text: text(fields, "click"),
      role: ariaRole(fields),
      nth: count(fields, "nth", 0),
      exact: flag(fields, "exact"),
      optional: flag(fields, "optional"),
      timeout: count(fields, "timeout", 10000),
    };
  }
  if ("fill" in fields) return { kind: "fill", value: text(fields, "fill"), target: target(fields) };
  if ("type" in fields) return { kind: "type", value: text(fields, "type"), target: target(fields) };
  if ("select" in fields) return { kind: "select", value: text(fields, "select"), label: text(fields, "label") };
  if ("waitText" in fields) return { kind: "waitText", text: text(fields, "waitText"), timeout: count(fields, "timeout", 60000) };
  if ("waitGone" in fields) return { kind: "waitGone", text: text(fields, "waitGone"), timeout: count(fields, "timeout", 60000) };
  if ("text" in fields) return { kind: "text", selector: text(fields, "text"), max: count(fields, "max", 3000) };
  if ("scrollText" in fields) {
    return { kind: "scrollText", text: text(fields, "scrollText"), exact: flag(fields, "exact"), nth: count(fields, "nth", 0) };
  }
  throw new Error(`no action this driver knows in ${Object.keys(fields).join(", ")}`);
}

function action(value: unknown, where: string): Action {
  const fields = fieldsOf(value, where);
  try {
    return { step: step(fields), shot: optionalText(fields, "shot"), full: flag(fields, "full"), dump: flag(fields, "dump") };
  } catch (error) {
    throw new Error(`${where}: ${error instanceof Error ? error.message : String(error)}`, { cause: error });
  }
}

function segments(walk: unknown): Segment[] {
  const listed = fieldsOf(walk, "the walk")["segments"];
  if (!Array.isArray(listed)) throw new Error("the walk's segments are a list");
  return listed.map((value: unknown, index) => {
    const fields = fieldsOf(value, `segment ${String(index + 1)}`);
    const role = ROLES.find((known) => known === fields["as"]);
    if (role === undefined) throw new Error(`segment ${String(index + 1)}: "as" is one of ${ROLES.join(", ")}`);
    const actions = fields["actions"];
    if (!Array.isArray(actions)) throw new Error(`segment ${String(index + 1)}: "actions" is a list`);
    return {
      role,
      locale: optionalText(fields, "locale") ?? DEFAULT_LOCALE,
      actions: actions.map((entry: unknown, number) => action(entry, `segment ${String(index + 1)}, action ${String(number + 1)}`)),
    };
  });
}

function accounts(file: string): Map<Role, Account> {
  const people = fieldsOf(JSON.parse(fs.readFileSync(file, "utf8")), "the accounts");
  return new Map(ROLES.map((role) => {
    const person = fieldsOf(people[role], `the ${role}'s account`);
    return [role, { email: text(person, "email"), password: text(person, "password") }];
  }));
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

async function run(page: Page, origin: string, todo: Step): Promise<void> {
  switch (todo.kind) {
    case "goto": await page.goto(origin + todo.path, { waitUntil: "networkidle" }); return;
    case "reload": await page.reload({ waitUntil: "networkidle" }); return;
    case "press": await page.keyboard.press(todo.key); return;
    case "wait": await page.waitForTimeout(todo.ms); return;
    case "click": {
      const found = todo.role === undefined
        ? page.getByText(matcher(todo.text), { exact: todo.exact })
        : page.getByRole(todo.role, { name: matcher(todo.text), exact: todo.exact });
      try {
        await found.nth(todo.nth).click({ timeout: todo.timeout });
      } catch (error) {
        if (!todo.optional) throw error;
        say(`optional click went on: ${error instanceof Error ? (error.message.split("\n")[0] ?? "") : String(error)}`);
      }
      return;
    }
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

async function signedInPage(browser: Browser, origin: string, account: Account, locale: string): Promise<Page> {
  const context = await browser.newContext({ viewport: { width: 1280, height: 800 }, locale });
  const signIn = await context.request.post(`${origin}/api/accounts/sessions`, {
    data: { email: account.email, password: account.password, transport: "cookie" },
  });
  if (!signIn.ok()) throw new Error(`sign-in failed: ${String(signIn.status())}`);
  const page = await context.newPage();
  page.on("pageerror", (error) => { say(`PAGE ERROR: ${error.message.slice(0, 300)}`); });
  return page;
}

async function walk(walkFile: string, origin: string, accountsFile: string, out: string): Promise<SegmentResult[]> {
  const planned = segments(JSON.parse(fs.readFileSync(walkFile, "utf8")));
  const people = accounts(accountsFile);
  const shots = path.join(out, "shots");
  fs.mkdirSync(shots, { recursive: true });
  const browser = await chromium.launch({ headless: true, ...(process.env["CHECK_CHROMIUM"] ? { executablePath: process.env["CHECK_CHROMIUM"] } : {}) });
  const pages = new Map<Role, Page>();
  const results: SegmentResult[] = [];
  try {
    for (const [index, segment] of planned.entries()) {
      const prefix = path.join(shots, `${String(index + 1).padStart(2, "0")}-${segment.role}`);
      const account = people.get(segment.role);
      if (account === undefined) throw new Error(`no account for ${segment.role}`);
      const page = pages.get(segment.role) ?? await signedInPage(browser, origin, account, segment.locale);
      pages.set(segment.role, page);
      say(`SEGMENT ${String(index + 1)}: ${segment.role}`);
      let completed = 0;
      let shot = 0;
      try {
        for (const planned of segment.actions) {
          await run(page, origin, planned.step);
          if (planned.dump) await controls(page);
          if (planned.shot !== undefined) {
            await page.waitForTimeout(500);
            shot += 1;
            await page.screenshot({ path: `${prefix}-${String(shot).padStart(2, "0")}-${planned.shot}.png`, fullPage: planned.full });
          }
          completed += 1;
        }
        results.push({ role: segment.role, actions: segment.actions.length, completed });
      } catch (error) {
        const message = error instanceof Error ? (error.message.split("\n")[0] ?? "") : String(error);
        say(`ACTION FAILED: ${message}`);
        await page.screenshot({ path: `${prefix}-failed.png` });
        await controls(page);
        results.push({ role: segment.role, actions: segment.actions.length, completed, failed: { action: completed + 1, error: message } });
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
  options: { origin: { type: "string" }, accounts: { type: "string" }, out: { type: "string" } },
});
const [walkFile] = positionals;
if (walkFile === undefined || values.origin === undefined || values.accounts === undefined || values.out === undefined) {
  console.error("usage: node scripts/sandbox/drive.ts <walk.json> --origin <origin> --accounts <accounts.json> --out <folder>");
  process.exit(2);
}
const results = await walk(walkFile, values.origin, values.accounts, values.out);
fs.writeFileSync(path.join(values.out, "walk.json"), JSON.stringify({ segments: results }));
const passed = results.length > 0 && results.every((result) => result.failed === undefined);
process.exit(passed ? 0 : 1);
