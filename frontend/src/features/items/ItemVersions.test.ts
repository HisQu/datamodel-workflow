// @vitest-environment happy-dom
import { act, createElement, type ReactElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { VersionLabel } from "../../api/content/versionDecoders";
import i18n from "../../i18n";
import { withWorkspace } from "../../shell/workspace/workspaceTestFixture";
import ArtifactDetails from "./artifact/ArtifactDetails";
import ItemVersions from "./ItemVersions";

const { server } = vi.hoisted(() => ({
  server: { history: [] as VersionLabel[], labels: [] as VersionLabel[], versions: [] as string[], fails: false },
}));
vi.mock("../../api/content/versionsApi", () => ({
  listItemVersionLabels: () =>
    server.fails ? Promise.reject(new Error("The labels can't be read.")) : Promise.resolve(server.history),
  // As the route does: at most 100 references a request, each answered, `null` without a label.
  getVersionLabels: (_project: string, { itemVersions }: { itemVersions: readonly string[] }) =>
    server.fails || itemVersions.length > 100
      ? Promise.reject(new Error("The labels can't be read."))
      : Promise.resolve(
          itemVersions.map((reference) => ({
            reference,
            label: server.labels.find((label) => label.reference === reference) ?? null,
          })),
        ),
}));
vi.mock("../../api/content/authoring/itemUsageApi", () => ({
  readItemUsage: () =>
    Promise.resolve({
      modelVersion: "fictional@1",
      reference: server.versions[0],
      versions: server.versions.map((reference) => ({ reference, introducedIn: "fictional@1", madeBy: null })),
      readBy: [],
    }),
}));
vi.mock("../../api/content/authoring/processAuthoringApi", () => ({
  listProjectItems: () => Promise.resolve({ items: [] }),
  readAuthoredItem: () =>
    Promise.resolve({
      madeBy: null,
      content: {
        kind: "artifact",
        definition: { content: "Fictional.", media_type: "text/markdown", schema: "markdown", derived_from: [] },
      },
    }),
}));

/** One release of the fictional item `item`; its blob is its content. */
const release = (item: string, version: string, blob: string, changeLine = ""): VersionLabel => ({
  itemId: item,
  version,
  reference: `${item}@${blob}`,
  changeLine,
  bump: null,
  reasons: [],
  confirmed: true,
  labelledAt: "2026-11-02T09:00:00Z",
});
const REWORDED = release("prompt", "1.1.0", "bbb", "Shorter instructions");
const FIRST = release("prompt", "1.0.0", "aaa", "First prompt");

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  Object.assign(server, { history: [], labels: [], versions: [], fails: false });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
});

async function render(page: ReactElement) {
  await act(async () => {
    root.render(withWorkspace(createElement(MemoryRouter, null, page)));
    await new Promise((settled) => setTimeout(settled, 0));
  });
}
const listed = () => [...container.querySelectorAll("ol > li")];
const names = () => listed().map((row) => row.querySelector("a")?.textContent);
const marked = () => listed().map((row) => row.querySelector('[aria-current="page"]') !== null);

async function openItem(
  history: VersionLabel[],
  shown: string,
  first = history.findLast((label) => label.reference === shown),
) {
  server.history = history;
  // The exact version's own label: the first release that content got (`by_blob`).
  server.labels = first === undefined ? [] : [first];
  await render(createElement(ItemVersions, { projectId: "fictional-project", itemId: "prompt", shown }));
}

// Spec: C-B21 and ADR-0033 D1: an item's page lists its versions by release number, what changed and when, each opening
// its exact version; the reference is never the text.
it("lists an item's versions newest first, each opening its own page", async () => {
  await openItem([REWORDED, FIRST], REWORDED.reference);
  expect(names()).toEqual(["Version 1.1.0", "Version 1.0.0"]);
  expect(listed().map((row) => row.querySelector("a")?.getAttribute("href"))).toEqual([
    "/items/prompt@bbb",
    "/items/prompt@aaa",
  ]);
  expect(listed()[1]?.textContent).toContain("First prompt · Nov 2, 2026");
  expect(marked()).toEqual([true, false]);
  expect(container.textContent).not.toMatch(/aaa|bbb/);
});

// Spec: the same row: nothing earlier to list, nothing shown; a pinned library's item answers no versions. A draft's
// page has an earlier version as soon as one is merged.
it.each([
  ["the only version", [FIRST], FIRST.reference, 0],
  ["a pinned library's item", [], "prompt@library", 0],
  ["a draft of an item with one merged version", [FIRST], "prompt@draft", 1],
])("on the page of %s", async (_page, history, shown, rows) => {
  await openItem(history, shown);
  expect(listed()).toHaveLength(rows);
  expect(container.textContent === "").toBe(rows === 0);
});

// Spec: ADR-0033 D1 (a label names exactly one version, and a version keeps the one it got first): content an item
// returned to has two releases in its history, and the page shows one of them, the one its header names.
it("marks one release of content the item returned to", async () => {
  await openItem([release("prompt", "2.0.0", "aaa", "Back to the first"), REWORDED, FIRST], FIRST.reference);
  expect(names()).toEqual(["Version 2.0.0", "Version 1.1.0", "Version 1.0.0"]);
  expect(marked()).toEqual([false, false, true]);
});

it("marks no release where the one its header names is older than the list goes", async () => {
  const later = Array.from({ length: 49 }, (_, at) => release("returned", `1.${String(49 - at)}.0`, String(at)));
  const history = [release("returned", "1.50.0", "first"), ...later];
  await openItem(history, "returned@first", release("returned", "1.0.0", "first"));
  expect(names()[0]).toBe("Version 1.50.0");
  expect(marked()).not.toContain(true);
});

it.each([
  [50, true],
  [49, false],
])("says that older versions are left out where the list stops: %i versions", async (count, said) => {
  const history = Array.from({ length: count }, (_, at) => release("prompt", `1.${String(count - at)}.0`, String(at)));
  await openItem(history, "prompt@0");
  expect(listed()).toHaveLength(count);
  expect(container.textContent.includes("Only the newest 50 versions are listed.")).toBe(said);
});

async function openArtifact(item: string, blobs: readonly string[], labels: VersionLabel[]) {
  server.versions = blobs.map((blob) => `${item}@${blob}`);
  server.labels = labels;
  const reference = server.versions[0] ?? "";
  await render(createElement(ArtifactDetails, { projectId: "fictional-project", itemId: item, reference }));
}

// Spec: AU-5 (an artifact's page shows its versions, who or what made each, with its diff) and ADR-0033 D1 and D2: by
// release number where a version has one; one from before the project's start has none and stays, by its place.
it("lists an artifact's versions with who made each, its diff and its release number", async () => {
  await openArtifact(
    "guide",
    ["bbb", "aaa", "old"],
    [release("guide", "1.1.0", "bbb"), release("guide", "1.0.0", "aaa")],
  );
  expect(names()).toEqual(["Version 1.1.0", "Version 1.0.0", "v1"]);
  expect(listed().map((row) => row.querySelector("button")?.textContent)).toEqual([
    "Show changes",
    "Show changes",
    undefined,
  ]);
  expect(listed()[2]?.textContent).toContain(i18n.t("authoring.artifactPage.noMerge"));
  // Without sources the page says so, and nothing about who made it (P-13).
  expect(container.textContent).toContain("No sources recorded");
  expect(container.textContent).not.toContain("by hand");
});

it("names every release of a long artifact history, past what one request takes", async () => {
  const blobs = Array.from({ length: 101 }, (_, at) => String(at));
  const labels = blobs.map((blob, at) => release("long", `1.${String(100 - at)}.0`, blob));
  await openArtifact("long", blobs, labels);
  expect(names()).toHaveLength(101);
  expect(names().at(-1)).toBe("Version 1.0.0");
});

it("keeps an artifact's versions and their makers when their release numbers can't be read", async () => {
  server.fails = true;
  await openArtifact("unread", ["bbb", "aaa"], []);
  expect(names()).toEqual(["v2", "v1"]);
  expect(listed()[0]?.textContent).toContain(i18n.t("authoring.artifactPage.noMerge"));
});
