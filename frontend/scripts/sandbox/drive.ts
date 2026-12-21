// The sandbox's walk driver (scripts/sandbox_runner/README.md): each segment of a walk, signed in
// as its person, in headless Chromium against a sandbox's origin. Shots go to <out>/shots as
// <shot>.png, the walk's verdict to <out>/walk.json, and TEXT, CONTROLS, URL, PAGE ERROR and
// CONSOLE ERROR lines to stdout. Moved from wf-sandbox's drive.mjs. Never headed, never the
// default browser, never prints a password. Its origin is a DMW on this PC and a goto stays on
// it; any other target is refused before a browser starts (F144, ../disposableTarget.mjs).
//
//   node scripts/sandbox/drive.ts <walk.json> --origin <origin> --accounts <accounts.json> --out <folder>
//                                 [--pages <pages.json>]
//
// A segment's person ("as": a name in the seed's accounts; none runs signed out), locale (default
// de-DE), window (width default 1280, height 1000) and theme (an app theme such as "dark", as the
// app keeps it in the browser; default the app's own) pick its browser context: the first segment
// with a combination opens it and signs in, later ones go on where it left off. A person the seed
// didn't make is refused before the browser starts. The walk stops at the first action that
// fails, with failed-<segment>.png and
// the page's controls. A shot name used twice in a walk is refused before anything starts.
// Actions, in order, one per object; any may add "wait": ms (a pause after it), "shot": "name"
// ("full": true grows the window to the tallest scrolling pane first, since the app scrolls
// inside its panes) and "dump": true:
//   {"goto": "/path" or "@page", a page the seed names}  {"press": "Enter"; "Back", "Reload": the browser's}  {"wait": ms}
//   {"click": "text or /regex/i", "role"?: "button|link|tab|option|menuitem|checkbox|radio",
//    "nth"?: 0, "exact"?: false, "optional"?: false}, or {"click": true, "selector": "css", ...}
//   {"hover": "text or /regex/i", "nth"?}, or {"hover": true, "selector": "css", "nth"?}
//   {"mark": "words", "nth"?}, or {"mark": true, "selector": "css", "nth"?}: selects the words (or the
//    element's first line of text) by dragging the mouse over them, as a reader marks a passage
//   {"fill": "value", "label" | "selector", "nth"?}: "@password" types the segment person's own password, which no
//    line, dump, verdict or error shows: every text a walk writes passes walkOutput.ts, which hides each password of
//    the seed's accounts
//   {"select": "an option's text", "label" | "selector", "nth"?}: picks it in a <select>
//   {"attach": "file" or ["file", ...], "label" | "selector", "nth"?, "optional"?: false}: sets
//    a file input's files (a hidden one too), named beside the walk file; `just sandbox walk`
//    reads them from the walk's folder and carries them in "files" (scripts/sandbox_runner/walks.py)
//   {"until": "text or /regex/i", "role"?, "exact"?, "nth"?, "within": ms, "gone"?: false,
//    "clicking"?: "button text"}: waits until it shows ("gone": until it no longer shows), for a
//    real agent's turn; meanwhile clicks each "clicking" button that shows (a tool's approval,
//    each one logged), and fails after "within" ms
//   {"drop": "text or /regex/i", "method"?: "POST", "first"?: "@call"}: the next request whose
//    address (and method) matches reaches the server, and its answer is lost on the way back, as a
//    dropped connection loses it (a retry's walk). "first": just before it reaches the server, an
//    API call as the segment's person, which the seed names as JSON text {"method", "path",
//    "body"}: what someone else did meanwhile; the walk fails unless that call succeeds
//   {"respond": "text or /regex/i", "with": "file", "method"?: "GET", "status"?: 200}: from now on,
//    every matching request is answered with that JSON file (beside the walk; `just sandbox walk`
//    carries its text in "answer"), never reaching the server; a later respond to the same address wins. A
//    staged answer shows the web app, never the server: the log says STAGED, walk.json "staged"
//   {"whole": "row css", "items": "css", "view": "css", "next": "css", "gap"?: 24, "nth"?: 0}: in the row, every
//    item drawn is wholly in its view or wholly out (none cut) and "next" starts within "gap" px after the last in view,
//    inside the window, as a tab strip's buttons do (rowLayout.ts); else the walk fails, naming what is wrong
// Only what walks use is here; README.md says how to add an action.
import fs from "node:fs";
import path from "node:path";
import { parseArgs } from "node:util";
import { chromium, type Browser, type Locator, type Page } from "playwright-core";
import { addressIn, originOrExit } from "../disposableTarget.mjs";
import { abortedByNetworkChange, NETWORK_CHANGED } from "../networkChange.mjs";
import { panelBounds } from "./crop.ts";
import { OWN_PASSWORD, typedValue } from "./ownPassword.ts";
import { complain, hidePasswords, say, verdictText } from "./walkOutput.ts";
import { rowProblems, rowSpans, type RowSelectors } from "./rowLayout.ts";

type AriaRole = "button" | "link" | "tab" | "option" | "menuitem" | "checkbox" | "radio";
const ARIA_ROLES: readonly AriaRole[] = ["button", "link", "tab", "option", "menuitem", "checkbox", "radio"];
const DEFAULT_LOCALE = "de-DE";
const DEFAULT_WIDTH = 1280;
const DEFAULT_HEIGHT = 1000;
// A full shot's window never grows past this, however tall a pane's content is.
const FULL_HEIGHT_CAP = 8000;

// How long a click waits for its target, and a screenshot for its capture.
const CLICK_TIMEOUT = 10000;
const SHOT_TIMEOUT = 60000;
// How long a goto waits for the network to go idle. A held stack serves the web app from source
// through `fleet forward`, so its first load fetches hundreds of modules over the tunnel and took
// more than Playwright's default 30 s (loop L-A, 3 Nov, still loading at 15 s). It bounds a failure
// only: a built app is idle in seconds.
const GOTO_TIMEOUT = 120000;
// No separate GPU process. Fleet hosts' WSL hands Chromium the host's GPU (/dev/dxg). There the
// GPU process stopped the page's frames (D2b), and with --disable-gpu alone it still started and
// crashed at launch, its log ending at the GPU process's sandbox. --disable-gpu and
// --disable-software-rasterizer leave no GL, hardware or SwiftShader, which the app (no WebGL)
// doesn't need. Chromium 156 (headless shell 1248) still runs its display compositor in a GPU
// process then; --in-process-gpu runs it in the browser process instead (Sol, D2b review).
const BROWSER_ARGS = ["--disable-gpu", "--disable-software-rasterizer", "--in-process-gpu"];
// How long the browser's report on its rendering may take before the walk goes on without it.
const REPORT_TIMEOUT = 10000;
// A page whose render loads a host network change aborted (D3, ../networkChange.mjs) is left half
// loaded, so its walk fails by name instead of shooting it.
// Each open page's first render load aborted by a network change since its last goto, by its time.
const networkChanged = new Map<Page, string>();

/** Throws if a host network change aborted the page's loads since its last goto (D3). */
function steady(page: Page): void {
  const at = networkChanged.get(page);
  if (at !== undefined) {
    throw new Error(
      `NETWORK CHANGED: a host network change aborted this page's loads at ${at} (${NETWORK_CHANGED}); rerun the walk once`,
    );
  }
}

/** Where a fill types: the field by its label, or a CSS selector. */
type Field =
  | { readonly by: "label"; readonly label: string; readonly nth: number }
  | { readonly by: "selector"; readonly selector: string; readonly nth: number };
/** A file an attach sets: its name and content, as the walk carries it. */
interface Attached {
  readonly name: string;
  readonly content: Buffer;
}
/** What a click or hover is aimed at: a text (or /regex/) with an optional role, or a CSS selector. */
type Aim =
  | {
      readonly by: "text";
      readonly text: string;
      readonly role: AriaRole | undefined;
      readonly exact: boolean;
      readonly nth: number;
    }
  | { readonly by: "selector"; readonly selector: string; readonly nth: number };
type Step =
  | { readonly kind: "goto"; readonly path: string }
  | { readonly kind: "press"; readonly key: string }
  | { readonly kind: "wait"; readonly ms: number }
  | { readonly kind: "click"; readonly aim: Aim; readonly optional: boolean }
  | { readonly kind: "hover"; readonly aim: Aim }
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
interface Segment {
  // A name in the seed's accounts, or undefined: signed out.
  readonly person: string | undefined;
  readonly locale: string;
  readonly width: number;
  readonly height: number;
  // The app theme the browser keeps (`THEME_STORAGE_KEY` in src/theme/themeTypes.ts); undefined: the app's default.
  readonly theme: string | undefined;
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
    const ownPassword = actions.some((entry: unknown) => fieldsOf(entry, where)["fill"] === OWN_PASSWORD);
    if (person === undefined && ownPassword) throw new Error(`${where}: "${OWN_PASSWORD}" needs a person ("as")`);
    return {
      person,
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

/** The people the seed made, by the names its walks sign in as. */
function accounts(file: string): Map<string, Account> {
  const people = fieldsOf(JSON.parse(fs.readFileSync(file, "utf8")), "the accounts");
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

function located(page: Page, where: Field): Locator {
  const found = where.by === "selector" ? page.locator(where.selector) : page.getByLabel(matcher(where.label));
  return found.nth(where.nth);
}

function aimed(page: Page, at: Aim): Locator {
  if (at.by === "selector") return page.locator(at.selector).nth(at.nth);
  const found =
    at.role === undefined
      ? page.getByText(matcher(at.text), { exact: at.exact })
      : page.getByRole(at.role, { name: matcher(at.text), exact: at.exact });
  return found.nth(at.nth);
}

/** Drags the mouse over the aimed words, or the aimed element's first text, so the page sees a reader's selection. */
async function mark(page: Page, at: Aim): Promise<void> {
  const holder = aimed(page, at);
  await holder.scrollIntoViewIfNeeded({ timeout: CLICK_TIMEOUT });
  const words = at.by === "text" && !at.text.startsWith("/") ? at.text : null;
  const ends = await holder.evaluate((element, wanted) => {
    const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
    const nodes: Text[] = [];
    for (let node = walker.nextNode(); node !== null; node = walker.nextNode()) nodes.push(node as Text);
    // The element's first text, or the words, which may run over several text nodes, as a view splits its text at
    // its marks: a reader's drag crosses them.
    const first = nodes.find((node) => /\S/.test(node.data));
    const whole = nodes.map((node) => node.data).join("");
    const start = wanted === null ? -1 : whole.indexOf(wanted);
    const place = (offset: number) => {
      let passed = 0;
      for (const node of nodes) {
        if (offset <= passed + node.length) return { node, offset: offset - passed };
        passed += node.length;
      }
      return null;
    };
    const from =
      wanted === null
        ? first === undefined
          ? null
          : { node: first, offset: first.data.search(/\S/) }
        : start < 0
          ? null
          : place(start + 1);
    const to =
      wanted === null
        ? first === undefined
          ? null
          : { node: first, offset: first.data.trimEnd().length }
        : start < 0
          ? null
          : place(start + wanted.length);
    if (from === null || to === null) return null;
    const range = document.createRange();
    range.setStart(from.node, wanted === null ? from.offset : from.offset - 1);
    range.setEnd(to.node, to.offset);
    const rects = range.getClientRects();
    const head = rects[0];
    const tail = rects[rects.length - 1];
    if (head === undefined || tail === undefined) return null;
    return {
      from: { x: head.left + 1, y: head.top + head.height / 2 },
      to: { x: tail.right - 1, y: tail.top + tail.height / 2 },
    };
  }, words);
  if (ends === null) throw new Error(`nothing to mark in ${JSON.stringify(at)}`);
  await page.mouse.move(ends.from.x, ends.from.y);
  await page.mouse.down();
  await page.mouse.move(ends.to.x, ends.to.y, { steps: 8 });
  await page.mouse.up();
}

async function controls(page: Page): Promise<void> {
  const found = await page.evaluate(() => {
    const visible = (element: Element): boolean => {
      const box = element.getBoundingClientRect();
      return box.width > 0 && box.height > 0 && getComputedStyle(element).visibility !== "hidden";
    };
    // The first name that isn't empty, as a person reads the control.
    const name = (element: Element): string =>
      (
        element.getAttribute("aria-label") ||
        (element instanceof HTMLElement ? element.innerText : "") ||
        element.getAttribute("placeholder") ||
        ""
      )
        .trim()
        .replace(/\s+/g, " ")
        .slice(0, 80);
    const selector =
      "button, a[href], input, textarea, select, [role=tab], [role=option], [role=menuitem], [role=checkbox], [role=radio], [role=combobox]";
    return [...document.querySelectorAll(selector)].filter(visible).map((element) => {
      const disabled = element instanceof HTMLButtonElement && element.disabled ? "(disabled)" : "";
      return `${element.getAttribute("role") ?? element.tagName.toLowerCase()}${disabled}: ${name(element)}`;
    });
  });
  say(`CONTROLS: ${JSON.stringify([...new Set(found)])}`);
}

/** How the browser composites, by Chromium's own report within REPORT_TIMEOUT: the log shows a
 * walk's rendering path. */
async function compositing(browser: Browser): Promise<string> {
  const report = async (): Promise<string> => {
    const session = await browser.newBrowserCDPSession();
    const { gpu } = await session.send("SystemInfo.getInfo");
    await session.detach();
    return gpu.featureStatus?.["gpu_compositing"] ?? "not reported";
  };
  const late = new Promise<string>((resolve) =>
    setTimeout(() => {
      resolve(`not read within ${String(REPORT_TIMEOUT)} ms`);
    }, REPORT_TIMEOUT),
  );
  try {
    return await Promise.race([report(), late]);
  } catch (error) {
    return `not read (${firstLine(error)})`;
  }
}

function firstLine(error: unknown): string {
  return error instanceof Error ? (error.message.split("\n")[0] ?? "") : String(error);
}

/** Rejects with a named failure if the browser goes away before `closing()` says the walk closes
 * it: a crash, or its GPU process taking it down. Without it, a dead browser left the walk's
 * calls pending and node exited with no verdict (D2b). */
function lostBrowser(browser: Browser, closing: () => boolean): Promise<never> {
  const lost = new Promise<never>((_resolve, reject) => {
    browser.on("disconnected", () => {
      if (!closing()) reject(new Error("BROWSER GONE: Chromium exited during the walk; its stderr is in this log"));
    });
  });
  lost.catch(() => undefined);
  return lost;
}

/** One capture of the window, still: animations stopped and the caret hidden, so a page that
 * keeps animating can't hold it open. A full shot has grown the window to the whole page, so
 * the window is all there is to capture. */
async function capture(page: Page, file: string): Promise<void> {
  await page.screenshot({ path: file, animations: "disabled", caret: "hide", timeout: SHOT_TIMEOUT });
}

/** The shot; a full one first grows the window to the tallest pane's content, the document's
 * included, so the window holds all of it, then restores the window. */
async function shoot(
  page: Page,
  file: string,
  full: boolean,
  segment: Segment,
  clip: string | undefined,
): Promise<void> {
  await page.waitForTimeout(500);
  if (clip !== undefined) {
    const bounds = await panelBounds(page, clip);
    await page.screenshot({ path: file, clip: bounds, animations: "disabled", caret: "hide", timeout: SHOT_TIMEOUT });
    fs.writeFileSync(`${file}.json`, JSON.stringify({ selector: clip, bounds, viewport: page.viewportSize() }));
    return;
  }
  if (!full) {
    await capture(page, file);
    return;
  }
  const tallest = await page.evaluate(() =>
    Math.max(
      ...[...document.querySelectorAll("*")].map(
        (element) => element.scrollHeight - element.clientHeight + window.innerHeight,
      ),
    ),
  );
  await page.setViewportSize({
    width: segment.width,
    height: Math.min(Math.max(tallest, segment.height), FULL_HEIGHT_CAP),
  });
  await page.waitForTimeout(300);
  await capture(page, file);
  await page.setViewportSize({ width: segment.width, height: segment.height });
}

async function run(
  page: Page,
  origin: string,
  named: Map<string, string>,
  todo: Step,
  password: string | undefined,
): Promise<void> {
  switch (todo.kind) {
    case "goto": {
      const address = todo.path.startsWith("@") ? named.get(todo.path.slice(1)) : todo.path;
      if (address === undefined) throw new Error(`the seed names no page ${todo.path}`);
      // A fresh page load: what a network change aborted before it doesn't touch it.
      networkChanged.delete(page);
      await page.goto(addressIn(origin, address), { waitUntil: "networkidle", timeout: GOTO_TIMEOUT });
      return;
    }
    case "press":
      if (todo.key === "Reload") networkChanged.delete(page);
      await (todo.key === "Back"
        ? page.goBack()
        : todo.key === "Reload"
          ? page.reload({ waitUntil: "networkidle", timeout: GOTO_TIMEOUT })
          : page.keyboard.press(todo.key));
      return;
    case "wait":
      await page.waitForTimeout(todo.ms);
      return;
    case "click":
      try {
        await aimed(page, todo.aim).click({ timeout: CLICK_TIMEOUT });
      } catch (error) {
        if (!todo.optional) throw error;
        say(`optional click went on: ${firstLine(error)}`);
      }
      return;
    case "hover":
      await aimed(page, todo.aim).hover();
      return;
    case "mark":
      await mark(page, todo.aim);
      return;
    case "fill": {
      await located(page, todo.field).fill(typedValue(todo.value, password));
      return;
    }
    case "select":
      await located(page, todo.field).selectOption({ label: todo.option });
      return;
    case "attach":
      try {
        const files = todo.files.map((file) => ({
          name: file.name,
          mimeType: "application/octet-stream",
          buffer: file.content,
        }));
        await located(page, todo.field).setInputFiles(files, { timeout: CLICK_TIMEOUT });
      } catch (error) {
        if (!todo.optional) throw error;
        say(`optional attach went on: ${firstLine(error)}`);
      }
      return;
    case "until":
      await until(page, todo);
      return;
    case "drop":
      await dropAnswer(page, todo, async () => {
        if (todo.first !== undefined) await request(page, origin, named, todo.first);
      });
      return;
    case "respond":
      await respond(page, todo);
      return;
    case "whole": {
      const problems = rowProblems(await rowSpans(page, todo.selectors), todo.gap);
      if (problems.length > 0) throw new Error(`${todo.selectors.row}: ${problems.join("; ")}`);
      say(`WHOLE ${todo.selectors.row}: every item whole, ${todo.selectors.next} right after the last in view`);
      return;
    }
  }
}

// The addresses a respond answered in this walk: a staged picture is never read as the server's.
const staged = new Set<string>();

/** Answers every matching request with the walk's file from now on, without the server. */
async function respond(page: Page, todo: Extract<Step, { kind: "respond" }>): Promise<void> {
  const address = matcher(todo.address);
  const matches = (url: URL): boolean =>
    typeof address === "string" ? url.href.includes(address) : address.test(url.href);
  await page.route(matches, async (route) => {
    if (todo.method !== undefined && route.request().method() !== todo.method) {
      await route.fallback();
      return;
    }
    if (!staged.has(todo.address))
      say(
        `STAGED the answer to ${route.request().method()} ${route.request().url()}: ${String(todo.status)}, not the server's`,
      );
    staged.add(todo.address);
    await route.fulfill({ status: todo.status, contentType: "application/json", body: todo.body });
  });
}

/** Lets the next matching request reach the server, after `first`, and loses its answer, once. */
async function dropAnswer(
  page: Page,
  todo: Extract<Step, { kind: "drop" }>,
  first: () => Promise<void>,
): Promise<void> {
  const address = matcher(todo.address);
  let armed = true;
  const matches = (url: URL): boolean =>
    armed && (typeof address === "string" ? url.href.includes(address) : address.test(url.href));
  await page.route(matches, async (route) => {
    if (!armed || (todo.method !== undefined && route.request().method() !== todo.method)) {
      await route.fallback();
      return;
    }
    armed = false;
    await first();
    const answer = await route.fetch();
    say(`DROPPED the answer to ${route.request().method()} ${route.request().url()}: ${String(answer.status())}`);
    await route.abort("connectionreset");
  });
}

/** The seed's named call, as the signed-in person, with the session's CSRF token. */
async function request(page: Page, origin: string, named: Map<string, string>, name: string): Promise<void> {
  const text = name.startsWith("@") ? named.get(name.slice(1)) : undefined;
  if (text === undefined) throw new Error(`the seed names no call ${name}`);
  const call = fieldsOf(JSON.parse(text), name);
  const method = String(call["method"]);
  const target = addressIn(origin, String(call["path"]));
  const session = await page.request.get(addressIn(origin, "/api/accounts/sessions/current"));
  const token = String(fieldsOf(await session.json(), "the session")["csrf_token"]);
  const answer = await page.request.fetch(target, { method, data: call["body"], headers: { "X-CSRF-Token": token } });
  say(`REQUEST ${method} ${target}: ${String(answer.status())}`);
  if (!answer.ok())
    throw new Error(`${method} ${target} answered ${String(answer.status())}: ${(await answer.text()).slice(0, 300)}`);
}

/** How often `until` looks again while it waits. */
const UNTIL_POLL = 2000;

/** Until its target shows (or, `gone`, no longer shows), clicking each `clicking` button that
 * shows meanwhile; fails after `within` ms. */
async function until(page: Page, todo: Extract<Step, { kind: "until" }>): Promise<void> {
  const deadline = Date.now() + todo.within;
  const button =
    todo.clicking === undefined ? undefined : page.getByRole("button", { name: todo.clicking, exact: true }).first();
  for (;;) {
    steady(page);
    if ((await aimed(page, todo.aim).isVisible()) !== todo.gone) return;
    if (button !== undefined && (await button.isVisible())) {
      await button.click({ timeout: CLICK_TIMEOUT });
      say(`UNTIL clicked ${todo.clicking ?? ""} at ${new Date().toISOString()}`);
    }
    if (Date.now() > deadline)
      throw new Error(`${todo.gone ? "still shown after" : "not shown within"} ${String(todo.within)} ms`);
    await page.waitForTimeout(UNTIL_POLL);
  }
}

/** A page in a new context for the segment, signed in as its person's account if it has one. */
async function openedPage(
  browser: Browser,
  origin: string,
  account: Account | undefined,
  segment: Segment,
): Promise<Page> {
  const context = await browser.newContext({
    viewport: { width: segment.width, height: segment.height },
    locale: segment.locale,
  });
  if (segment.theme !== undefined)
    await context.addInitScript(
      ([key, theme]) => {
        window.localStorage.setItem(key, theme);
      },
      ["app.theme", segment.theme] as const,
    );
  if (account !== undefined) {
    const signIn = await context.request.post(`${origin}/api/accounts/sessions`, {
      data: { email: account.email, password: account.password, transport: "cookie" },
    });
    if (!signIn.ok()) throw new Error(`sign-in failed: ${String(signIn.status())}`);
  }
  const page = await context.newPage();
  page.on("requestfailed", (request) => {
    if (abortedByNetworkChange(request) && !networkChanged.has(page))
      networkChanged.set(page, new Date().toISOString());
  });
  page.on("pageerror", (error) => {
    say(`PAGE ERROR: ${error.message.slice(0, 300)}`);
  });
  page.on("console", (message) => {
    if (message.type() === "error") say(`CONSOLE ERROR: ${message.text().slice(0, 300)}`);
  });
  return page;
}

interface Walk {
  readonly file: string;
  readonly origin: string;
  readonly accounts: string;
  readonly pages: string | undefined;
  readonly out: string;
}

/** The walk's segments in one browser, each segment's result into `results` as it ends; throws
 * when the walk can't go on at all (no browser, or the browser gone). */
async function walk(given: Walk, results: SegmentResult[]): Promise<void> {
  const planned = segments(JSON.parse(fs.readFileSync(given.file, "utf8")));
  const people = accounts(given.accounts);
  const named = pages(given.pages);
  const unseeded = planned.find((segment) => segment.person !== undefined && !people.has(segment.person));
  if (unseeded?.person !== undefined)
    throw new Error(`the seed made no ${unseeded.person}, and this walk signs in as one`);
  const shots = path.join(given.out, "shots");
  fs.mkdirSync(shots, { recursive: true });
  const browser = await chromium.launch({
    headless: true,
    args: BROWSER_ARGS,
    ...(process.env["CHECK_CHROMIUM"] ? { executablePath: process.env["CHECK_CHROMIUM"] } : {}),
  });
  let closing = false;
  const lost = lostBrowser(browser, () => closing);
  try {
    await Promise.race([
      segmentsIn(browser, { origin: given.origin, segments: planned, people, named, shots }, results),
      lost,
    ]);
  } finally {
    closing = true;
    await browser.close();
  }
}

/** A walk read and checked before its browser starts. */
interface Prepared {
  readonly origin: string;
  readonly segments: readonly Segment[];
  readonly people: Map<string, Account>;
  readonly named: Map<string, string>;
  readonly shots: string;
}

async function segmentsIn(browser: Browser, prepared: Prepared, results: SegmentResult[]): Promise<void> {
  say(`GPU COMPOSITING: ${await compositing(browser)} (launched with ${BROWSER_ARGS.join(" ")})`);
  const opened = new Map<string, Page>();
  for (const [index, segment] of prepared.segments.entries()) {
    const account = segment.person === undefined ? undefined : prepared.people.get(segment.person);
    const context = `${segment.person ?? "signed out"} ${segment.locale} ${String(segment.width)}x${String(segment.height)}${segment.theme === undefined ? "" : ` ${segment.theme}`}`;
    const page = opened.get(context) ?? (await openedPage(browser, prepared.origin, account, segment));
    opened.set(context, page);
    say(`SEGMENT ${String(index + 1)}: ${context}`);
    let completed = 0;
    try {
      for (const planned of segment.actions) {
        await run(page, prepared.origin, prepared.named, planned.step, account?.password);
        if (planned.pause > 0) await page.waitForTimeout(planned.pause);
        steady(page);
        if (planned.dump) await controls(page);
        if (planned.shot !== undefined) {
          await shoot(page, path.join(prepared.shots, `${planned.shot}.png`), planned.full, segment, planned.clip);
          steady(page);
        }
        completed += 1;
      }
      results.push({ person: segment.person ?? null, actions: segment.actions.length, completed });
    } catch (error) {
      const message = firstLine(error);
      say(`ACTION FAILED: ${message}`);
      // Playwright's call log, below the first line, names the stage a timeout hung in (D2b).
      if (error instanceof Error) {
        for (const line of error.message.split("\n").slice(1)) say(`  ${line}`);
      }
      results.push({
        person: segment.person ?? null,
        actions: segment.actions.length,
        completed,
        failed: { action: completed + 1, error: message },
      });
      // The failure's evidence, as far as the page still gives it: it never hides the verdict.
      try {
        await capture(page, path.join(prepared.shots, `failed-${String(index + 1)}.png`));
        await controls(page);
      } catch (evidence) {
        say(`NO FAILURE SHOT: ${firstLine(evidence)}`);
      }
      break;
    } finally {
      say(`URL: ${page.url()}`);
    }
  }
}

const { values, positionals } = parseArgs({
  allowPositionals: true,
  options: {
    origin: { type: "string" },
    accounts: { type: "string" },
    out: { type: "string" },
    pages: { type: "string" },
  },
});
const [walkFile] = positionals;
if (
  walkFile === undefined ||
  values.origin === undefined ||
  values.accounts === undefined ||
  values.out === undefined
) {
  complain(
    "usage: node scripts/sandbox/drive.ts <walk.json> --origin <origin> --accounts <accounts.json> --out <folder> [--pages <pages.json>]",
  );
  process.exit(2);
}
const origin = originOrExit(values.origin);
// The verdict is written whatever ends the walk: a walk that couldn't go on says why.
const results: SegmentResult[] = [];
let walkFailure: string | undefined;
try {
  await walk({ file: walkFile, origin, accounts: values.accounts, pages: values.pages, out: values.out }, results);
} catch (error) {
  walkFailure = firstLine(error);
  say(`WALK FAILED: ${walkFailure}`);
}
fs.writeFileSync(
  path.join(values.out, "walk.json"),
  verdictText({
    segments: results,
    ...(staged.size === 0 ? {} : { staged: [...staged] }),
    ...(walkFailure === undefined ? {} : { failed: walkFailure }),
  }),
);
const passed =
  walkFailure === undefined && results.length > 0 && results.every((result) => result.failed === undefined);
process.exit(passed ? 0 : 1);
