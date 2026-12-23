// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { ItemNameContext, type ItemNameCache } from "../../items";
import InstructionLinks from "./InstructionLinks";

// Spec: PRV-183: a round's document names what its extraction was given, each opening beside it in that version.
vi.mock("../../../shell/workspace", () => ({
  WorkspaceLink: ({ route, placement, children }: { route: string; placement: string; children: ReactNode }) =>
    createElement("a", { href: route, "data-placement": placement }, children),
}));
vi.mock("../../versions", () => ({
  useVersionLabels: () => null,
  labelOf: (_: unknown, reference: string) => (reference === GUIDE ? { version: "1.2.0" } : null),
}));

const GUIDE = "guide@1111111";
const SKILL = "skill@2222222";
const cache: Pick<ItemNameCache, "nameOf"> = {
  nameOf: (reference) => Promise.resolve(reference === GUIDE ? "The guide" : "The skill"),
};

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  root = createRoot(container);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
});

const show = (references: readonly string[]) =>
  act(async () => {
    const page = createElement(InstructionLinks, { projectId: "project", references });
    root.render(createElement(ItemNameContext.Provider, { value: cache as ItemNameCache }, page));
    await Promise.resolve();
  });
const links = () =>
  [...container.querySelectorAll("a")].map((link) => [
    link.textContent,
    decodeURIComponent(link.getAttribute("href") ?? ""),
    link.dataset["placement"],
  ]);

it("names one file with its version, and opens that version beside the document", async () => {
  await show([GUIDE]);
  expect(container.textContent).toBe("Given to the extraction: The guide 1.2.0");
  expect(links()).toEqual([["The guide", `/items/${GUIDE}`, "beside"]]);
});

it("lists several files behind one line that counts them", async () => {
  await show([SKILL, GUIDE]);
  const fold = container.querySelector("button");
  expect([fold?.textContent, links()]).toEqual(["Given to the extraction: 2 files", []]);
  await act(async () => {
    fold?.click();
    await Promise.resolve();
  });
  expect(links().map(([name]) => name)).toEqual(["The skill", "The guide"]);
});

it("says nothing where no file is recorded", async () => {
  await show([]);
  expect(container.textContent).toBe("");
});
