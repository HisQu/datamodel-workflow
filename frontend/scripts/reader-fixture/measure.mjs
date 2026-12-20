// How fast the reader is on a dense Run's regest (#260): DMW's real reader (the reader fixture's page, a production
// build) on a fictional regest of that shape (fictional.mjs), in Playwright's own headless Chromium, never a browser of
// the user's. For each statement count it times five things a reader does, each on a fresh page: the first render, a
// pointer passing over cards, ticking "Entitätsannotation", scrolling to the end, and a burst of renders of the page
// above with unchanged data, as a Run's live progress causes. Entity annotation is off but in the toggle's scenario. For
// each it reports the time, Chromium's own counts (layouts, style recalculations, script and layout time) and the
// reader's: bar layouts (each one or two measuring passes), ranges measured, cards, marks and elements mounted.
//
//   node scripts/reader-fixture/measure.mjs --example <export_example.py's JSON> --out <dir> [--counts 87,326] [--json <file>]
//        [--profile]
//
// The example gives only the shape: every name, label and word is invented. Pages go to <dir> (render.mjs).
// --profile builds the page unminified and prints where the hover on the most statements spends its script time: the
// functions with the most self time, from Chromium's sampling profiler.
/* global document, window, requestAnimationFrame, MutationObserver, Range -- the callbacks run in the browser. */
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, realpathSync, writeFileSync } from "node:fs";
import path from "node:path";
import { parseArgs } from "node:util";
import { chromium } from "playwright-core";
import { fictionalRegest } from "./fictional.mjs";

const { values } = parseArgs({
  options: {
    example: { type: "string" },
    out: { type: "string" },
    counts: { type: "string", default: "87,326" },
    json: { type: "string" },
    profile: { type: "boolean", default: false },
  },
});
if (values.example === undefined || values.out === undefined)
  throw new Error("--example <json> and --out <dir> are required.");
const out = path.resolve(values.out);
const counts = values.counts.split(",").map(Number);
// The fictional regest goes where render.mjs reads its example: never over the export it is made from (Sol review R2).
const staged = path.join(out, "example.json");
// The same file however its path is spelt, also on a volume that ignores case: compared as the file system resolves it.
if (existsSync(staged) && realpathSync.native(staged) === realpathSync.native(values.example))
  throw new Error("--example must not be <out>/example.json: the fictional regest is written there.");
mkdirSync(out, { recursive: true });
writeFileSync(
  staged,
  JSON.stringify(fictionalRegest(JSON.parse(readFileSync(values.example, "utf-8")), Math.max(...counts))),
);
const rendered = spawnSync(
  process.execPath,
  [path.join(import.meta.dirname, "render.mjs"), "--out", out, ...(values.profile ? ["--unminified"] : [])],
  { stdio: "inherit" },
);
if (rendered.status !== 0) throw new Error(`render.mjs failed (exit ${String(rendered.status)}).`);
const page_ = readFileSync(path.join(out, "de-light.html"), "utf-8");

// In the page, before its script: the reader's own counts. A bar layout makes one canvas for its chip widths.
const COUNTERS = () => {
  const counts = { barLayouts: 0, rangesMeasured: 0 };
  window.readerCounts = counts;
  const create = document.createElement.bind(document);
  document.createElement = (name, options) => {
    if (String(name).toLowerCase() === "canvas") counts.barLayouts += 1;
    return create(name, options);
  };
  const rects = Range.prototype.getClientRects;
  Range.prototype.getClientRects = function measured() {
    counts.rangesMeasured += 1;
    return rects.call(this);
  };
};
const METRICS = [
  "LayoutCount",
  "RecalcStyleCount",
  "LayoutDuration",
  "RecalcStyleDuration",
  "ScriptDuration",
  "TaskDuration",
];

const browser = await chromium.launch({
  headless: true,
  args: ["--disable-gpu", "--disable-smooth-scrolling"],
  ...(process.env.CHECK_CHROMIUM ? { executablePath: process.env.CHECK_CHROMIUM } : {}),
});

/** A fresh page with the reader on the first `count` statements, settled. */
async function open(count) {
  const page = await browser.newPage({ viewport: { width: 1200, height: 900 } });
  page.setDefaultTimeout(60000);
  page.on("pageerror", (error) => {
    console.log("PAGE ERROR", error.message);
  });
  await page.addInitScript(COUNTERS);
  const html = page_.replace(
    /window\.READER_FIXTURE = [^;]*;/,
    `window.READER_FIXTURE = ${JSON.stringify({ language: "de", theme: "light", entities: false, view: true, statements: count })};`,
  );
  await page.route("http://localhost/reader", (route) => route.fulfill({ contentType: "text/html", body: html }));
  const session = await page.context().newCDPSession(page);
  await session.send("Performance.enable");
  return { page, session };
}

/** Until nothing in the page changed for 300 ms and two frames passed. */
const settle = (page) =>
  page.evaluate(
    () =>
      new Promise((resolve) => {
        let timer;
        const observer = new MutationObserver(() => {
          clearTimeout(timer);
          timer = setTimeout(done, 300);
        });
        const done = () => {
          observer.disconnect();
          requestAnimationFrame(() => requestAnimationFrame(() => resolve(performance.now())));
        };
        observer.observe(document.body, { subtree: true, childList: true, attributes: true, characterData: true });
        timer = setTimeout(done, 300);
      }),
  );

async function reading(page, session) {
  const { metrics } = await session.send("Performance.getMetrics");
  const chromium_ = Object.fromEntries(
    metrics.filter((metric) => METRICS.includes(metric.name)).map((metric) => [metric.name, metric.value]),
  );
  const reader = await page.evaluate(() => ({
    ...window.readerCounts,
    cards: document.querySelectorAll("[data-statements]").length,
    marks: document.querySelectorAll(".app-mark").length,
    elements: document.getElementsByTagName("*").length,
  }));
  return { ...chromium_, ...reader };
}

const difference = (after, before) =>
  Object.fromEntries(
    Object.entries(after).map(([name, value]) => [
      name,
      ["cards", "marks", "elements"].includes(name)
        ? value
        : name.endsWith("Duration")
          ? Math.round((value - before[name]) * 1000)
          : value - before[name],
    ]),
  );

/** The 25 functions with the most self time in a CPU profile, each with its share and where it is. */
function printHottest({ nodes, samples, timeDeltas }) {
  const selfTime = new Map();
  const byId = new Map(nodes.map((node) => [node.id, node]));
  samples.forEach((id, index) => {
    const { functionName, url, lineNumber } = byId.get(id).callFrame;
    const where = `${functionName || "(anonymous)"} ${url.split("/").pop()}:${String(lineNumber + 1)}`;
    selfTime.set(where, (selfTime.get(where) ?? 0) + (timeDeltas[index] ?? 0) / 1000);
  });
  const total = [...selfTime.values()].reduce((sum, ms) => sum + ms, 0);
  console.log(`hover profile: ${String(Math.round(total))} ms sampled`);
  for (const [where, ms] of [...selfTime].sort((a, b) => b[1] - a[1]).slice(0, 25))
    console.log(`${String(Math.round(ms)).padStart(6)} ms  ${where}`);
}

/** One scenario on a fresh page: `act` runs after the first render settled; its time excludes the 300 ms quiet wait. */
async function scenario(count, name, act) {
  const { page, session } = await open(count);
  const started = Date.now();
  await page.goto("http://localhost/reader");
  await page.waitForSelector("[data-statements]");
  await settle(page);
  const first = Date.now() - started - 300;
  const before = await reading(page, session);
  if (act === null) {
    await page.close();
    return {
      count,
      name,
      ms: first,
      ...difference(before, Object.fromEntries(Object.keys(before).map((key) => [key, 0]))),
    };
  }
  const profiled = values.profile && name.startsWith("hover") && count === Math.max(...counts);
  if (profiled) await session.send("Profiler.enable").then(() => session.send("Profiler.start"));
  const time = await act(page);
  await settle(page);
  if (profiled) printHottest((await session.send("Profiler.stop")).profile);
  const after = await reading(page, session);
  await page.close();
  return { count, name, ms: Math.round(time), ...difference(after, before) };
}

const frames = (page) =>
  page.evaluate(
    () =>
      new Promise((resolve) => {
        requestAnimationFrame(() => requestAnimationFrame(resolve));
      }),
  );
const results = [];
for (const count of counts) {
  results.push(await scenario(count, "first render", null));
  results.push(
    await scenario(count, "hover 20 cards", async (page) => {
      const cards = await page.$$("[data-statements]");
      const started = Date.now();
      // The pointer arriving on each card, as React reads it, also where a mark of the text above lies over the card's middle.
      for (const card of cards.slice(0, 20)) {
        await card.dispatchEvent("mouseover");
        await frames(page);
      }
      return Date.now() - started;
    }),
  );
  results.push(
    await scenario(count, "entity toggle", async (page) => {
      const started = Date.now();
      await page.click("input[type=checkbox]");
      await frames(page);
      return Date.now() - started;
    }),
  );
  results.push(
    await scenario(count, "scroll to end", async (page) => {
      const started = Date.now();
      await page.evaluate(async () => {
        for (let y = 0; y < document.body.scrollHeight; y += 400) {
          window.scrollTo(0, y);
          await new Promise((resolve) => {
            requestAnimationFrame(resolve);
          });
        }
      });
      return Date.now() - started;
    }),
  );
  results.push(
    await scenario(count, "live burst x20", async (page) =>
      page.evaluate(async () => {
        const started = performance.now();
        for (let index = 0; index < 20; index += 1) {
          window.renderReader();
          await new Promise((resolve) => {
            requestAnimationFrame(resolve);
          });
        }
        return performance.now() - started;
      }),
    ),
  );
}
await browser.close();

const columns = [
  "count",
  "name",
  "ms",
  "ScriptDuration",
  "LayoutDuration",
  "RecalcStyleDuration",
  "LayoutCount",
  "RecalcStyleCount",
  "barLayouts",
  "rangesMeasured",
  "cards",
  "marks",
  "elements",
];
console.log(columns.join("\t"));
for (const result of results) console.log(columns.map((column) => String(result[column] ?? "")).join("\t"));
if (values.json !== undefined) writeFileSync(values.json, JSON.stringify(results));
