// A walk in one headless browser: its segments, each in its person's context. Moved from drive.ts.
import fs from "node:fs";
import path from "node:path";
import { chromium, type Browser, type Page } from "playwright-core";
import { abortedByNetworkChange } from "../networkChange.mjs";
import { capture, controls, firstLine, networkChanged, run, shoot, steady } from "./walkActions.ts";
import { accounts, pages, segments, type Account, type Segment, type SegmentResult } from "./walkFormat.ts";
import { cut, lines, say } from "./walkOutput.ts";

// No separate GPU process. Fleet hosts' WSL hands Chromium the host's GPU (/dev/dxg). There the
// GPU process stopped the page's frames (D2b), and with --disable-gpu alone it still started and
// crashed at launch, its log ending at the GPU process's sandbox. --disable-gpu and
// --disable-software-rasterizer leave no GL, hardware or SwiftShader, which the app (no WebGL)
// doesn't need. Chromium 156 (headless shell 1248) still runs its display compositor in a GPU
// process then; --in-process-gpu runs it in the browser process instead (Sol, D2b review).
const BROWSER_ARGS = ["--disable-gpu", "--disable-software-rasterizer", "--in-process-gpu"];
// How long the browser's report on its rendering may take before the walk goes on without it.
const REPORT_TIMEOUT = 10000;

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

/** A page in a new context for the segment, signed in as its person's account if it has one, unless the segment
 * starts signed out to sign in on the page. */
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
  if (account !== undefined && !segment.signedOutAtStart) {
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
    say(`PAGE ERROR: ${cut(error.message, 300)}`);
  });
  page.on("console", (message) => {
    if (message.type() === "error") say(`CONSOLE ERROR: ${cut(message.text(), 300)}`);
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

/** Starts the walk's browser: headless Chromium, or a test's double. */
export type Launch = () => Promise<Browser>;

function headlessChromium(): Promise<Browser> {
  return chromium.launch({
    headless: true,
    args: BROWSER_ARGS,
    ...(process.env["CHECK_CHROMIUM"] ? { executablePath: process.env["CHECK_CHROMIUM"] } : {}),
  });
}

/** The walk's segments in one browser, each segment's result into `results` as it ends; throws
 * when the walk can't go on at all (no browser, or the browser gone). */
export async function walk(given: Walk, results: SegmentResult[], launch: Launch = headlessChromium): Promise<void> {
  const planned = segments(JSON.parse(fs.readFileSync(given.file, "utf8")));
  const people = accounts(given.accounts);
  const named = pages(given.pages);
  const unseeded = planned.find((segment) => segment.person !== undefined && !people.has(segment.person));
  if (unseeded?.person !== undefined)
    throw new Error(`the seed made no ${unseeded.person}, and this walk signs in as one`);
  const shots = path.join(given.out, "shots");
  fs.mkdirSync(shots, { recursive: true });
  const browser = await launch();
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
    const theme = segment.theme === undefined ? "" : ` ${segment.theme}`;
    const size = `${String(segment.width)}x${String(segment.height)}`;
    const start = segment.signedOutAtStart ? " starting signed out" : "";
    const context = `${segment.person ?? "signed out"}${start} ${segment.locale} ${size}${theme}`;
    // A context is shared only by segments alike in all of these: one that started signed out is never one an API
    // sign-in touched, and the other way round.
    const key = JSON.stringify([segment.person ?? null, segment.signedOutAtStart, segment.locale, size, theme]);
    const page = opened.get(key) ?? (await openedPage(browser, prepared.origin, account, segment));
    opened.set(key, page);
    say(`SEGMENT ${String(index + 1)}: ${context}`);
    let completed = 0;
    try {
      for (const planned of segment.actions) {
        await run(page, prepared.origin, prepared.named, planned.step, account);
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
        for (const line of lines(error.message).slice(1)) say(`  ${line}`);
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
