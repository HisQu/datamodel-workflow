// @vitest-environment happy-dom
import fs from "node:fs";
import path from "node:path";
import { expect, it } from "vitest";

/** Every band the pinned reading orders, by its selector: the higher lies over the lower. */
function levels(): Map<string, number> {
  const style = document.createElement("style");
  style.textContent = fs.readFileSync(path.resolve(import.meta.dirname, "pinned-reading.css"), "utf8");
  document.head.append(style);
  const rules = [...(style.sheet?.cssRules ?? [])].filter((rule) => rule instanceof CSSStyleRule);
  style.remove();
  return new Map(
    rules.flatMap((rule) =>
      rule.style.zIndex === "" ? [] : [[rule.selectorText, Number(rule.style.zIndex)] as const],
    ),
  );
}

// The levels others give what meets the bands: a mark in an unpinned text (AnnotationTextEditor, `z-10`) and the Runs
// sidebar open over the page on a phone (Sidebar, `z-30`).
const MARKS = 10;
const OPEN_SIDEBAR = 30;

// Spec: #261 keeps the text in view while its cards are read; what a person types into is never under it. A part's text
// passes the message box on its way up the pane in a window of any height, so the order decides, not the text's height.
it("puts a Run's message box over every pinned band, and the pinned text under them all", () => {
  const { ".app-run-message-box": box, ".app-pinned-text": text, ...others } = Object.fromEntries(levels());
  const rows = Object.values(others);
  expect(rows).toHaveLength(1);
  for (const row of rows) {
    expect(box).toBeGreaterThan(row);
    expect(row).toBeGreaterThan(text ?? Infinity);
  }
});

it("keeps the bands over a text's marks and under the sidebar open over the page", () => {
  const all = [...levels().values()];
  expect(Math.min(...all)).toBeGreaterThan(MARKS);
  expect(Math.max(...all)).toBeLessThan(OPEN_SIDEBAR);
});
