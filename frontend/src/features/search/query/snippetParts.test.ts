// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { describe, expect, it } from "vitest";
import HighlightedSnippet from "./HighlightedSnippet";
import { snippetParts } from "./snippetParts";

const matches = (snippet: string) => snippetParts(snippet).filter((part) => part.match).map((part) => part.text);
const text = (snippet: string) => snippetParts(snippet).map((part) => part.text).join("");

describe("search snippets", () => {
  it("marks each bracketed match and keeps the text around it", () => {
    expect(snippetParts("the [charter] of [Fictional Abbey] was sealed")).toEqual([
      { text: "the ", match: false },
      { text: "charter", match: true },
      { text: " of ", match: false },
      { text: "Fictional Abbey", match: true },
      { text: " was sealed", match: false },
    ]);
  });

  it("keeps unbalanced and empty brackets as text, losing nothing", () => {
    for (const snippet of ["an open [bracket", "a closing] bracket", "[] empty", "[a [nested] mark", "]x[", "[[", "plain"]) {
      expect(text(snippet).length + matches(snippet).length * 2).toBe(snippet.length);
    }
    expect(matches("an open [bracket")).toEqual([]);
    expect(matches("[a [nested] mark")).toEqual(["nested"]);
    expect(matches("a closing] [letter]")).toEqual(["letter"]);
    expect(text("[] empty")).toBe("[] empty");
  });

  it("renders markup in the text as text, with matches highlighted", async () => {
    const host = document.createElement("div");
    const root = createRoot(host);
    Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
    await act(async () => { await Promise.resolve(); root.render(createElement(HighlightedSnippet, { snippet: "<b>bold</b> [<i>letter</i>]" })); });
    expect(host.querySelector("b")).toBeNull();
    expect(host.querySelector("i")).toBeNull();
    expect([...host.querySelectorAll("mark")].map((mark) => mark.textContent)).toEqual(["<i>letter</i>"]);
    expect(host.textContent).toBe("<b>bold</b> <i>letter</i>");
    await act(async () => { await Promise.resolve(); root.unmount(); });
  });
});
