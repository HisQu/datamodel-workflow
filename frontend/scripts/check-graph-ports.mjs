#!/usr/bin/env node
// Browser check of the Workflow graph (processes.md P-14, design D14): every edge starts and
// ends on its cards' ports, and no edge is cut off by the canvas. It loads one Workflow page
// of a running instance four ways: directly; while its tab is hidden (animation frames and
// resize observations held, as a background tab or a hidden preview panel does, then
// released); inside a host that scales the page by 1.25 (a CSS zoom, as at Windows 125 %);
// and with the first step card open (in the editor: with the first step selected). Each
// time it measures, in screen pixels, how far each edge's ends lie from the port they name,
// and fails if any lies more than 2 px off or if no edge is drawn. Where every card is in
// view along an axis, every edge must be too: an edge routed under the row must not run
// out of the canvas. And no edge may pass through a card other than its own two. The view
// must show the legend that explains the edges, the editor as well, and must not cut a
// card's kind or a short port name (up to 16 characters). DMW_CHECK_LANGUAGE=de checks the
// German texts.
//
//   just check-graph-ports /workflows/<item id>@<version> [project id]
//   just check-graph-ports "/workflows/<item id>@<version>?mode=edit" [project id]     (the editor)
//   just check-graph-ports "fixture:dense-32[?mode=edit]" <project id of `just seed-example-register`>
//
// A `fixture:` Workflow is served by the check itself (`graph-fixtures.mjs`): a fictional
// version built from the demo seed's steps, for cases no seed has, such as 32 dense steps.
//
// Needs a running app on this PC (DMW_CHECK_ORIGIN, default http://127.0.0.1:5173; never a
// deployed server, F144) and an account with fictional data: DMW_CHECK_EMAIL and DMW_CHECK_PASSWORD, read from the environment and never
// printed. It runs Playwright's own headless Chromium (`npx playwright install chromium`
// once, or PLAYWRIGHT_CHROMIUM_EXECUTABLE), never a browser of the user's.
/* global document, window -- `measure` and the page callbacks run in the browser. */
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { chromium } from "playwright-core";
import { originOrExit } from "./disposableTarget.mjs";
import { fixtureItem, GRAPH_FIXTURES } from "./graph-fixtures.mjs";

const [target, projectId = null] = process.argv.slice(2);
const editor = target?.includes("mode=edit") === true;
const fixtureName = target?.startsWith("fixture:") === true ? target.slice("fixture:".length).split("?")[0] : null;
const fixture = fixtureName === null ? null : GRAPH_FIXTURES[fixtureName];
if (target === undefined || fixture === undefined || (fixture === null && !target.startsWith("/workflows/"))) {
  console.error(
    `usage: check-graph-ports.mjs /workflows/<item id>@<version>[?mode=edit] [project id], or fixture:<${Object.keys(GRAPH_FIXTURES).join("|")}>[?mode=edit] <project id>`,
  );
  process.exit(2);
}
const workflowPath = fixture === null ? target : `/workflows/${fixture.reference}${editor ? "?mode=edit" : ""}`;
const origin = originOrExit(process.env.DMW_CHECK_ORIGIN ?? "http://127.0.0.1:5173");
const language = process.env.DMW_CHECK_LANGUAGE ?? "en";
const workflowUrl = new URL(origin + workflowPath);
workflowUrl.searchParams.set("lng", language);
const email = process.env.DMW_CHECK_EMAIL;
const password = process.env.DMW_CHECK_PASSWORD;
if (email === undefined || password === undefined) {
  console.error("Set DMW_CHECK_EMAIL and DMW_CHECK_PASSWORD to an account of the instance with fictional data.");
  process.exit(2);
}
const TOLERANCE = 2;

/** Holds animation frames and resize observations until `window.__releaseRendering()`. */
const HOLD_RENDERING = `(() => {
  let held = true;
  const frames = [];
  const observations = [];
  const nativeFrame = window.requestAnimationFrame.bind(window);
  window.requestAnimationFrame = (callback) => { if (!held) return nativeFrame(callback); frames.push(callback); return 100000 + frames.length; };
  const nativeCancel = window.cancelAnimationFrame.bind(window);
  window.cancelAnimationFrame = (id) => { if (id > 100000) frames[id - 100001] = null; else nativeCancel(id); };
  const NativeObserver = window.ResizeObserver;
  window.ResizeObserver = class extends NativeObserver {
    constructor(callback) { super((entries, observer) => { if (held) observations.push(() => callback(entries, observer)); else callback(entries, observer); }); }
  };
  window.__releaseRendering = () => {
    held = false;
    const now = performance.now();
    for (const callback of frames.splice(0)) if (callback) callback(now);
    document.body.getBoundingClientRect();
    for (const run of observations.splice(0)) run();
  };
})();`;

const ZOOMED_HOST = `document.addEventListener("DOMContentLoaded", () => { document.documentElement.style.zoom = "1.25"; });`;

/** In the page: each edge's distance from its two ports, in screen pixels. */
function measure() {
  const toScreen = (pathElement, length) => {
    const point = pathElement.getPointAtLength(length);
    const matrix = pathElement.getScreenCTM();
    return {
      x: matrix.a * point.x + matrix.c * point.y + matrix.e,
      y: matrix.b * point.x + matrix.d * point.y + matrix.f,
    };
  };
  const gap = (point, rect) =>
    Math.hypot(
      Math.max(rect.left - point.x, 0, point.x - rect.right),
      Math.max(rect.top - point.y, 0, point.y - rect.bottom),
    );
  const portOf = (nodeId, portId) => {
    const card = [...document.querySelectorAll(".react-flow__node")].find((element) => element.dataset.id === nodeId);
    const marked = card === undefined ? [] : [...card.querySelectorAll("[data-port], [data-handleid]")];
    return (
      marked.find((element) => element.dataset.port === portId) ??
      marked.find((element) => element.dataset.handleid === portId) ??
      null
    );
  };
  const canvas = document.querySelector(".react-flow")?.getBoundingClientRect();
  const cards = [...document.querySelectorAll(".react-flow__node")].map((card) => card.getBoundingClientRect());
  const within = (rect, low, high) =>
    canvas !== undefined && rect[low] >= canvas[low] - 0.5 && rect[high] <= canvas[high] + 0.5;
  // An axis along which every card is in view: every edge must be in view along it too.
  const axes = [
    ["left", "right"],
    ["top", "bottom"],
  ].filter(([low, high]) => cards.every((rect) => within(rect, low, high)));
  // Cards, not open frames: an edge inside a frame lies within it by design.
  const cardBoxes = [...document.querySelectorAll(".react-flow__node-processCard")].map((card) => ({
    id: card.dataset.id,
    rect: card.getBoundingClientRect(),
  }));
  const through = (edge) => {
    const length = edge.getTotalLength();
    const crossed = new Set();
    for (let along = 0; along <= length; along += 3) {
      const point = toScreen(edge, along);
      for (const card of cardBoxes) {
        if (card.id === edge.dataset.sourceNode || card.id === edge.dataset.targetNode) continue;
        const inside =
          point.x > card.rect.left + 2 &&
          point.x < card.rect.right - 2 &&
          point.y > card.rect.top + 2 &&
          point.y < card.rect.bottom - 2;
        if (inside) crossed.add(card.id);
      }
    }
    return [...crossed];
  };
  return [...document.querySelectorAll("path[data-source-node]")].map((edge) => {
    const source = portOf(edge.dataset.sourceNode, edge.dataset.sourcePort);
    const target = portOf(edge.dataset.targetNode, edge.dataset.targetPort);
    const rect = edge.getBoundingClientRect();
    return {
      edge: `${edge.dataset.sourceNode} ${edge.dataset.sourcePort} → ${edge.dataset.targetNode} ${edge.dataset.targetPort}`,
      start: source === null ? null : gap(toScreen(edge, 0), source.getBoundingClientRect()),
      end: target === null ? null : gap(toScreen(edge, edge.getTotalLength()), target.getBoundingClientRect()),
      cutOff: axes.some(([low, high]) => !within(rect, low, high)),
      through: through(edge),
    };
  });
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

const executablePath = chromiumExecutable();
if (executablePath === undefined) {
  console.error(
    "No Playwright Chromium found: run `npx playwright install chromium-headless-shell` once, or set PLAYWRIGHT_CHROMIUM_EXECUTABLE.",
  );
  process.exit(2);
}

const browser = await chromium.launch({ executablePath });
let failed = false;
try {
  const runs = [
    { name: "direct load", init: [], release: false, open: false },
    { name: "loaded while hidden", init: [HOLD_RENDERING], release: true, open: false },
    { name: "in a host scaled by 1.25", init: [ZOOMED_HOST], release: false, open: false },
    {
      name: editor ? "in the editor, with the first step selected" : "with the first step card open",
      init: [],
      release: false,
      open: true,
    },
  ];
  for (const run of runs) {
    const context = await browser.newContext({ viewport: { width: 1920, height: 1080 } });
    if (projectId !== null) {
      await context.addInitScript((id) => {
        localStorage.setItem("dmw.selectedProject", id);
      }, projectId);
    }
    for (const script of run.init) await context.addInitScript({ content: script });
    const login = await context.request.post(`${origin}/api/accounts/sessions`, {
      data: { email, password, transport: "cookie" },
    });
    if (!login.ok()) throw new Error(`Sign-in failed with HTTP ${String(login.status())}.`);
    const page = await context.newPage();
    if (fixture !== null) {
      await page.route(`**/api/content/items/${fixture.reference}`, (route) =>
        route.fulfill({ json: fixtureItem(fixture) }),
      );
    }
    await page.goto(workflowUrl.href, { waitUntil: "networkidle" });
    await page.waitForFunction((expected) => document.documentElement.lang === expected, language, { timeout: 5000 });
    if (run.release) {
      await page.waitForTimeout(2000);
      await page.evaluate(() => {
        window.__releaseRendering();
      });
    }
    await page.waitForSelector("path[data-source-node]", { timeout: 30000 });
    if (run.open) {
      const opener = editor
        ? ".react-flow__node button[aria-pressed='false']"
        : ".react-flow__node button[data-opens='settings'][aria-expanded='false']";
      await page.locator(opener).first().click();
    }
    await page.waitForTimeout(1500);
    const edges = await page.evaluate(measure);
    const legend = await page.locator(".app-flow-legend").count();
    const cut = await page.evaluate(() =>
      [...document.querySelectorAll(".react-flow__node .app-flow-card-kind, .react-flow__node .app-flow-port-name")]
        .filter((label) => (label.textContent ?? "").length <= 16 && label.scrollWidth > label.clientWidth + 1)
        .map((label) => `${label.closest(".react-flow__node")?.dataset.id ?? "?"}: ${label.textContent ?? ""}`),
    );
    const off = edges.filter(
      (edge) =>
        edge.start === null ||
        edge.end === null ||
        edge.start > TOLERANCE ||
        edge.end > TOLERANCE ||
        edge.cutOff ||
        edge.through.length > 0,
    );
    const worst = Math.max(0, ...edges.map((edge) => Math.max(edge.start ?? Infinity, edge.end ?? Infinity)));
    const ok = edges.length > 0 && off.length === 0 && legend > 0 && cut.length === 0;
    failed ||= !ok;
    console.log(
      `${ok ? "ok  " : "FAIL"} ${run.name}: ${String(edges.length)} edges, worst ${worst.toFixed(1)} px, ${String(edges.filter((edge) => edge.cutOff).length)} cut off, ${String(edges.filter((edge) => edge.through.length > 0).length)} through a card`,
    );
    if (legend === 0) console.log("       no legend explains the edges");
    for (const label of cut) console.log(`       cut: ${label}`);
    for (const edge of off)
      console.log(
        `       ${edge.edge}: start ${String(edge.start?.toFixed(1))}, end ${String(edge.end?.toFixed(1))}${edge.cutOff ? ", cut off by the canvas" : ""}${edge.through.length > 0 ? `, through ${edge.through.join(", ")}` : ""}`,
      );
    await context.close();
  }
} finally {
  await browser.close();
}
process.exit(failed ? 1 : 0);
