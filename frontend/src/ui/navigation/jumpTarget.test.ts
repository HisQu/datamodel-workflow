// @vitest-environment happy-dom
// Spec: F164 (Johannes, 13:02, decided 14:30: "Pass on for the 21:00"): a jump within a page moves keyboard focus to
// its target and marks it briefly, so something visibly happens also when the target is already close; it respects
// reduced motion: no smooth scroll, and the mark holds rather than fades (theme: [data-jumped]).
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { jumpTo } from "./jumpTarget";

let target: HTMLElement;
let scrolled: ScrollIntoViewOptions[];

function reducedMotion(reduce: boolean): void {
  vi.stubGlobal("matchMedia", (query: string) => ({ matches: reduce && query.includes("prefers-reduced-motion: reduce"), media: query }));
}

beforeEach(() => {
  vi.useFakeTimers();
  reducedMotion(false);
  target = document.createElement("section");
  scrolled = [];
  target.scrollIntoView = (options?: boolean | ScrollIntoViewOptions) => { scrolled.push(typeof options === "object" ? options : {}); };
  document.body.append(target);
});
afterEach(() => {
  target.remove();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it("brings the target into view, moves keyboard focus to it and marks it until the mark has been seen", () => {
  jumpTo(target, "start");
  vi.advanceTimersToNextFrame();

  expect(scrolled).toEqual([{ block: "start", behavior: "smooth" }]);
  expect(document.activeElement).toBe(target);
  expect(target.hasAttribute("data-jumped")).toBe(true);
  vi.advanceTimersByTime(5000);
  expect(target.hasAttribute("data-jumped")).toBe(false);
});

it("marks the target again when it is jumped to again while marked", () => {
  jumpTo(target, "start");
  vi.advanceTimersToNextFrame();
  vi.advanceTimersByTime(1000);

  jumpTo(target, "start");
  vi.advanceTimersToNextFrame();
  vi.advanceTimersByTime(1000);

  expect(target.hasAttribute("data-jumped")).toBe(true);
});

it("scrolls at once for a person who asks for reduced motion", () => {
  reducedMotion(true);

  jumpTo(target, "center");
  vi.advanceTimersToNextFrame();

  expect(scrolled).toEqual([{ block: "center", behavior: "auto" }]);
  expect(document.activeElement).toBe(target);
});
