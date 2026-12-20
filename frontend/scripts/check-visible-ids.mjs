#!/usr/bin/env node
// P-I, the mechanical form (F94): the main pages, opened headless on fictional data, show no raw
// IDs, hashes or URNs in their visible text. `visible-ids-baseline.json` lists what pages show
// today, by `<page> <kind>`, each with its count and reason; it only shrinks (AGENTS.md,
// ratchet-baselines). The fictional world comes from `just check-visible-ids`, which stages it,
// serves the app and runs this with its plan; never the owner's browser or data.
//
//   node scripts/check-visible-ids.mjs <web origin> <plan.json> [--shots <folder>] [--list]
//
// The plan names the session cookie and the pages, each with a piece of its own fictional data it
// shows once its content is there: `{"cookie": "name=value", "pages": [[name, path, shows]]}`.
/* global document -- the functions passed to page.evaluate and page.waitForFunction run in the page */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";
import { addressIn, originOrExit } from "./disposableTarget.mjs";
import { readableJsonText } from "../src/shared/formatting/readableJson.ts";
import { abortedByNetworkChange, NETWORK_CHANGED } from "./networkChange.mjs";
import { compareWithBaseline, rawIdentifiers } from "./visibleIds.mjs";

const SCRIPTS = path.dirname(fileURLToPath(import.meta.url));
const BASELINE = path.join(SCRIPTS, "visible-ids-baseline.json");
// What a wait that ran out saw, for a person to read: the page's screenshot and the requests
// still pending, `<page>-<language>.png` and `.json`, in a folder of this run's own. Under the
// checkout's check outputs, which a gate copies into its lane's results as `check-out/`
// (gate_runner.common.CHECK_OUTPUTS).
const RUN = `run-${new Date().toISOString().replace(/[:.]/g, "-")}-${String(process.pid)}`;
const EVIDENCE_IN_RESULTS = `check-out/visible-ids/${RUN}`;
const EVIDENCE = path.join(SCRIPTS, "..", "..", ".local", "check-out", "visible-ids", RUN);
const [given, planFile, ...options] = process.argv.slice(2);
if (given === undefined || planFile === undefined) {
  console.error("Usage: check-visible-ids.mjs <web origin> <plan.json> [--shots <folder>] [--list]");
  process.exit(2);
}
const origin = originOrExit(given);
const shots = options.includes("--shots") ? options[options.indexOf("--shots") + 1] : undefined;
const plan = JSON.parse(fs.readFileSync(planFile, "utf8"));
const baseline = JSON.parse(fs.readFileSync(BASELINE, "utf8"));
const [cookieName, cookieValue] = plan.cookie.split("=");
if (shots !== undefined) fs.mkdirSync(shots, { recursive: true });

// The browser Playwright installed for this version; CHECK_CHROMIUM names another (the server
// refuses unknown DMW_ variables, and the world passes its environment on).
const chromiumPath = process.env.CHECK_CHROMIUM;
const browser = await chromium.launch({ headless: true, ...(chromiumPath ? { executablePath: chromiumPath } : {}) });
const found = new Map();
const broken = [];
// What each English page showed, said when a check fails: a page read before it showed its route
// (an error boundary's notice, a sign-in, another tab's pane) has no raw IDs either (batch 24, 1
// Nov 2026).
const shown = new Map();
let consoleErrors = [];
// Pages whose render loads a host network change aborted: their reading counts for nothing (D3).
// The world runs this with its browser in a network namespace of its own where the host can make
// one (scripts/browser_namespace.py), and then none are.
const unsteady = [];
// Set for each page as it is read, by its loads' failures.
let networkChanged;
// Pages that never showed what the plan says they show: read before their content (a blank shell,
// an error notice, a sign-in), so no raw IDs there says nothing (batches 24 and 31, 1 Nov 2026).
const unshown = [];
const SHOWN_TIMEOUT = 15000;
// The dev server compiles the app on its first request; under a busy host that alone passed the
// timed wait (two gates' NOT SHOWN documents, 6-7 Dec 2026). So the first page opens once, within
// this, before any page is timed, and a page that doesn't show its data gets one reload.
const WARM_TIMEOUT = 120000;
const SCREENSHOT_TIMEOUT = 5000;
// The page's requests not yet answered, with when each started, for a wait that runs out.
const pending = new Map();

/**
 * A wait on `name` ran out: its screenshot and pending requests in EVIDENCE; why, in one phrase.
 * It never throws: a recording that fails says so, beside the failure it was for.
 */
async function recordWait(page, language, name, waited) {
  try {
    fs.mkdirSync(EVIDENCE, { recursive: true });
    const stem = path.join(EVIDENCE, `${name}-${language}`);
    const now = Date.now();
    const open = [...pending.values()].map(({ method, url, started }) => ({
      method,
      address: url.startsWith(origin) ? url.slice(origin.length) : url,
      waitingMs: now - started,
    }));
    const address = page.url().slice(origin.length);
    const record = { page: name, language, waited, address, pending: open, consoleErrors };
    fs.writeFileSync(`${stem}.json`, `${readableJsonText(record)}\n`);
    const shot = await page.screenshot({ path: `${stem}.png`, fullPage: true, timeout: SCREENSHOT_TIMEOUT }).then(
      () => `${EVIDENCE_IN_RESULTS}/${name}-${language}.png`,
      (error) => `no screenshot (${String(error).slice(0, 200)})`,
    );
    const requests = open.slice(0, 5).map((request) => `${request.method} ${request.address.split("?")[0]}`);
    const named = requests.length > 0 ? ` (${requests.join(", ")})` : "";
    return `${String(open.length)} requests pending${named}; ${shot}`;
  } catch (error) {
    return `not recorded (${String(error).slice(0, 200)})`;
  }
}

/** Whether the page shows `shows` in a visible tab's frame (the tab's sidebar and page, TabHost),
 * not in the top bar or a tab title, where an earlier page's name stays. */
async function showsOwnData(page, shows) {
  return page
    .waitForFunction(
      (expected) =>
        [...document.querySelectorAll(".app-tabs .app-main")]
          .filter((main) => main.getBoundingClientRect().width > 0)
          .some((main) => (main.parentElement ?? main).innerText.replace(/\s+/g, " ").includes(expected)),
      shows,
      { timeout: SHOWN_TIMEOUT },
    )
    .then(
      () => true,
      () => false,
    );
}

let warm = false;
try {
  for (const language of shots === undefined ? ["en"] : ["en", "de"]) {
    const context = await browser.newContext({
      viewport: { width: 1440, height: 1000 },
      locale: language === "de" ? "de-DE" : "en-GB",
    });
    await context.addCookies([{ name: cookieName, value: cookieValue, url: origin }]);
    const page = await context.newPage();
    pending.clear();
    page.on("pageerror", (error) => {
      broken.push(`${language}: ${error.message}`);
    });
    page.on("console", (message) => {
      if (message.type() === "error") consoleErrors.push(message.text());
    });
    page.on("request", (request) => {
      pending.set(request, { method: request.method(), url: request.url(), started: Date.now() });
    });
    page.on("requestfinished", (request) => {
      pending.delete(request);
    });
    page.on("requestfailed", (request) => {
      pending.delete(request);
      if (abortedByNetworkChange(request)) networkChanged = true;
    });
    if (!warm) {
      warm = true;
      await page
        .goto(addressIn(origin, plan.pages[0][1]), { waitUntil: "networkidle", timeout: WARM_TIMEOUT })
        .catch((error) => {
          console.log(`Warming the dev server: ${String(error).split("\n")[0]}`);
        });
    }
    for (const [name, address, shows] of plan.pages) {
      consoleErrors = [];
      networkChanged = false;
      try {
        await page.goto(addressIn(origin, address));
        await page.waitForLoadState("networkidle");
      } catch (error) {
        // A navigation a network change aborted is this page's NETWORK CHANGED, not the check's end.
        if (!String(error).includes(NETWORK_CHANGED)) {
          const waited = `navigation failed: ${String(error).split("\n")[0].slice(0, 300)}`;
          console.error(
            `${language} ${name}: ${waited}; ${await recordWait(page, language, `${name}-navigation`, waited)}`,
          );
          throw error;
        }
        networkChanged = true;
      }
      let showed = await showsOwnData(page, shows);
      if (!showed) {
        console.log(
          `${language} ${name}: "${shows}" not shown within ${String(SHOWN_TIMEOUT / 1000)} s; reloading once`,
        );
        // Only a new document counts: a reload that failed leaves the first one, read too late.
        const reloaded = await page.reload({ waitUntil: "commit" }).then(
          () => true,
          (error) => {
            console.log(`Reload failed: ${String(error).split("\n")[0]}`);
            return false;
          },
        );
        await page.waitForLoadState("networkidle").catch(() => undefined);
        showed = reloaded && (await showsOwnData(page, shows));
      }
      if (!showed) {
        const waited = `"${shows}" never showed within ${String(SHOWN_TIMEOUT / 1000)} s, twice`;
        unshown.push(`${language} ${name}: ${waited}; ${await recordWait(page, language, name, waited)}`);
      }
      // Read a page only once it shows its data: no loading indicator left, then a moment to settle.
      try {
        await page.waitForFunction(() => document.querySelector(".app-loading-indicator") === null, null, {
          timeout: SHOWN_TIMEOUT,
        });
      } catch {
        const waited = `still loading after ${String(SHOWN_TIMEOUT / 1000)} s`;
        broken.push(`${language}: ${name} ${waited}; ${await recordWait(page, language, `${name}-loading`, waited)}`);
      }
      await page.waitForTimeout(1000);
      if (shots !== undefined)
        await page.screenshot({ path: path.join(shots, `${name}-${language}.png`), fullPage: true });
      // What a person reads: the rendered text, and the values of the fields shown. A copy
      // control's value is the exact ID on purpose (CP-02) and is left out.
      const { text, panes } = await page.evaluate(() => {
        for (const copied of document.querySelectorAll("[data-copy-value]")) copied.remove();
        return {
          text: [
            document.body.innerText,
            ...[...document.querySelectorAll("input, textarea")]
              .filter((field) => field.checkVisibility())
              .map((field) => field.value),
          ].join("\n"),
          // The workspace's tabs and panes, below the top bar (AppShell), for a failure's report.
          panes: (document.querySelector(".app-tabs") ?? document.body).innerText,
        };
      });
      if (networkChanged) unsteady.push(`${language} ${name}`);
      if (language === "en") {
        found.set(name, rawIdentifiers(text));
        shown.set(name, { address: page.url().slice(origin.length), panes, errors: consoleErrors });
      }
    }
    await context.close();
  }
} finally {
  await browser.close();
}

const byKey = new Map();
for (const [name, uses] of found) {
  for (const use of uses) byKey.set(`${name} ${use.kind}`, [...(byKey.get(`${name} ${use.kind}`) ?? []), use]);
}
if (options.includes("--list")) {
  for (const [key, uses] of byKey) console.log(`${key}: ${uses.map((use) => `"${use.context}"`).join("; ")}`);
}
const failures = [
  ...broken.map((error) => `page error ${error}`),
  ...unsteady.map(
    (page) => `NETWORK CHANGED ${page}: a host network change aborted this page's loads (${NETWORK_CHANGED})`,
  ),
  ...unshown.map((page) => `NOT SHOWN ${page}`),
  ...compareWithBaseline(byKey, baseline),
];
for (const failure of failures) console.error(failure);
if (failures.length > 0) {
  for (const [name, { address, panes, errors }] of shown) {
    const excerpt = panes.replace(/\s+/g, " ").trim().slice(0, 600);
    console.error(
      `${name} showed ${address}: "${excerpt}"${errors.map((error) => `\n  console error: ${error.slice(0, 300)}`).join("")}`,
    );
  }
}
console.log(
  `${String(found.size)} pages read, ${String([...byKey.values()].flat().length)} raw IDs, ${String(failures.length)} failures.`,
);
process.exit(failures.length === 0 ? 0 : 1);
