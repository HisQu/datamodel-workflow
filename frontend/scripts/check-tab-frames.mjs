#!/usr/bin/env node
// Browser check of the work tabs' frames (F90, F45, TR-B3-02): two Threads in two tab groups,
// each with its long log, both stay in view. A tab's page scrolls in its own scroller only;
// nothing around it may be scrolled by code, as a log's scroll to its end once did with
// FlexLayout's movable box, which left a tab blank. It opens the first Thread with the second
// beside it, then the first again in the left group from the Thread list, waits for both
// logs (at most a minute), scrolls each log to its end as the log does, and fails unless
// exactly those two pages show, each with its log, nothing around them has moved, and each
// page's composer is inside its tab.
//
//   just check-tab-frames <thread id> <other thread id> [project id]
//
// Needs a running app on this PC (DMW_CHECK_ORIGIN, default http://127.0.0.1:5173; never a
// deployed server, F144) and an account with fictional data: DMW_CHECK_EMAIL and DMW_CHECK_PASSWORD, read from the environment and never
// printed. An https origin with its own root (a rehearsal stack's Caddy) names that root in
// DMW_CHECK_CA. It runs Playwright's own headless Chromium, never a browser of the user's.
/* global document -- the measuring callback runs in the browser. */
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import tls from "node:tls";
import { chromium } from "playwright-core";
import { originOrExit } from "./disposableTarget.mjs";

const [threadId, besideId, projectId = null] = process.argv.slice(2);
/** How long both logs may take to arrive. */
const LOGS_DEADLINE_MS = 60_000;
const origin = originOrExit(process.env.DMW_CHECK_ORIGIN ?? "http://127.0.0.1:5173");
const email = process.env.DMW_CHECK_EMAIL;
const password = process.env.DMW_CHECK_PASSWORD;
if (threadId === undefined || besideId === undefined) {
  console.error("usage: check-tab-frames.mjs <thread id> <other thread id> [project id]");
  process.exit(2);
}
if (!email || !password) {
  console.error("Set DMW_CHECK_EMAIL and DMW_CHECK_PASSWORD to an account of the instance with fictional data.");
  process.exit(2);
}

function chromiumExecutable() {
  if (process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE) return process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE;
  const cache =
    process.platform === "win32"
      ? path.join(process.env.LOCALAPPDATA ?? "", "ms-playwright")
      : path.join(
          os.homedir(),
          process.platform === "darwin" ? "Library/Caches/ms-playwright" : ".cache/ms-playwright",
        );
  const shells = fs.existsSync(cache)
    ? fs
        .readdirSync(cache)
        .filter((name) => name.startsWith("chromium_headless_shell-"))
        .sort()
        .reverse()
    : [];
  for (const shell of shells) {
    for (const candidate of [
      "chrome-headless-shell-win64/chrome-headless-shell.exe",
      "chrome-headless-shell-linux64/chrome-headless-shell",
      "chrome-headless-shell-mac-arm64/chrome-headless-shell",
      "chrome-headless-shell-mac-x64/chrome-headless-shell",
    ]) {
      const executable = path.join(cache, shell, candidate);
      if (fs.existsSync(executable)) return executable;
    }
  }
  return undefined;
}

/** The served certificate's key, checked against DMW_CHECK_CA, so the browser trusts that one key and nothing else. */
async function pinnedKey(url) {
  const ca = fs.readFileSync(process.env.DMW_CHECK_CA ?? "");
  return new Promise((resolve, reject) => {
    const socket = tls.connect(
      { host: url.hostname, port: Number(url.port || 443), servername: url.hostname, ca, timeout: 10_000 },
      () => {
        const certificate = new crypto.X509Certificate(socket.getPeerCertificate().raw);
        resolve(
          crypto
            .createHash("sha256")
            .update(certificate.publicKey.export({ type: "spki", format: "der" }))
            .digest("base64"),
        );
        socket.end();
      },
    );
    socket.on("error", reject);
    socket.on("timeout", () => {
      socket.destroy(new Error(`No TLS answer from ${url.host} within 10 s.`));
    });
  });
}

/** Each tab group's page: how far each box around it was scrolled, and whether its heading and composer are inside its tab. */
function measure() {
  return [...document.querySelectorAll(".app-tabs .app-main")]
    .filter((main) => main.getBoundingClientRect().width > 0)
    .map((main) => {
      const frame = main.getBoundingClientRect();
      const moved = [];
      for (let node = main.parentElement; node !== null && node !== document.body; node = node.parentElement) {
        if (node.scrollTop !== 0 || node.scrollLeft !== 0)
          moved.push(`${String(node.className).split(" ")[0] || node.tagName} by ${String(node.scrollTop)} px`);
      }
      const inFrame = (element) => {
        if (element === null) return false;
        const rect = element.getBoundingClientRect();
        return rect.bottom > frame.top && rect.top < frame.bottom && rect.height > 0;
      };
      // A log that never loaded has nothing to scroll: the check would prove nothing.
      const entries = main.querySelectorAll('[id^="entry-"]').length;
      return {
        title: main.querySelector("h2")?.textContent ?? "(no heading)",
        moved,
        entries,
        composerShown: inFrame(main.querySelector(".sticky.bottom-0")),
      };
    });
}

const executablePath = chromiumExecutable();
if (executablePath === undefined) {
  console.error("No Playwright Chromium found: run `just check-browser` once, or set PLAYWRIGHT_CHROMIUM_EXECUTABLE.");
  process.exit(2);
}
const url = new URL(origin);
const args =
  url.protocol === "https:" && process.env.DMW_CHECK_CA
    ? [`--ignore-certificate-errors-spki-list=${await pinnedKey(url)}`]
    : [];
const browser = await chromium.launch({ executablePath, args });
let failed = false;
try {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  if (projectId !== null)
    await context.addInitScript((id) => {
      localStorage.setItem("dmw.selectedProject", id);
    }, projectId);
  const page = await context.newPage();
  page.setDefaultTimeout(30_000);
  await page.goto(`${origin}/login`);
  const status = await page.evaluate(
    async ([account, secret]) =>
      (
        await fetch("/api/accounts/sessions", {
          method: "POST",
          credentials: "include",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({ email: account, password: secret, transport: "cookie" }),
        })
      ).status,
    [email, password],
  );
  if (status >= 300) throw new Error(`Sign-in failed with HTTP ${String(status)}.`);
  // The other Thread beside the Thread list, then the first Thread from the list in the left group.
  await page.goto(`${origin}/threads?split=${encodeURIComponent(`/threads/${besideId}`)}`);
  await page.locator(".app-tabs h2").nth(1).waitFor();
  await page.waitForTimeout(3000);
  await page
    .locator(`.app-tabs a[href^="/threads/${threadId}"], aside a[href^="/threads/${threadId}"]`)
    .first()
    .click();
  // Both Threads' logs, each with its end marker, within a deadline; then a moment for the log's own scroll.
  await page
    .waitForFunction(
      () => {
        const pages = [...document.querySelectorAll(".app-tabs .app-main")].filter(
          (main) => main.getBoundingClientRect().width > 0,
        );
        return (
          pages.length === 2 &&
          pages.every(
            (main) =>
              main.querySelector('[id^="entry-"]') !== null && main.querySelector('[class*="scroll-mb-"]') !== null,
          )
        );
      },
      null,
      { timeout: LOGS_DEADLINE_MS },
    )
    .catch(() => undefined);
  await page.waitForTimeout(1500);
  // The step that moved the frame, once more in each tab, so the check doesn't hang on timing:
  // the log scrolls its end marker into view, as it does for each new entry (EntryLog).
  await page.evaluate(() => {
    for (const end of document.querySelectorAll('.app-tabs .app-main [class*="scroll-mb-"]'))
      end.scrollIntoView({ block: "end" });
  });
  await page.waitForTimeout(500);
  const shownPages = await page.evaluate(measure);
  const address = new URL(page.url()).pathname;
  if (shownPages.length !== 2 || address !== `/threads/${threadId}`) {
    console.log(
      `FAIL expected the two Threads in two tab groups, the first in the address; saw ${String(shownPages.length)} page(s) at ${address}`,
    );
    failed = true;
  }
  for (const shown of shownPages) {
    const problems = [
      ...(shown.entries === 0 ? ["its log didn't load, so nothing was checked"] : []),
      ...shown.moved.map((moved) => `the box around the page was scrolled: ${moved}`),
      ...(shown.composerShown ? [] : ["its composer is out of its tab"]),
    ];
    console.log(
      `${problems.length === 0 ? "ok  " : "FAIL"} ${shown.title}${problems.length === 0 ? "" : `: ${problems.join("; ")}`}`,
    );
    if (problems.length > 0) failed = true;
  }
} finally {
  await browser.close();
}
process.exit(failed ? 1 : 0);
