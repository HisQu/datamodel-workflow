// @vitest-environment happy-dom
import { act, createElement, type ComponentProps } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { VersionLabel } from "../../api/content/versionDecoders";
import i18n from "../../i18n";
import { withWorkspace } from "../../shell/workspace/workspaceTestFixture";
import ItemVersions from "./ItemVersions";

const { history } = vi.hoisted(() => ({ history: { labels: [] as VersionLabel[] } }));
vi.mock("../../api/content/versionsApi", () => ({
  listItemVersionLabels: () => Promise.resolve(history.labels),
}));

const PROMPT = "fictional-prompt";
const label = (version: string, blob: string, changeLine: string): VersionLabel => ({
  itemId: PROMPT,
  version,
  reference: `${PROMPT}@${blob}`,
  changeLine,
  bump: null,
  reasons: [],
  confirmed: true,
  labelledAt: "2026-11-02T09:00:00Z",
});
const REWORDED = label("1.1.0", "bbb", "Shorter instructions");
const FIRST = label("1.0.0", "aaa", "First prompt");

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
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

/** The rows of the list the part shows once it has read the history. */
async function rowsOf(labels: VersionLabel[], more: Partial<ComponentProps<typeof ItemVersions>> = {}) {
  history.labels = labels;
  const props = { projectId: "fictional-project", itemId: PROMPT, shown: `${PROMPT}@bbb`, ...more };
  await act(async () => {
    root.render(withWorkspace(createElement(MemoryRouter, null, createElement(ItemVersions, props))));
    await Promise.resolve();
  });
  await vi.waitFor(() => {
    expect(container.textContent).not.toContain(i18n.t("common.loading"));
  });
  return [...container.querySelectorAll("li")];
}

// Spec: C-B21 and ADR-0033 D1: an item's page lists its versions by release number, what changed and when, each opening
// its exact version; the reference is never the text.
it("lists an item's versions newest first, each opening its own page", async () => {
  const rows = await rowsOf([REWORDED, FIRST]);
  expect(rows.map((row) => row.querySelector("a")?.textContent)).toEqual(["Version 1.1.0", "Version 1.0.0"]);
  expect(rows.map((row) => row.querySelector("a")?.getAttribute("href"))).toEqual([
    `/items/${PROMPT}@bbb`,
    `/items/${PROMPT}@aaa`,
  ]);
  expect(rows[1]?.textContent).toContain("First prompt · Nov 2, 2026");
  expect(rows.map((row) => row.querySelector('[aria-current="page"]') !== null)).toEqual([true, false]);
  expect(container.textContent).not.toMatch(/aaa|bbb/);
});

// Spec: the same row's answer: with one version there is no earlier one to list; a pinned library's item answers none.
it.each([
  ["one version", [FIRST]],
  ["none, as for a pinned library's item", []],
])("shows nothing for an item with %s", async (_versions, labels) => {
  await rowsOf(labels);
  expect(container.textContent).toBe("");
});

it.each([
  [50, true],
  [49, false],
])("says that older versions are left out where the list stops: %i versions", async (count, said) => {
  const labels = Array.from({ length: count }, (_, index) => label(`1.${String(count - index)}.0`, String(index), ""));
  expect(await rowsOf(labels)).toHaveLength(count);
  expect(container.textContent.includes("Only the newest 50 versions are listed.")).toBe(said);
});

// Spec: AU-5 (an artifact's page shows who or what made each version, with its diff) and ADR-0033 D2: a version from
// before the project's start has no label and stays in the list by its place in it.
it("keeps who made an artifact's version and its diff, with the release number where it has one", async () => {
  const origin = (blob: string) => ({ reference: `${PROMPT}@${blob}`, introducedIn: "fictional@1", madeBy: null });
  const rows = await rowsOf([REWORDED, FIRST], { origins: [origin("bbb"), origin("aaa"), origin("old")] });
  expect(rows.map((row) => row.querySelector("a")?.textContent)).toEqual(["Version 1.1.0", "Version 1.0.0", "v1"]);
  expect(rows.map((row) => row.querySelector("button")?.textContent)).toEqual([
    "Show changes",
    "Show changes",
    undefined,
  ]);
  expect(rows[2]?.textContent).toContain(i18n.t("authoring.artifactPage.noMerge"));
});
