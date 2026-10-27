// @vitest-environment happy-dom
import { act, createElement, Fragment } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { searchLibrary, type LibrarySearchItem } from "../../../api/content/searchApi";
import ArtifactResultList from "./ArtifactResultList";
import ArtifactSearchControls from "./ArtifactSearchControls";
import { useArtifactSearch } from "./useArtifactSearch";

vi.mock("../../../api/content/searchApi", async (original) => ({ ...await original(), searchLibrary: vi.fn() }));

const artifact = (name: string, contentType: string): LibrarySearchItem => ({ kind: "artifact", reference: `${name}@${"b".repeat(40)}`, name, contentType, snippet: null });
const ARTIFACTS = [artifact("Abbey glossary", "glossary"), artifact("Reading notes", "markdown"), artifact("Style guide", "markdown")];
let host: HTMLDivElement;
let root: Root;

function Harness() {
  const search = useArtifactSearch("project", true);
  return createElement(Fragment, null,
    createElement(ArtifactSearchControls, { search }),
    search.results.status === "unfiltered"
      ? createElement("p", null, "Today's list")
      : createElement(ArtifactResultList, { results: search.results, onRetry: search.reload, compact: false, hidesProposed: false, renderRow: (item) => createElement("li", { key: item.reference }, item.name) }));
}
const shownNames = () => [...host.querySelectorAll("li")].filter((item) => item.closest("details") === null).map((item) => item.textContent);

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  vi.mocked(searchLibrary).mockImplementation((_, request) => Promise.resolve(
    ARTIFACTS.filter((item) => request.contentTypes.length === 0 || request.contentTypes.includes(item.contentType ?? ""))));
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  await act(async () => { await Promise.resolve(); root.render(createElement(Harness)); });
});
afterEach(async () => { await act(async () => { await Promise.resolve(); root.unmount(); }); host.remove(); vi.clearAllMocks(); });

it("keeps today's list until a type is chosen, then shows only that type", async () => {
  expect(host.textContent).toContain("Today's list");
  const select = host.querySelector("select");
  if (select === null) throw new Error("Missing type filter");
  expect([...select.options].map((option) => option.textContent)).toEqual(["All types", "glossary", "markdown"]);
  await act(async () => {
    select.value = "markdown";
    select.dispatchEvent(new Event("change", { bubbles: true }));
    await Promise.resolve();
  });
  expect(shownNames()).toEqual(["Reading notes", "Style guide"]);
  expect(vi.mocked(searchLibrary).mock.lastCall?.[1]).toMatchObject({ query: "", kinds: ["artifact"], contentTypes: ["markdown"] });
});
