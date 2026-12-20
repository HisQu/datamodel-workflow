// @vitest-environment happy-dom
// Spec: F164 (Johannes, 13:02, decided 14:30: "Pass on for the 21:00"): a jump within a page moves keyboard focus to
// its target and marks it briefly, so something visibly happens also when the target is already close; it respects
// reduced motion: no smooth scroll, and the mark holds rather than fades (theme: [data-jumped], whose animation's
// end ends the mark).
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { JUMP_MARK_ANIMATION, jumpTo } from "./jumpTarget";

let target: HTMLElement;
let scrolled: ScrollIntoViewOptions[];

function reducedMotion(reduce: boolean): void {
  vi.stubGlobal("matchMedia", (query: string) => ({
    matches: reduce && query.includes("prefers-reduced-motion: reduce"),
    media: query,
  }));
}

/** The browser saying an animation ended on `element`, bubbling as it does. */
function animationEnded(element: Element, animationName: string): void {
  element.dispatchEvent(Object.assign(new Event("animationend", { bubbles: true }), { animationName }));
}

beforeEach(() => {
  vi.useFakeTimers();
  reducedMotion(false);
  target = document.createElement("section");
  scrolled = [];
  target.scrollIntoView = (options?: boolean | ScrollIntoViewOptions) => {
    scrolled.push(typeof options === "object" ? options : {});
  };
  document.body.append(target);
});
afterEach(() => {
  target.remove();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it("brings the target into view, moves keyboard focus to it and marks it until the mark has been shown", () => {
  jumpTo(target, "start");
  vi.advanceTimersToNextFrame();

  expect(scrolled).toEqual([{ block: "start", behavior: "smooth" }]);
  expect(document.activeElement).toBe(target);
  expect(target.hasAttribute("data-jumped")).toBe(true);
  animationEnded(target, JUMP_MARK_ANIMATION);
  expect(target.hasAttribute("data-jumped")).toBe(false);
  // marks the target again when it is jumped to again.
  jumpTo(target, "start");
  vi.advanceTimersToNextFrame();
  animationEnded(target, JUMP_MARK_ANIMATION);

  jumpTo(target, "start");
  vi.advanceTimersToNextFrame();

  expect(target.hasAttribute("data-jumped")).toBe(true);
});

it("keeps the mark while another animation inside the target ends", () => {
  const spinner = document.createElement("span");
  target.append(spinner);
  jumpTo(target, "start");
  vi.advanceTimersToNextFrame();

  animationEnded(spinner, "app-spin");

  expect(target.hasAttribute("data-jumped")).toBe(true);
});

it("shows and marks the target without taking focus when told so, leaving the person where they are", () => {
  const field = document.createElement("textarea");
  document.body.append(field);
  field.focus();

  jumpTo(target, "start", { takeFocus: false });
  vi.advanceTimersToNextFrame();

  expect(scrolled).toEqual([{ block: "start", behavior: "smooth" }]);
  expect(document.activeElement).toBe(field);
  expect(target.hasAttribute("data-jumped")).toBe(true);
  field.remove();
});

it("scrolls at once for a person who asks for reduced motion", () => {
  reducedMotion(true);

  jumpTo(target, "center");
  vi.advanceTimersToNextFrame();

  expect(scrolled).toEqual([{ block: "center", behavior: "auto" }]);
  expect(document.activeElement).toBe(target);
});
