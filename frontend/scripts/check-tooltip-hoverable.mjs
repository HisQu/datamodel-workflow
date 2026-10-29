/** S1 regression: the real annotation label beneath a tooltip's gap still receives clicks.
 * Run with `node scripts/check-tooltip-hoverable.mjs`; needs Playwright's headless Chromium.
 * Fictional components only, bundled in memory, with no server or browser profile.
 */
import assert from "node:assert/strict";
import fs from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { chromium } from "playwright-core";
import postcss from "postcss";
import tailwindcss from "tailwindcss";

const frontend = fileURLToPath(new URL("../", import.meta.url));
const contents = `
import React from "react";
import { createRoot } from "react-dom/client";
import AnnotationTextEditor from "./src/features/annotation/AnnotationTextEditor";
import AnchoredTooltip from "./src/ui/overlays/AnchoredTooltip";
import { useAnchoredTooltip } from "./src/ui/overlays/useAnchoredTooltip";
const root = createRoot(document.getElementById("root"));
window.selected = null;
if (!window.probeOnly) root.render(<AnnotationTextEditor text="Ada Curator of Sonstwo"
  entities={[{id:"0",type:"person",value:"Ada Curator",start:0,end:11,note:"petitioner"}]}
  labelNames={new Map([["person","Person"]])} editable={true}
  selectLabel="Label" addLabel="Add" deleteLabel="Delete" annotationListLabel="Annotations"
  onSelectAnnotation={id => { window.selected = id; }} />);
function Probe() {
  const tooltip = useAnchoredTooltip();
  return <><button id="anchor" style={{position:"absolute",left:100,top:100,width:120,height:30}}
    {...tooltip.hoverProps()} {...tooltip.focusProps()}>Fictional anchor</button>
    {tooltip.shown && <AnchoredTooltip anchor={tooltip.shown.anchor}>Fictional <strong>tooltip</strong></AnchoredTooltip>}</>;
}
if (window.probeOnly) root.render(<Probe/>);
`;
const bundle = await build({
  stdin: { contents, resolveDir: frontend, loader: "tsx" },
  bundle: true, write: false, format: "iife", jsx: "automatic",
  define: { "process.env.NODE_ENV": '"production"' },
});
const utilities = await postcss([tailwindcss({
  content: [path.join(frontend, "src/**/*.{ts,tsx}")],
})]).process("@tailwind base; @tailwind utilities;", { from: undefined });
const styles = await Promise.all(["tokens", "components", "buttons"].map(
  (name) => fs.readFile(path.join(frontend, `src/theme/base/${name}.css`), "utf8"),
));
const browser = await chromium.launch({
  headless: true,
  ...(process.env.CHECK_CHROMIUM ? { executablePath: process.env.CHECK_CHROMIUM } : {}),
});
try {
  const openPage = async (probeOnly) => {
    const page = await browser.newPage();
    page.setDefaultTimeout(5000);
    await page.setContent('<html><body style="margin:40px;font-family:Arial,sans-serif"><div id="root"></div></body></html>');
    await page.evaluate((value) => { globalThis.probeOnly = value; }, probeOnly);
    await page.addStyleTag({ content: `${utilities.css}\n${styles.join("\n")}` });
    await page.addScriptTag({ content: bundle.outputFiles[0].text });
    return page;
  };
  let page = await openPage(false);
  const source = page.locator('[data-annotation-source="true"]').first();
  await source.waitFor();
  const bounds = await source.boundingBox();
  assert.ok(bounds, "The fictional annotation source is visible");
  await page.mouse.move(bounds.x + bounds.width / 2, bounds.y + bounds.height / 2);
  let tooltip = page.locator(".app-anchored-tooltip");
  await tooltip.waitFor();
  const label = page.locator('button[data-annotation-control="true"][data-tooltip-owner]');
  const labelBounds = await label.boundingBox();
  assert.ok(labelBounds, "The annotation label is visible");
  // The reviewer's witness: two pixels below the source, at the label's horizontal centre.
  const point = { x: labelBounds.x + labelBounds.width / 2, y: bounds.y + bounds.height + 2 };
  assert.ok(point.y >= labelBounds.y && point.y < labelBounds.y + labelBounds.height, "The witness is inside the real label");
  assert.equal(await page.evaluate(({ x, y }) => globalThis.document.elementFromPoint(x, y)?.closest("button")?.getAttribute("aria-label"), point), "Person: Ada Curator", "The transparent gap must not intercept the annotation label");
  await page.mouse.click(point.x, point.y);
  assert.equal(await page.evaluate(() => globalThis.selected), "0", "The real label selects annotation 0 beneath the tooltip's gap");

  await page.close();
  page = await openPage(true);
  tooltip = page.locator(".app-anchored-tooltip");
  const anchor = page.locator("#anchor");
  await anchor.waitFor();
  const move = async (y) => {
    await page.mouse.move(160, y);
    await page.evaluate(() => new Promise(globalThis.requestAnimationFrame));
  };
  await move(129);
  await tooltip.waitFor();
  const gap = await tooltip.boundingBox();
  const surface = await tooltip.locator(".app-tooltip").boundingBox();
  assert.ok(gap && surface);
  assert.equal(surface.y - gap.y, 4, "Keep the visual gap");
  for (let y = gap.y; y < surface.y + surface.height / 2; y += 0.5) {
    await move(y);
    assert.equal(await tooltip.count(), 1, `Tooltip stays open during traversal at y=${y}`);
  }
  await move(132);
  assert.equal(await tooltip.count(), 1, "The pointer can return through the hit-test-free gap");
  await page.mouse.move(400, 132);
  await page.evaluate(() => new Promise(globalThis.requestAnimationFrame));
  assert.equal(await tooltip.count(), 0, "Leaving the virtual bridge closes the tooltip");
  await move(120);
  await tooltip.waitFor();
  await move(140);
  await page.keyboard.press("Escape");
  assert.equal(await tooltip.count(), 0, "Escape dismisses the hovered tooltip");
  console.log("PASS: S1 real annotation-label click, gap traversal both ways, leaving the gap and Escape");
} finally {
  await browser.close();
}
