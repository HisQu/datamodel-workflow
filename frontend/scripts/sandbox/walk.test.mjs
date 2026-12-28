import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { walk } from "./walk.ts";
import { run } from "./walkActions.ts";
import { segments } from "./walkFormat.ts";
import { writeVerdict } from "./walkOutput.ts";

// Spec: the walk tool's contract (orchestrator, 21 Dec): "a walk can type its person's own password into a password
// field, and nothing a walk writes carries a password". The real walk() runs against a page double: the few Browser,
// context and Page calls the driver makes. A segment that starts signed out signs in on the page and never shares a
// context with an API sign-in. Its person's password goes only into a password field. No line, dump or verdict carries
// it, whatever carried it in: an error, a call log, a page or console error. Fictional account only. The password
// starts with a mark no other text has, so even a cut part of it is found.
const PASSWORD = "Zq9Wx-Fictional-5a6b7c8d-Walk!";
const EMAIL = "member@example.invalid";
const ACCOUNTS = { member: { email: EMAIL, password: PASSWORD } };

// The driver asks a field `element instanceof HTMLInputElement` in the page and sets a password through the input's
// own value setter; the double's fields answer both here, and note each value set, with the field's type then.
class FakeInput {
  isConnected = true;
  readOnly = false;
  constructor(type, written) {
    this.type = type;
    this.written = written;
  }
  matches() {
    return false;
  }
  set value(text) {
    this.written(this.type, text);
  }
  focus() {
    globalThis.document.activeElement = this;
  }
  dispatchEvent() {
    return true;
  }
}
// "#swap" is a password field when first found and a text field after: a page that changes its field between two
// looks at it. "#late" is a password field that a page renders a moment after it loads; "#never" never comes.
const FIELDS = { "#email": "email", "#password": "password", "#name": "text", "#late": "password" };
const LATE_MS = 200;

/** A browser double: what it was asked to do, and pages that fail as told, each failure carrying the password. */
function browserDouble({ noisy = false } = {}) {
  const seen = { contexts: [], filled: [], shots: [] };
  const pageIn = (context) => {
    const handlers = {};
    let address = "about:blank";
    const found = {};
    // The page renders "#late" when its one timer fires, and a wait for it ends then: the field is there or not by
    // that event, never by a second look at the clock, which an early-firing timer or a stepped clock would miss.
    let lateRendered = false;
    const late = new Promise((resolve) => setTimeout(resolve, LATE_MS)).then(() => {
      lateRendered = true;
    });
    const absent = (selector) => selector === "#never" || (selector === "#late" && !lateRendered);
    const element = (selector) => {
      if (absent(selector)) throw new Error(`no element for ${selector} yet`);
      found[selector] = (found[selector] ?? 0) + 1;
      const type = selector === "#swap" ? (found[selector] === 1 ? "password" : "text") : (FIELDS[selector] ?? "text");
      return new FakeInput(type, (as, value) =>
        seen.filled.push({ context: context.number, selector, type: as, value }),
      );
    };
    const located = (selector) => ({
      nth: () => located(selector),
      evaluate: async (inPage) => inPage(element(selector)),
      elementHandle: async () => {
        const once = element(selector);
        return { evaluate: async (inPage, argument) => inPage(once, argument) };
      },
      fill: async (value) => {
        element(selector).value = value;
      },
      // Where "#start" stands in a window 600 px high; "#hidden" is not drawn.
      boundingBox: async () => (selector === "#hidden" ? null : { x: 400, y: 612.4, width: 80, height: 32 }),
      click: async (options) => {
        if (options?.trial) {
          if (selector === "#never")
            throw new Error(`locator.click: Timeout 10000ms exceeded.\nCall log:\n  - waiting for ${selector}`);
          if (selector === "#late") await late;
          return;
        }
        if (selector === "#fails")
          throw new Error(
            `locator.click: the form still holds "${PASSWORD}"\n` +
              `Call log:\n  - waiting for ${selector} beside "${PASSWORD}"`,
          );
      },
    });
    return {
      on: (event, handler) => {
        handlers[event] = handler;
      },
      goto: async (url) => {
        address = url;
        context.visited.push(new URL(url).pathname);
        if (!noisy) return;
        handlers.pageerror?.({ message: `${"y".repeat(290)}${PASSWORD}` });
        handlers.console?.({ type: () => "error", text: () => `rejected ${PASSWORD}` });
      },
      url: () => address,
      viewportSize: () => ({ width: 1280, height: 600 }),
      locator: located,
      waitForTimeout: async () => {},
      screenshot: async ({ path: file }) => {
        seen.shots.push(path.basename(file));
      },
      // The page's controls, as the dump reads them: one shows the password in its placeholder, one at its cut.
      evaluate: async () => [
        { kind: "input", name: `placeholder ${PASSWORD}` },
        { kind: "button", name: `${"z".repeat(75)}${PASSWORD}` },
      ],
    };
  };
  const browser = {
    newBrowserCDPSession: async () => ({
      send: async () => ({ gpu: { featureStatus: { gpu_compositing: "double" } } }),
      detach: async () => {},
    }),
    on: () => {},
    close: async () => {},
    newContext: async () => {
      const context = { number: seen.contexts.length + 1, signIns: [], visited: [] };
      seen.contexts.push(context);
      return {
        addInitScript: async () => {},
        request: {
          post: async (url, { data }) => {
            context.signIns.push({ url, email: data.email });
            return { ok: () => true, status: () => 201 };
          },
        },
        newPage: async () => pageIn(context),
      };
    },
  };
  return { browser, seen };
}

let folder;
let written;

function walkWith(segments, double) {
  const file = path.join(folder, `walk-${String(Date.now())}-${String(Math.random()).slice(2)}.json`);
  fs.writeFileSync(file, JSON.stringify({ segments }));
  const results = [];
  const done = walk(
    {
      file,
      origin: "http://127.0.0.1:5173",
      accounts: path.join(folder, "accounts.json"),
      pages: undefined,
      out: folder,
    },
    results,
    async () => double.browser,
  );
  return { done, results };
}

beforeAll(() => {
  globalThis.HTMLInputElement = FakeInput;
  globalThis.document = { activeElement: null };
  folder = fs.mkdtempSync(path.join(os.tmpdir(), "walk-double-"));
  fs.writeFileSync(path.join(folder, "accounts.json"), JSON.stringify(ACCOUNTS));
});

afterAll(() => {
  delete globalThis.HTMLInputElement;
  delete globalThis.document;
  fs.rmSync(folder, { recursive: true });
});

afterEach(() => {
  vi.restoreAllMocks();
});

function capture() {
  written = [];
  for (const stream of [process.stdout, process.stderr])
    vi.spyOn(stream, "write").mockImplementation((text) => {
      written.push(String(text));
      return true;
    });
}

describe("a walk that signs its person in through the form", () => {
  it("never shares a context between a segment that started signed out and one an API sign-in opened", async () => {
    capture();
    const double = browserDouble();
    const form = { as: "member", start: "signed out" };
    const { done, results } = walkWith(
      [
        { ...form, actions: [{ goto: "/login" }] },
        { as: "member", actions: [{ goto: "/profile" }] },
        { ...form, actions: [{ goto: "/projects" }] },
        { as: "member", actions: [{ goto: "/threads" }] },
      ],
      double,
    );
    await done;

    expect(results.every((result) => result.failed === undefined)).toBe(true);
    const [signedOut, signedIn, ...more] = double.seen.contexts;
    expect(more).toEqual([]);
    expect(signedOut.signIns).toEqual([]);
    expect(signedOut.visited).toEqual(["/login", "/projects"]);
    expect(signedIn.signIns).toEqual([{ url: "http://127.0.0.1:5173/api/accounts/sessions", email: EMAIL }]);
    expect(signedIn.visited).toEqual(["/profile", "/threads"]);
  });

  it("types the person's email and password into the form, the password only into its password field", async () => {
    // A literal value is no secret and goes into any field, a password field too: a walk types a wrong one so.
    capture();
    const double = browserDouble();
    const { done } = walkWith(
      [
        {
          as: "member",
          start: "signed out",
          actions: [
            { goto: "/login" },
            { fill: "@email", selector: "#email" },
            { fill: "A wrong fictional password", selector: "#password" },
            { fill: "@password", selector: "#password" },
            { fill: "@password", selector: "#name" },
          ],
        },
      ],
      double,
    );
    await done;

    expect(double.seen.filled).toEqual([
      { context: 1, selector: "#email", type: "email", value: EMAIL },
      { context: 1, selector: "#password", type: "password", value: "A wrong fictional password" },
      { context: 1, selector: "#password", type: "password", value: PASSWORD },
    ]);
    expect(written.join("")).toContain(
      'ACTION FAILED: "@password" goes only into a password field, and the field #name is not one',
    );
  });

  it("waits for a field the page renders late, as a typed fill does, and names one that never comes", async () => {
    capture();
    const double = browserDouble();
    const { done } = walkWith(
      [
        {
          as: "member",
          start: "signed out",
          actions: [
            { goto: "/login" },
            { fill: "@password", selector: "#late" },
            { fill: "@password", selector: "#never" },
          ],
        },
      ],
      double,
    );
    await done;

    expect(double.seen.filled).toEqual([{ context: 1, selector: "#late", type: "password", value: PASSWORD }]);
    expect(written.join("")).toContain(
      'ACTION FAILED: "@password" found no visible, enabled field: the field #never, within 10000 ms',
    );
  });

  it("writes the password into the very password field it found, though the page then swaps it", async () => {
    capture();
    const double = browserDouble();
    const { done } = walkWith(
      [{ as: "member", start: "signed out", actions: [{ goto: "/login" }, { fill: "@password", selector: "#swap" }] }],
      double,
    );
    await done;

    const typed = double.seen.filled.filter((entry) => entry.value === PASSWORD);
    expect(typed).toEqual([{ context: 1, selector: "#swap", type: "password", value: PASSWORD }]);
  });
});

describe("what a walk writes", () => {
  it("carries no part of the password in a line, a dump or the verdict, whatever carried it in", async () => {
    capture();
    const double = browserDouble({ noisy: true });
    const { done, results } = walkWith(
      [
        {
          as: "member",
          start: "signed out",
          actions: [
            { goto: "/login", dump: true },
            { fill: "@password", selector: "#password" },
            { click: true, selector: "#fails" },
          ],
        },
      ],
      double,
    );
    await done;
    writeVerdict(folder, { segments: results });
    const lines = written.join("");
    const verdict = fs.readFileSync(path.join(folder, "walk.json"), "utf8");

    // Each carrier reached the output, with the password hidden in it.
    expect(lines).toMatch(/PAGE ERROR: y+@password/);
    expect(lines).toContain("CONSOLE ERROR: rejected @password");
    expect(lines).toContain('CONTROLS: ["input: placeholder @password","button: zzz');
    expect(lines).toContain('ACTION FAILED: locator.click: the form still holds "@password"');
    expect(lines).toContain('  - waiting for #fails beside "@password"');
    expect(JSON.parse(verdict).segments[0].failed.error).toBe('locator.click: the form still holds "@password"');
    for (const text of [lines, verdict]) expect(text).not.toContain(PASSWORD.slice(0, 4));
  });

  // Spec: the kept-rows package (orchestrator, 22 Dec): Start's place before and after the first tick "as a measured
  // number in the walk's output"; the action "prints, it asserts nothing and it changes nothing a walk does otherwise".
  it("says where a control stands in the window, and does nothing else", async () => {
    capture();
    const double = browserDouble();
    const { done, results } = walkWith(
      [{ actions: [{ goto: "/start" }, { place: true, selector: "#start" }, { place: true, selector: "#hidden" }] }],
      double,
    );
    await done;
    const lines = written.join("");
    expect(lines).toContain("PLACE #start: top 612, bottom 644, in a window 600 px high");
    expect(lines).toContain("PLACE #hidden: not drawn, in a window 600 px high");
    expect([double.seen.filled, double.seen.shots, results[0]?.failed]).toEqual([[], [], undefined]);
  });

  it("names an accounts file that isn't JSON without quoting it", async () => {
    capture();
    const broken = path.join(folder, "broken-accounts.json");
    fs.writeFileSync(broken, `{"member": {"password": "${PASSWORD}"`);
    const file = path.join(folder, "walk-broken.json");
    fs.writeFileSync(file, JSON.stringify({ segments: [{ as: "member", actions: [] }] }));

    await expect(
      walk({ file, origin: "http://127.0.0.1:5173", accounts: broken, pages: undefined, out: folder }, [], async () => {
        throw new Error("no browser starts for a walk whose accounts can't be read");
      }),
    ).rejects.toThrow(/^the accounts file is not readable JSON$/);
  });
});

// Spec: a walk's named call is one a browser's tab could have sent: beside the session's CSRF token it names the
// session in X-DMW-Session, without which the server refuses it (server/src/dmw/api/browser_sessions.py).
it("sends the seed's named call with its session's token and tag before the request it drops", async () => {
  capture();
  const order = [];
  let arrives;
  const page = {
    route: async (_matches, handler) => {
      arrives = handler;
    },
    request: {
      get: async () => ({ json: async () => ({ csrf_token: "fictional-token", session_tag: "fictional-tag" }) }),
      fetch: async (url, { method, headers }) => {
        order.push({ call: `${method} ${url}`, headers });
        return { ok: () => true, status: () => 201 };
      },
    },
    waitForTimeout: async () => {},
  };
  const named = new Map([["start", JSON.stringify({ method: "POST", path: "/api/runs", body: {} })]]);
  const walkOf = segments({ segments: [{ actions: [{ drop: "api/projects", first: "@start", method: "GET" }] }] });
  await run(page, "http://127.0.0.1:5173", named, walkOf[0].actions[0].step);
  await arrives({
    request: () => ({ method: () => "GET", url: () => "http://127.0.0.1:5173/api/projects" }),
    fetch: async () => {
      order.push("the dropped request");
      return { status: () => 200 };
    },
    abort: async () => {},
  });
  const headers = { "X-CSRF-Token": "fictional-token", "X-DMW-Session": "fictional-tag" };
  expect(order).toEqual([{ call: "POST http://127.0.0.1:5173/api/runs", headers }, "the dropped request"]);
});

it("writes neither the session's token nor its tag when a named call gets no answer", async () => {
  // Playwright's error for a request without an answer: its call log lists every header sent.
  const lost = "apiRequestContext.fetch: read ECONNRESET\nCall log:\n  - X-CSRF-Token: fictional-token";
  let arrives;
  const page = {
    route: async (_matches, handler) => {
      arrives = handler;
    },
    request: {
      get: async () => ({ json: async () => ({ csrf_token: "fictional-token", session_tag: "fictional-tag" }) }),
      fetch: () => Promise.reject(new Error(`${lost}\n  - X-DMW-Session: fictional-tag`)),
    },
  };
  const named = new Map([["start", JSON.stringify({ method: "POST", path: "/api/runs", body: {} })]]);
  const walkOf = segments({ segments: [{ actions: [{ drop: "api/projects", first: "@start" }] }] });
  await run(page, "http://127.0.0.1:5173", named, walkOf[0].actions[0].step);
  const failed = await arrives({ request: () => ({ method: () => "POST", url: () => "" }) }).catch(String);
  expect(failed).toBe("Error: POST http://127.0.0.1:5173/api/runs got no answer");
});
