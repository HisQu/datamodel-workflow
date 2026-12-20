// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it } from "vitest";
import i18n from "../../../i18n";
import SearchSyntaxHelp, { type KeyHelp } from "./SearchSyntaxHelp";

let host: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  host.remove();
});

/** The help's section headings, as the mark's description reads them. */
async function sectionsOf(keyHelp: KeyHelp): Promise<string[]> {
  await act(async () => {
    root.render(createElement(SearchSyntaxHelp, { fuzzy: "available", keyHelp }));
    await Promise.resolve();
  });
  return [...host.querySelectorAll(".sr-only > span.font-semibold")].map((heading) => heading.textContent);
}

// Spec: Johannes, 16 Nov: the help follows v1's "How search works" (query, where it searches, result
// order, results) plus what v2 added, and says only what the search does. The search of documents
// reads the commands (`content/search/commands.py`); the library's search reads the query alone
// (`process_discovery.py`), so its help names no keys, commands or document results.
it("explains a search of documents in v1's sections and a library search by its query alone", async () => {
  expect(await sectionsOf("opensAddress")).toEqual([
    "How to search",
    "Query",
    "Commands",
    "Where it searches",
    "Order",
    "Results",
  ]);
  expect(host.textContent).toContain("@version");
  expect(await sectionsOf("none")).toEqual(["How to search", "Query"]);
  expect(host.textContent).not.toContain("key");
});
