#!/usr/bin/env node
// Browser check of how the Run's log follows its end, as T3 Code's chat does (Johannes, 12 Nov 13:56-14:08: "same
// behaviour as t3 code!"; HisQu/datamodel-workflow#204, #209 item 4.2). It runs the real EntryLog in headless
// Chromium, in a scroll pane laid out as the Run page's: the log, the steps below it, the message box sticking to the
// pane's bottom. Only the entries' bodies, the texts and the live connection are fictional. Each case starts on a
// fresh page; the check fails unless every case holds:
//   1. a reader at the end follows new entries and streamed output;
//   2. a reader a few lines above the end is not moved by new entries, and "New entries" takes them to the end,
//      where following resumes;
//   3. a reader scrolling up while output streams is not pulled back, and scrolling back to the end resumes following;
//   4. a following reader sees a recorded problem's explanation, also below a failed turn's tall output;
//   5. a reader elsewhere is not moved by a problem, and the button leads to it.
//
//   just check-run-follow
//
// It needs no app and no account. It runs Playwright's own headless Chromium (`just check-browser`), never a browser of
// the user's; CHECK_CHROMIUM names another. Screenshots go to CHECK_SHOTS when it is set.
/* global document, window, requestAnimationFrame -- the callbacks run in the browser. */
import path from "node:path";
import { build } from "esbuild";
import { chromium } from "playwright-core";
import postcss from "postcss";
import tailwindcss from "tailwindcss";

const frontend = path.resolve(import.meta.dirname, "..");
const log = path.join(frontend, "src/features/threads/entries/EntryLog.tsx");
const PAGE = `import React from "react"; import { createRoot } from "react-dom/client";
import EntryLog from "./src/features/threads/entries/EntryLog"; import { entry, message, THREAD } from "./src/features/threads/entries/logFixtures";
import { useElementHeight } from "./src/features/threads/page/runMargins";
import { watchedThread } from "./src/features/threads/live/liveThread"; import { appendEntries } from "./src/features/threads/live/threadLog";
const TURN = "fictional-turn";
const failure = (n) => entry(n, { kind: "problem", concerns: { candidate: null, step_key: "annotate", thread_id: THREAD }, problem: { code: "fictional_failure", title: "Fictional failure", status: 500, detail: "The fictional step failed.", details: {} } });
function snapshot({ last, problems, text }) {
  // The product's own first state, so a field it gains is here too: nothing type-checks this page.
  const watched = watchedThread(THREAD, 0).entries;
  const entries = Array.from({ length: last }, (_, i) => (problems.includes(i + 1) ? failure : message)(i + 1));
  return { ...watched, log: appendEntries(watched.log, entries).log, delivery: "following",
    state: text === null ? null : { facts: { detail: { open_turn: { turn_id: TURN } } } },
    progress: new Map(text === null ? [] : [[TURN, { turnId: TURN, sequence: 1, messages: [text], toolCalls: [], plan: [], work: null, modelBytes: null }]]) };
}
function Run({ live }) {
  const [box, setBox] = React.useState(null);
  const height = useElementHeight(box);
  return <div style={{ display: "flex", flexDirection: "column", gap: 16, "--run-composer-height": height + "px" }}>
    <EntryLog threadId={THREAD} live={live} highlightedEntry={null} addressKey="opened" followEnd={true} />
    <div style={{ height: 300 }}>Fictional steps</div>
    <div ref={setBox} style={{ position: "sticky", bottom: 0, zIndex: 10, height: 80, background: "white" }}>Fictional message box</div>
  </div>;
}
const root = createRoot(document.getElementById("root"));
let shown = { last: 0, problems: [], text: null }, streaming;
window.show = (change) => { shown = { ...shown, ...change }; root.render(<Run live={snapshot(shown)} />); };
window.stream = (on) => { clearInterval(streaming); let lines = 0;
  if (on) streaming = setInterval(() => { lines += 1; window.show({ text: Array.from({ length: lines }, (_, i) => "Fictional streamed line " + (i + 1)).join("\\n") }); }, 16); };`;
const FIXTURES = {
  "react-i18next": `export const useTranslation = () => ({ t: (key) => key }); export const Trans = () => null;`,
  "./ThreadEntryView": `import React from "react"; import { entryAnchor } from "./src/features/threads/entries/entryAnchors";
    export default ({ entry }) => entry.payload.kind === "problem"
      ? <li id={entryAnchor(entry.number)}><div style={{ height: 700 }}>Fictional output {entry.number}</div><div data-recorded-problem="" id={"explanation-" + entry.number} style={{ height: 60 }}>Fictional problem {entry.number}</div></li>
      : <li id={entryAnchor(entry.number)} style={{ height: 40 }}>Entry {entry.number}</li>;`,
  "./ToolCallGroupView": `export default () => null;`,
  "./ToolStepBlockView": `export default () => null;`,
  "../live/threadLiveContext": `export const useThreadLiveClient = () => ({}); export const useLiveConnectionState = () => ({ status: "open" }); export const useLiveRunFacts = () => null; export const useTurnProgress = () => undefined;`,
};

const bundle = await build({
  stdin: { contents: PAGE, resolveDir: frontend, loader: "tsx" },
  bundle: true,
  write: false,
  format: "iife",
  jsx: "automatic",
  define: { "process.env.NODE_ENV": '"production"', "import.meta.env": "{}" },
  logLevel: "error",
  plugins: [
    {
      name: "fictional-bodies",
      setup(builder) {
        builder.onResolve(
          {
            filter:
              /^(react-i18next|\.\/ThreadEntryView|\.\/ToolCallGroupView|\.\/ToolStepBlockView|\.\.\/live\/threadLiveContext)$/,
          },
          (args) => ({ path: args.path, namespace: "fixture" }),
        );
        builder.onLoad({ filter: /.*/, namespace: "fixture" }, (args) => ({
          contents: FIXTURES[args.path],
          loader: "tsx",
          resolveDir: frontend,
        }));
      },
    },
  ],
});
const css = await postcss([tailwindcss({ content: [log] })]).process("@tailwind utilities;", { from: undefined });
const browser = await chromium.launch({
  headless: true,
  args: ["--disable-gpu", "--disable-software-rasterizer", "--in-process-gpu", "--disable-smooth-scrolling"],
  ...(process.env.CHECK_CHROMIUM ? { executablePath: process.env.CHECK_CHROMIUM } : {}),
});

/** A fresh Run page with 30 entries, scrolled to its end. */
async function open() {
  const page = await browser.newPage({ viewport: { width: 1000, height: 700 } });
  page.setDefaultTimeout(5000);
  page.on("pageerror", (error) => {
    console.log("PAGE ERROR", error.message);
  });
  await page.route("http://localhost/run", (route) =>
    route.fulfill({
      contentType: "text/html",
      body: '<body style="margin:0;overflow:clip"><div id="pane" style="position:fixed;top:8px;left:8px;right:8px;height:500px;overflow-y:auto"><div id="root"></div></div></body>',
    }),
  );
  await page.goto("http://localhost/run");
  await page.addStyleTag({ content: css.css });
  await page.addScriptTag({ content: bundle.outputFiles[0].text });
  await show(page, { last: 30 });
  await page.waitForFunction(() => {
    const pane = document.getElementById("pane");
    return pane.scrollHeight - pane.clientHeight - pane.scrollTop < 2;
  });
  return page;
}
const settle = (page, ms = 50) =>
  page.evaluate(
    (wait) =>
      new Promise((done) => {
        requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(done, wait)));
      }),
    ms,
  );
async function show(page, change) {
  await page.evaluate((next) => {
    window.show(next);
  }, change);
  await settle(page);
}
async function wheel(page, deltaY, settled = true) {
  await page.mouse.move(500, 150);
  await page.mouse.wheel(0, deltaY);
  if (settled) await settle(page);
}
const top = (page) => page.locator("#pane").evaluate((pane) => pane.scrollTop);
const fromEnd = (page) =>
  page.locator("#pane").evaluate((pane) => pane.scrollHeight - pane.clientHeight - pane.scrollTop);
const offer = (page, key) => page.getByRole("button", { name: `threads.log.${key}` });
/** Whether the explanation of problem entry `number`, below its tall output, is in sight: inside the pane and above the message box. */
const inSight = (page, number) =>
  page.evaluate(
    (anchor) => {
      const pane = document.getElementById("pane").getBoundingClientRect();
      const shown = document.getElementById(anchor)?.getBoundingClientRect();
      return shown !== undefined && shown.top >= pane.top - 1 && shown.bottom <= pane.bottom - 80 + 1;
    },
    `explanation-${String(number)}`,
  );
function expect(holds, claim, seen) {
  if (!holds) throw new Error(`${claim} (saw ${JSON.stringify(seen)})`);
}

const CASES = {
  "1. a reader at the end follows new entries and streamed output": async (page) => {
    await show(page, { last: 31 });
    expect((await fromEnd(page)) < 2, "a new entry is followed", await fromEnd(page));
    await page.evaluate(() => {
      window.stream(true);
    });
    await page.waitForTimeout(300);
    await page.evaluate(() => {
      window.stream(false);
    });
    await settle(page);
    expect((await fromEnd(page)) < 2, "streamed output is followed", await fromEnd(page));
  },
  "2. a reader a few lines above the end stays; New entries takes them back, and following resumes": async (page) => {
    await wheel(page, -60);
    const before = await top(page);
    await show(page, { last: 31 });
    await show(page, { last: 32 });
    expect((await top(page)) === before, "a reader 60 px above the end is not moved by new entries", {
      before,
      after: await top(page),
    });
    expect(
      (await offer(page, "newEntries").count()) === 1,
      "New entries is offered once",
      await offer(page, "newEntries").count(),
    );
    await offer(page, "newEntries").click();
    await page.waitForFunction(() => {
      const pane = document.getElementById("pane");
      return pane.scrollHeight - pane.clientHeight - pane.scrollTop < 2;
    });
    await show(page, { last: 33 });
    expect((await fromEnd(page)) < 2, "after New entries, the next entry is followed", await fromEnd(page));
  },
  "3. a reader scrolling up while output streams is not pulled back; back at the end, following resumes": async (
    page,
  ) => {
    await page.evaluate(() => {
      window.stream(true);
    });
    for (let notch = 0; notch < 5; notch += 1) {
      await wheel(page, -80, false);
      await page.waitForTimeout(40);
    }
    await page.waitForTimeout(60);
    const after = await top(page);
    await page.waitForTimeout(400);
    const later = await top(page);
    await page.evaluate(() => {
      window.stream(false);
    });
    expect(Math.abs(later - after) <= 1 && (await fromEnd(page)) > 200, "streamed output never pulls the reader back", {
      after,
      later,
      fromEnd: await fromEnd(page),
    });
    await wheel(page, 100_000);
    await show(page, { last: 31 });
    expect((await fromEnd(page)) < 2, "back at the end, the next entry is followed", await fromEnd(page));
  },
  "4. a following reader sees a recorded problem's explanation": async (page) => {
    await show(page, { last: 31, problems: [31] });
    expect(await inSight(page, 31), "the problem is in sight", await top(page));
  },
  "5. a reader elsewhere is not moved by a problem, and the button leads to it": async (page) => {
    await wheel(page, -400);
    const before = await top(page);
    await show(page, { last: 31, problems: [31] });
    expect((await top(page)) === before, "a reader 400 px above the end is not moved by a problem", {
      before,
      after: await top(page),
    });
    expect(
      (await offer(page, "newProblem").count()) === 1,
      "the button names the problem",
      await offer(page, "newProblem").count(),
    );
    await offer(page, "newProblem").click();
    await page.waitForFunction((anchor) => {
      const pane = document.getElementById("pane").getBoundingClientRect();
      const shown = document.getElementById(anchor)?.getBoundingClientRect();
      return shown !== undefined && shown.top >= pane.top - 1 && shown.bottom <= pane.bottom - 80 + 1;
    }, "explanation-31");
  },
};

let failed = 0;
try {
  for (const [name, run] of Object.entries(CASES)) {
    const page = await open();
    try {
      await run(page);
      console.log(`PASS ${name}`);
    } catch (error) {
      failed += 1;
      console.log(`FAIL ${name}: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      if (process.env.CHECK_SHOTS)
        await page.screenshot({ path: path.join(process.env.CHECK_SHOTS, `${name.slice(0, 1)}.png`) });
      await page.close();
    }
  }
} finally {
  await browser.close();
}
console.log(
  failed === 0
    ? "Run follow: every case holds."
    : `Run follow: ${String(failed)} of ${String(Object.keys(CASES).length)} cases fail.`,
);
process.exit(failed === 0 ? 0 : 1);
