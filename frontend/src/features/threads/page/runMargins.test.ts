import { expect, it } from "vitest";
import { runMarginsFit } from "./runMargins";

// Spec: Johannes, 4 Nov 11:11, "when is this view done?", his screenshot with arrows from the review's outline to the
// page's left edge and from its context to the right edge (his 09:34 intent): in a Run's review the outline and the
// context go to the page's margins. His pane measured from that screenshot: the column (56rem, 896 CSS px) spans
// 1,647 of its pixels, so the pane, 1,907 of them, is about 1,037 CSS px wide. There the Run's column gives up width
// so both margins fit; in a pane too narrow even for a narrower column, they don't.
it("fits the review's margins in a pane as wide as his, by narrowing the Run's column", () => {
  expect(runMarginsFit(1037, 16)).toBe(true);
  expect(runMarginsFit(1920 - 240, 16)).toBe(true);
});

it("keeps the panes in the column where even a narrowed column leaves no room", () => {
  expect(runMarginsFit(900, 16)).toBe(false);
  expect(runMarginsFit(0, 16)).toBe(false);
});
