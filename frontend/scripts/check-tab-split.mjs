/** Dragging a work tab splits and joins tab groups (F90, ADR-0039), also after a tab was double-clicked.
 * A double-click on a tab once maximized its group: the other groups hid, and no drag could split again.
 * Run with `node scripts/check-tab-split.mjs`; needs Playwright's headless Chromium.
 * The docking settings (`tabLayout.ts`) with fictional tabs, bundled in memory, with no server or browser profile.
 */
import assert from "node:assert/strict";
import fs from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { chromium } from "playwright-core";

const frontend = fileURLToPath(new URL("../", import.meta.url));
const contents = `
import React from "react";
import { createRoot } from "react-dom/client";
import { Layout } from "flexlayout-react";
import { addTab, freshLayout } from "./src/shell/workspace/tabs/tabLayout";
const model = freshLayout("/threads");
for (const route of ["/workflows", "/profile"]) model.doAction(addTab(model.getFirstTabSet(), route).action);
createRoot(document.getElementById("root")).render(
  <Layout model={model} factory={(node) => <p className="page">{node.getName()}</p>} />);
`;
const bundle = await build({
  stdin: { contents, resolveDir: frontend, loader: "tsx" },
  bundle: true,
  write: false,
  format: "iife",
  jsx: "automatic",
  define: { "process.env.NODE_ENV": '"production"' },
});
const styles = await fs.readFile(
  new URL("node_modules/flexlayout-react/style/light.css", `file:///${frontend.replaceAll("\\", "/")}`),
  "utf8",
);
const browser = await chromium.launch({
  headless: true,
  ...(process.env.CHECK_CHROMIUM ? { executablePath: process.env.CHECK_CHROMIUM } : {}),
});

/** Each group shown, left to right: its tabs' names. */
const shownGroups = (page) =>
  page.evaluate(() =>
    [...globalThis.document.querySelectorAll(".flexlayout__tabset_container")]
      .filter((group) => group.getBoundingClientRect().width > 0)
      .sort((a, b) => a.getBoundingClientRect().left - b.getBoundingClientRect().left)
      .map((group) => [...group.querySelectorAll(".flexlayout__tab_button_content")].map((label) => label.textContent)),
  );

/** Drags the tab named `name` with the mouse, as a person does, and drops it at (x, y). */
async function dragTab(page, name, x, y) {
  const from = await page.locator(".flexlayout__tab_button", { hasText: name }).first().boundingBox();
  assert.ok(from, `The tab ${name} shows`);
  await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
  await page.mouse.down();
  await page.mouse.move(from.x + from.width / 2 + 12, from.y + from.height / 2 + 12, { steps: 4 });
  await page.mouse.move(x, y, { steps: 20 });
  await page.mouse.up();
  await page.waitForTimeout(200);
}

const rightEdge = async (page) => {
  const area = await page.locator(".flexlayout__layout").boundingBox();
  return [area.x + area.width - 20, area.y + area.height / 2];
};
const stripEnd = async (page, index) => {
  const strip = await page.locator(".flexlayout__tabset_tabbar_outer").nth(index).boundingBox();
  return [strip.x + strip.width - 30, strip.y + strip.height / 2];
};

try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
  page.setDefaultTimeout(5000);
  const errors = [];
  page.on("pageerror", (error) => {
    errors.push(error.message);
  });
  // Served at localhost, a secure context, for the tab ids' crypto.randomUUID; Playwright answers, no server runs.
  await page.route("http://localhost/check", (route) =>
    route.fulfill({
      contentType: "text/html",
      body: '<html><body style="margin:0;font-family:Arial,sans-serif"><div id="root" style="position:absolute;inset:0"></div></body></html>',
    }),
  );
  await page.goto("http://localhost/check");
  await page.addStyleTag({ content: styles });
  await page.addScriptTag({ content: bundle.outputFiles[0].text });
  await page
    .locator(".flexlayout__tab_button", { hasText: "/profile" })
    .waitFor({ timeout: 2000 })
    .catch(() => undefined);
  assert.deepEqual(errors, [], "The fictional layout renders");
  assert.deepEqual(await shownGroups(page), [["/threads", "/workflows", "/profile"]]);

  // One group: a tab dragged to the right edge opens a group of its own there.
  await dragTab(page, "/threads", ...(await rightEdge(page)));
  assert.deepEqual(
    await shownGroups(page),
    [["/workflows", "/profile"], ["/threads"]],
    "A tab dragged to the edge splits the work area",
  );

  // A double-click on a tab, as a person opens it: every group stays in view, and a drag still splits.
  await page.locator(".flexlayout__tab_button", { hasText: "/profile" }).dblclick();
  await page.waitForTimeout(200);
  assert.deepEqual(
    await shownGroups(page),
    [["/workflows", "/profile"], ["/threads"]],
    "A double-clicked tab hides no group",
  );
  await dragTab(page, "/workflows", ...(await rightEdge(page)));
  assert.deepEqual(
    await shownGroups(page),
    [["/profile"], ["/threads"], ["/workflows"]],
    "After a double-click a drag to the edge still splits",
  );

  // Onto another group's tab strip: the tab joins that group; its emptied group goes.
  await dragTab(page, "/workflows", ...(await stripEnd(page, 1)));
  assert.deepEqual(
    await shownGroups(page),
    [["/profile"], ["/threads", "/workflows"]],
    "A tab dropped on a tab strip joins that group",
  );
  await dragTab(page, "/profile", ...(await stripEnd(page, 1)));
  assert.deepEqual(
    await shownGroups(page),
    [["/threads", "/workflows", "/profile"]],
    "The last tab of a group dropped on another strip leaves one group",
  );
  console.log("ok   tabs split by a drag to the edge and join on a tab strip, also after a double-click on a tab");
} finally {
  await browser.close();
}
