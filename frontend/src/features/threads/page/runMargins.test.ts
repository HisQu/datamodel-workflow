import { expect, it } from "vitest";
import { runMarginsFit } from "./runMargins";

// Spec: Johannes, 4 Nov 11:11, "when is this view done?", his screenshot with arrows from the review's outline to the
// page's left edge and from its context to the right edge (his 09:34 intent): in a Run's review the outline and the
// context go to the page's margins. His pane, measured from that screenshot (the 56rem column spans 1,647 of its
// pixels), is about 1,037 CSS px wide; the pane's 24 px padding a side leaves a content width of 989 px, which is what
// the margins share (measured on a sandbox at a 1,277 px window: 100cqw = 989). There the Run's column gives up width
// so both margins fit; in a pane too narrow even for a narrower column, they don't.
it("fits the review's margins in a pane as wide as his, by narrowing the Run's column", () => {
  expect(runMarginsFit(989, 16)).toBe(true);
  expect(runMarginsFit(1920 - 240 - 48, 16)).toBe(true);
});

it("keeps the panes in the column where even a narrowed column leaves no room", () => {
  expect(runMarginsFit(900, 16)).toBe(false);
  expect(runMarginsFit(0, 16)).toBe(false);
});
