// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { ItemHolder, ItemVersion } from "../../../api/content/itemsApi";
import type { JsonObject } from "../../../api/http/jsonDecoding";
import { appPaths } from "../../../shared/routing/appPaths";
import { ItemOriginLine } from "./ItemOrigin";

vi.mock("react-i18next", () => ({
  useTranslation: () => ({
    t: (key: string, values?: Record<string, unknown>) =>
      values === undefined ? key : `${key} ${JSON.stringify(values)}`,
  }),
}));
/** The projects the person's list shows: the one open here. A library they are no member of is not listed. */
const LISTED = vi.hoisted((): Readonly<Record<string, string>> => ({ "fictional-project": "Fictional Charters" }));
vi.mock("../../../projects/projectContext", () => ({ useProjectName: (projectId: string) => LISTED[projectId] }));
vi.mock("../../versions", () => ({
  useVersionLabels: () => ({ status: "loaded", value: new Map() }),
  labelOf: () => ({ version: "1.2.0", changeLine: "" }),
}));
vi.mock("../ItemReferenceName", () => ({
  default: ({ reference, showVersion = true }: { reference: string; showVersion?: boolean }) =>
    createElement("a", { "data-item": reference, "data-short-version": String(showVersion) }),
}));
vi.mock("../../../shell/workspace", () => ({
  WorkspaceLink: ({ route, children }: { route: string; children: ReactNode }) =>
    createElement("a", { "data-route": route }, children),
}));

let container: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  root = createRoot(container);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  vi.unstubAllGlobals();
});

/** The origin line of a Workflow version, held as `home` says, shown in "Fictional Charters". */
function origin(home: ItemHolder, definition: JsonObject = { kind: "workflow" }): string {
  const item: ItemVersion = {
    reference: "extract@7",
    itemId: "extract",
    kind: "workflow",
    name: "Extract",
    text: "",
    textIsTurtle: false,
    definition,
    markdown: null,
    home,
  };
  act(() => {
    root.render(createElement(ItemOriginLine, { projectId: "fictional-project", item }));
  });
  return container.querySelector("[data-item-origin]")?.textContent ?? "";
}

// Spec: Johannes, 1 Dec 08:41 ("I can't grasp from this view which projet this schema belongs to"), F63: an item's own page
// says where it lives, from the server's read of the item, in the words and mark the lists use, and which version it is.
it("names the project for the project's own schema, with its version", () => {
  const shown = origin({ projectId: "fictional-project", projectName: "Fictional Charters", basis: false });
  expect(shown).toContain("workflows.list.groups.project");
  expect(shown).toContain("Fictional Charters");
  expect(shown).toContain('authoring.item.version {"version":"1.2.0"}');
});

it("says a schema of the DMW basis comes from the DMW basis, not from the project", () => {
  const shown = origin({ projectId: "fictional-dmw", projectName: "DMW", basis: true });
  expect(shown).toContain("workflows.list.groups.basis");
  expect(shown).not.toContain("workflows.list.groups.project");
});

it("names a pinned library by the server's name, though the person's projects list lacks it", () => {
  const shown = origin({ projectId: "fictional-library", projectName: "Fictional Glossary", basis: false });
  expect(shown).toContain('workflows.edit.picker.library {"name":"Fictional Glossary"}');
  expect(shown).not.toContain("workflows.list.groups.project");
});

// Spec: P-16: a derived schema links each source: an exact Workflow version, and the Run entry it was saved from.
it("links what a derived schema was derived from, a version and a Run entry", () => {
  origin(
    { projectId: "fictional-project", projectName: "Fictional Charters", basis: false },
    { kind: "workflow", derived_from: ["source@3", "fictional-run#7"] },
  );
  expect(container.querySelector("[data-item]")?.getAttribute("data-item")).toBe("source@3");
  // The source is named with its label, never its short reference (ADR-0033 D1, the image review of 1 Dec).
  expect(container.querySelector("[data-item]")?.getAttribute("data-short-version")).toBe("false");
  expect(container.querySelector("[data-item]")?.parentElement?.textContent).toContain("1.2.0");
  expect(container.querySelector("[data-route]")?.getAttribute("data-route")).toBe(appPaths.thread("fictional-run", 7));
  // A Workflow saved from a Run stores its one source as text.
  origin(
    { projectId: "fictional-project", projectName: "Fictional Charters", basis: false },
    { kind: "workflow", derived_from: "fictional-run#7" },
  );
  expect(container.querySelector("[data-route]")?.textContent).toBe('authoring.artifactPage.threadEntry {"entry":7}');
});
