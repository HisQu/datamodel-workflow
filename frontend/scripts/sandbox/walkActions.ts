// What a walk does on a page: its actions, its shots and the lines it writes. Moved from drive.ts.
import fs from "node:fs";
import { type APIResponse, type Locator, type Page } from "playwright-core";
import { addressIn } from "../disposableTarget.mjs";
import { NETWORK_CHANGED } from "../networkChange.mjs";
import { panelBounds } from "./crop.ts";
import { rowProblems, rowSpans } from "./rowLayout.ts";
import {
  fieldsOf,
  matcher,
  OWN_EMAIL,
  type Account,
  type Aim,
  type Field,
  type Segment,
  type Step,
} from "./walkFormat.ts";
import { cut, jsonText, lines, OWN_PASSWORD, say } from "./walkOutput.ts";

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
// A page whose render loads a host network change aborted (D3, ../networkChange.mjs) is left half
// loaded, so its walk fails by name instead of shooting it.
// Each open page's first render load aborted by a network change since its last goto, by its time.
export const networkChanged = new Map<Page, string>();

/** Throws if a host network change aborted the page's loads since its last goto (D3). */
export function steady(page: Page): void {
  const at = networkChanged.get(page);
  if (at !== undefined) {
    throw new Error(
      `NETWORK CHANGED: a host network change aborted this page's loads at ${at} (${NETWORK_CHANGED}); ` +
        "rerun the walk once",
    );
  }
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

export async function controls(page: Page): Promise<void> {
  const found = await page.evaluate(() => {
    const visible = (element: Element): boolean => {
      const box = element.getBoundingClientRect();
      return box.width > 0 && box.height > 0 && getComputedStyle(element).visibility !== "hidden";
    };
    // The first name that isn't empty, as a person reads the control; cut() closes up its spaces.
    const name = (element: Element): string =>
      element.getAttribute("aria-label") ||
      (element instanceof HTMLElement ? element.innerText : "") ||
      element.getAttribute("placeholder") ||
      "";
    const selector =
      "button, a[href], input, textarea, select, " +
      "[role=tab], [role=option], [role=menuitem], [role=checkbox], [role=radio], [role=combobox]";
    return [...document.querySelectorAll(selector)].filter(visible).map((element) => {
      const disabled = element instanceof HTMLButtonElement && element.disabled ? "(disabled)" : "";
      return {
        kind: `${element.getAttribute("role") ?? element.tagName.toLowerCase()}${disabled}`,
        name: name(element),
      };
    });
  });
  // Each name is cut, and the list serialised, only after its passwords are hidden (walkOutput.ts).
  say(`CONTROLS: ${jsonText([...new Set(found.map((control) => `${control.kind}: ${cut(control.name, 80)}`))])}`);
}
export function firstLine(error: unknown): string {
  return error instanceof Error ? (lines(error.message)[0] ?? "") : lines(String(error)).join(" ");
}

/** One capture of the window, still: animations stopped and the caret hidden, so a page that
 * keeps animating can't hold it open. A full shot has grown the window to the whole page, so
 * the window is all there is to capture. */
export async function capture(page: Page, file: string): Promise<void> {
  await page.screenshot({ path: file, animations: "disabled", caret: "hide", timeout: SHOT_TIMEOUT });
}

/** The shot; a full one first grows the window to the tallest pane's content, the document's
 * included, so the window holds all of it, then restores the window. */
export async function shoot(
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

/** What a fill types: for "@email" and "@password", the segment person's own; any other value as written. */
function typed(value: string, account: Account | undefined): string {
  if (value !== OWN_EMAIL && value !== OWN_PASSWORD) return value;
  if (account === undefined) throw new Error(`"${value}" types what the segment's person signs in with`);
  return value === OWN_EMAIL ? account.email : account.password;
}

/** The field as the walk names it, never what it holds. */
function fieldName(where: Field): string {
  return where.by === "selector" ? `the field ${where.selector}` : `the field labelled ${where.label}`;
}

/** Types the value. The person's password goes only into a password field, so a shot shows it as dots. As fill()
 * does, it first waits until the field is visible, stable and enabled (a trial click, which clicks nothing). Then the
 * field is found once, and one step in the page checks that it is still that enabled password input and only then
 * sets the value, so nothing can change between the check and the write. React reads a value set so through the
 * input's own setter and the events a typing person causes. */
async function fill(page: Page, where: Field, value: string, account: Account | undefined): Promise<void> {
  const field = located(page, where);
  if (value !== OWN_PASSWORD) {
    await field.fill(typed(value, account));
    return;
  }
  try {
    await field.click({ trial: true, timeout: CLICK_TIMEOUT });
  } catch {
    const within = `within ${String(CLICK_TIMEOUT)} ms`;
    throw new Error(`"${OWN_PASSWORD}" found no visible, enabled field: ${fieldName(where)}, ${within}`);
  }
  const element = await field.elementHandle({ timeout: CLICK_TIMEOUT });
  const outcome = await element.evaluate(
    (input, password) => {
      if (!(input instanceof HTMLInputElement) || !input.isConnected || input.matches(":disabled") || input.readOnly)
        return "not ready";
      input.focus();
      // After focus, which a page may answer: the type the value meets is the one checked.
      if (input.type !== "password") return "not a password field";
      if (document.activeElement !== input) return "not ready";
      // The input's own value setter, which React's value tracking watches, applied to this input.
      if (!Reflect.set(HTMLInputElement.prototype, "value", password, input)) return "not ready";
      input.dispatchEvent(new Event("input", { bubbles: true }));
      input.dispatchEvent(new Event("change", { bubbles: true }));
      return "written";
    },
    typed(value, account),
  );
  if (outcome === "not a password field")
    throw new Error(`"${OWN_PASSWORD}" goes only into a password field, and ${fieldName(where)} is not one`);
  if (outcome === "not ready")
    throw new Error(`"${OWN_PASSWORD}" found ${fieldName(where)} gone or disabled at the write`);
}

export async function run(
  page: Page,
  origin: string,
  named: Map<string, string>,
  todo: Step,
  account: Account | undefined,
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
    case "place": {
      // Only says where it stands, in px from the window's top; it asserts nothing and changes nothing.
      const box = await aimed(page, todo.aim).boundingBox({ timeout: CLICK_TIMEOUT });
      const named = todo.aim.by === "text" ? todo.aim.text : todo.aim.selector;
      const where = box === null ? "not drawn" : `top ${Math.round(box.y)}, bottom ${Math.round(box.y + box.height)}`;
      say(`PLACE ${named}: ${where}, in a window ${String(page.viewportSize()?.height ?? 0)} px high`);
      return;
    }
    case "mark":
      await mark(page, todo.aim);
      return;
    case "fill":
      await fill(page, todo.field, todo.value, account);
      return;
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
export const staged = new Set<string>();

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
        `STAGED the answer to ${route.request().method()} ${route.request().url()}: ` +
          `${String(todo.status)}, not the server's`,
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
  const session = await answered("the session", page.request.get(addressIn(origin, "/api/accounts/sessions/current")));
  // A browser's request names its tab's session beside the token (`dmw.api.browser_sessions`).
  const { csrf_token: token, session_tag: tag } = fieldsOf(await session.json(), "the session");
  const headers = { "X-CSRF-Token": String(token), "X-DMW-Session": String(tag) };
  const sent = page.request.fetch(target, { method, data: call["body"], headers });
  const answer = await answered(`${method} ${target}`, sent);
  say(`REQUEST ${method} ${target}: ${String(answer.status())}`);
  if (!answer.ok())
    throw new Error(`${method} ${target} answered ${String(answer.status())}: ${cut(await answer.text(), 300)}`);
}

/** The answer to `what`. Playwright's own error lists the request's headers, the session's among them: it stays out. */
async function answered(what: string, sent: Promise<APIResponse>): Promise<APIResponse> {
  return sent.catch(() => {
    throw new Error(`${what} got no answer`);
  });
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
