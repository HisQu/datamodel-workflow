// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import i18n from "../../i18n";
import FindInText from "./FindInText";
import { matchStarts } from "./findMatches";
import MarkdownRenderer from "./MarkdownRenderer";

// Spec: issue #350 row 1: whoever reads a long guide finds the passages that say a word, as an editor's find does.
const GUIDE = [
  "# Guide",
  "",
  "The **petitioner** asks. Write `ex:petitioner` for the",
  "petitioner of a grace.",
  "",
  "A grace",
  "",
  "of Sonstwo.",
].join("\n");

/** What the page marks, by the mark's name: the browser's highlight registry, which the test's browser lacks. */
const marks = new Map<string, Set<Range>>();
const markedWords = (name: string) => [...(marks.get(name) ?? [])].map((range) => range.toString());

let container: HTMLDivElement;
let root: Root;
const scrolledBy: number[] = [];
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  vi.stubGlobal("Highlight", Set);
  vi.stubGlobal("CSS", { highlights: marks });
  // The text scrolls in a part 100 px high; each match stands 1,000 px further down than the one before it.
  vi.spyOn(Element.prototype, "scrollBy").mockImplementation((by) => {
    scrolledBy.push((by as ScrollToOptions).top ?? 0);
  });
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockReturnValue(new DOMRect(0, 0, 300, 100));
  vi.spyOn(Range.prototype, "getBoundingClientRect").mockImplementation(function (this: Range) {
    const at = [...(marks.get("app-found") ?? [])].indexOf(this);
    return new DOMRect(0, 1000 * (at + 1), 50, 20);
  });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  container.style.overflowY = "auto";
  document.body.append(container);
  root = createRoot(container);
  act(() => {
    root.render(createElement(FindInText, null, createElement(MarkdownRenderer, { content: GUIDE })));
  });
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  container.remove();
  marks.clear();
  scrolledBy.length = 0;
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const field = () => {
  const input = container.querySelector<HTMLInputElement>("input[type=search]");
  if (input === null) throw new Error("no find field");
  return input;
};
const type = (query: string) => {
  act(() => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(field(), query);
    field().dispatchEvent(new Event("input", { bubbles: true }));
  });
};
const press = (key: string, shiftKey = false) => {
  act(() => {
    field().dispatchEvent(new KeyboardEvent("keydown", { key, shiftKey, bubbles: true, cancelable: true }));
  });
};
const says = () => container.querySelector("[role=status]")?.textContent;

describe("finding words in a rendered text", () => {
  it("marks every match, whatever its case and markup, and scrolls to the first", () => {
    type("PETITIONER");
    expect(says()).toBe("1 of 3");
    expect(markedWords("app-found")).toEqual(["petitioner", "petitioner", "petitioner"]);
    expect(markedWords("app-found-current")).toEqual(["petitioner"]);
  });

  // Two matches may stand far apart in one paragraph, so the match is brought into view, not its paragraph.
  it("brings each match itself to the middle of the part that scrolls", () => {
    type("petitioner");
    press("Enter");
    expect(scrolledBy).toEqual([1000 + 10 - 50, 2000 + 10 - 50]);
  });

  it("finds words that run across markup and a line break, and none that run over a paragraph", () => {
    type("ex:petitioner for the petitioner");
    expect(says()).toBe("1 of 1");
    expect(markedWords("app-found")).toEqual(["ex:petitioner for the\npetitioner"]);
    type("grace of");
    expect(says()).toBe("No match");
    expect(markedWords("app-found")).toEqual([]);
  });

  it("goes on with Enter and back with Shift+Enter, round the ends", () => {
    type("petitioner");
    const seen = [says()];
    for (const back of [false, false, false, true]) {
      press("Enter", back);
      seen.push(says());
    }
    expect(seen).toEqual(["1 of 3", "2 of 3", "3 of 3", "1 of 3", "3 of 3"]);
    expect(markedWords("app-found-current")).toEqual(["petitioner"]);
  });

  it("clears the marks on Escape and when the text goes", () => {
    type("grace");
    press("Escape");
    expect([field().value, says(), markedWords("app-found")]).toEqual(["", "", []]);
    type("grace");
    act(() => {
      root.render(null);
    });
    expect([markedWords("app-found"), markedWords("app-found-current")]).toEqual([[], []]);
  });
});

describe("the places of a match", () => {
  it.each([
    ["a blank query finds nothing", "a b", "  ", []],
    ["matches do not overlap", "aaaa", "aa", [0, 2]],
    ["a letter that grows in lower case keeps the places after it", "İ rule", "RULE", [2]],
  ] as const)("%s", (_, text, query, starts) => {
    expect(matchStarts(text, query)).toEqual(starts);
  });
});
