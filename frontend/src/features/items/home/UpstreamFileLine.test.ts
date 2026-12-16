// @vitest-environment happy-dom
// Spec: the owner's decision of 16 Dec 20:42 ("Yes pls solve it so that the original file is viewable by the link but
// the dmw functionality under the hood works as expected"): an item that follows a repository file names that file
// and its repository, says that DMW stores it in canonical form, and links to the original at its commit. Fictional data.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeAll, beforeEach, expect, it, vi } from "vitest";
import type { UpstreamPin } from "../../../api/content/ontologyApi";
import i18n from "../../../i18n";
import UpstreamFileLine from "./UpstreamFileLine";

const { pinned } = vi.hoisted(() => ({ pinned: { value: null as UpstreamPin | null } }));
vi.mock("../../../api/content/ontologyApi", () => ({ readUpstreamFile: () => Promise.resolve(pinned.value) }));

beforeAll(async () => {
  await i18n.changeLanguage("en");
});

let container: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  root = createRoot(container);
});
afterEach(() => {
  act(() => { root.unmount(); });
  vi.unstubAllGlobals();
});

const PIN: UpstreamPin = {
  repository: "https://github.com/fictional-team/ontology",
  commit: "0123456789abcdef0123456789abcdef01234567",
  path: "src/core.ttl",
  licence: null,
  modified: false,
  shareable: true,
  permission: null,
  fileLink: "https://github.com/fictional-team/ontology/blob/0123456789abcdef0123456789abcdef01234567/src/core.ttl",
};

async function rendered(itemId = "core"): Promise<void> {
  await act(async () => {
    root.render(createElement(UpstreamFileLine, { projectId: "project", itemId }));
    await Promise.resolve();
  });
}

it("names the original file and its commit, says the text is stored canonically, and links to the original", async () => {
  pinned.value = PIN;

  await rendered();

  expect(container.textContent).toContain("Imported from src/core.ttl of https://github.com/fictional-team/ontology.");
  expect(container.textContent).toContain("canonical form");
  const link = container.querySelector("a");
  expect(link?.textContent).toBe("Open the original file at the imported commit");
  expect(link?.getAttribute("href")).toBe(PIN.fileLink);
});

it("says an item changed in DMW since its import is changed, and shows nothing for an item no pin names", async () => {
  pinned.value = { ...PIN, modified: true, fileLink: null };
  await rendered();
  expect(container.textContent).toContain("and changed in DMW since.");
  expect(container.querySelector("a")).toBeNull();

  pinned.value = null;
  await rendered("own");
  expect(container.textContent).toBe("");
});
