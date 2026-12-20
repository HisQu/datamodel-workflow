import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { expect, it, vi } from "vitest";
import { DEFAULT_USER_PREFERENCES, type ReadingWidth } from "../../../api/userPreferencesApi";
import { useReadingWidth } from "./readingWidth";

const chosen: { width: ReadingWidth } = { width: "standard" };
vi.mock("./userPreferences", () => ({
  useUserPreferences: () => ({ preferences: { ...DEFAULT_USER_PREFERENCES, readingWidth: chosen.width } }),
}));

function widthOf(width: ReadingWidth, pageOwn: string): string {
  chosen.width = width;
  const Page = () => createElement("div", { className: useReadingWidth(pageOwn) });
  return renderToStaticMarkup(createElement(Page));
}

// Spec: Johannes, 18 Dec 15:54: "the viewports width default is still a personal preference to be chosen"; #262: the
// Run page's fixed width leaves much empty space. Until a person chooses, each page keeps the width it had.
it.each(["max-w-4xl", "max-w-5xl"])(
  "a page keeps its own width (%s) until the person chooses a wider one",
  (pageOwn) => {
    expect(widthOf("standard", pageOwn)).toBe(`<div class="${pageOwn}"></div>`);
    expect(widthOf("wide", pageOwn)).not.toContain(pageOwn);
    expect(widthOf("full", pageOwn)).toBe('<div class="max-w-none"></div>');
  },
);
