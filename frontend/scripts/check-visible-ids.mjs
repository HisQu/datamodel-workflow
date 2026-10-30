#!/usr/bin/env node
// P-I, the mechanical form (F94): the main pages, opened headless on fictional data, show no raw
// IDs, hashes or URNs in their visible text. `visible-ids-baseline.json` lists what pages show
// today, by `<page> <kind>`, each with its count and reason; it only shrinks (AGENTS.md,
// ratchet-baselines). The fictional world comes from `just check-visible-ids`, which stages it,
// serves the app and runs this with its plan; never the owner's browser or data.
//
//   node scripts/check-visible-ids.mjs <web origin> <plan.json> [--shots <folder>] [--list]
//     [--pages <name,...>] [--widths <px,...>]
//
// The plan names the session cookie and the pages: `{"cookie": "name=value", "pages": [[name, path]]}`.
// `--pages` reads only the pages named, against their baseline entries only; `--widths` takes
// each screenshot at each window width (1440 by default), named `<page>-<width>-<language>.png`.
/* global document, window -- the functions passed to page.evaluate and page.waitForFunction run in the page */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";
import { compareWithBaseline, rawIdentifiers } from "./visibleIds.mjs";

const BASELINE = path.join(path.dirname(fileURLToPath(import.meta.url)), "visible-ids-baseline.json");
const [origin, planFile, ...options] = process.argv.slice(2);
if (origin === undefined || planFile === undefined) {
  console.error("Usage: check-visible-ids.mjs <web origin> <plan.json> [--shots <folder>] [--list]");
  process.exit(2);
}
const optionValue = (name) => (options.includes(name) ? options[options.indexOf(name) + 1] : undefined);
const shots = optionValue("--shots");
const widths = optionValue("--widths")?.split(",").map(Number) ?? [1440];
const chosen = optionValue("--pages")?.split(",");
const plan = JSON.parse(fs.readFileSync(planFile, "utf8"));
const pages = chosen === undefined ? plan.pages : plan.pages.filter(([name]) => chosen.includes(name));
const baseline = Object.fromEntries(
  Object.entries(JSON.parse(fs.readFileSync(BASELINE, "utf8"))).filter(([key]) => pages.some(([name]) => key.startsWith(`${name} `))),
);
const [cookieName, cookieValue] = plan.cookie.split("=");
if (shots !== undefined) fs.mkdirSync(shots, { recursive: true });

// The browser Playwright installed for this version; CHECK_CHROMIUM names another (the server
// refuses unknown DMW_ variables, and the world passes its environment on).
const chromiumPath = process.env.CHECK_CHROMIUM;
const browser = await chromium.launch({ headless: true, ...(chromiumPath ? { executablePath: chromiumPath } : {}) });
const found = new Map();
const broken = [];
try {
  for (const [language, width] of (shots === undefined ? ["en"] : ["en", "de"]).flatMap((language) => widths.map((width) => [language, width]))) {
    const context = await browser.newContext({ viewport: { width, height: 1000 }, locale: language === "de" ? "de-DE" : "en-GB" });
    await context.addCookies([{ name: cookieName, value: cookieValue, url: origin }]);
    const page = await context.newPage();
    page.on("pageerror", (error) => { broken.push(`${language}: ${error.message}`); });
    for (const [name, address] of pages) {
      await page.goto(origin + address);
      await page.waitForLoadState("networkidle");
      // Read a page only once it shows its data: no loading indicator left, then a moment to settle.
      try {
        await page.waitForFunction(() => document.querySelector(".app-loading-indicator") === null, null, { timeout: 15000 });
      } catch {
        broken.push(`${language}: ${name} still loading after 15 s`);
      }
      await page.waitForTimeout(1000);
      if (shots !== undefined) {
        // The app scrolls inside its panes, not the page: the window grows to the tallest pane's content for the shot.
        const height = await page.evaluate(() => Math.max(...[...document.querySelectorAll("*")].map((element) => element.scrollHeight - element.clientHeight + window.innerHeight)));
        await page.setViewportSize({ width, height: Math.min(Math.max(height, 1000), 8000) });
        await page.waitForTimeout(300);
        const shot = widths.length === 1 ? `${name}-${language}.png` : `${name}-${String(width)}-${language}.png`;
        await page.screenshot({ path: path.join(shots, shot), fullPage: true });
        await page.setViewportSize({ width, height: 1000 });
      }
      // What a person reads: the rendered text, and the values of the fields shown. A copy
      // control's value is the exact ID on purpose (CP-02) and is left out.
      const text = await page.evaluate(() => {
        for (const copied of document.querySelectorAll("[data-copy-value]")) copied.remove();
        return [
          document.body.innerText,
          ...[...document.querySelectorAll("input, textarea")].filter((field) => field.checkVisibility()).map((field) => field.value),
        ].join("\n");
      });
      if (language === "en" && width === widths[0]) found.set(name, rawIdentifiers(text));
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
const failures = [...broken.map((error) => `page error ${error}`), ...compareWithBaseline(byKey, baseline)];
for (const failure of failures) console.error(failure);
console.log(`${String(found.size)} pages read, ${String([...byKey.values()].flat().length)} raw IDs, ${String(failures.length)} failures.`);
process.exit(failures.length === 0 ? 0 : 1);
