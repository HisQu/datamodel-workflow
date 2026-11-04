// @vitest-environment happy-dom
import { expect, it } from "vitest";
import { scrollPaneOf } from "./runMargins";

// Spec: Sol review R13 (4 Nov): a margin's pane must fit the scroll pane the Run page sits in, which starts below the
// top bar and the tabs, not the window; at a 1,277 x 1,000 window the window's height left 36 px of it under the
// message box. The Run page measures that scroll pane: the nearest ancestor that scrolls vertically.
it("finds the scroll pane a Run page sits in, past ancestors that don't scroll", () => {
  const pane = document.createElement("div");
  pane.style.overflowY = "auto";
  const column = document.createElement("div");
  const page = document.createElement("div");
  pane.append(column);
  column.append(page);
  document.body.append(pane);
  try {
    expect(scrollPaneOf(page)).toBe(pane);
    expect(scrollPaneOf(pane)).toBeNull();
  } finally {
    pane.remove();
  }
});
