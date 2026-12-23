// @vitest-environment happy-dom
// Spec: the owner's words of 16 Dec 19:51 and 19:54 ("where is that? We have the old run open still"; "Just from the
// datamodel page alone how to do that"): the data model page, where an import starts, leads to every import that waits
// for review, by its title, each a link to its review, and says which was sent back. Fictional data.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeAll, beforeEach, expect, it, vi } from "vitest";
import type { ChangeSetSummary } from "../../../api/content/reviewDecoders";
import i18n from "../../../i18n";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import WaitingImports from "./WaitingImports";

const { waiting } = vi.hoisted(() => ({ waiting: { value: [] as unknown[] } }));
vi.mock("../../../api/content/ontologyApi", () => ({ listWaitingImports: () => Promise.resolve(waiting.value) }));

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
  act(() => {
    root.unmount();
  });
  vi.unstubAllGlobals();
});

function changeSet(changeSetId: string, title: string, state: ChangeSetSummary["state"]): Partial<ChangeSetSummary> {
  return { changeSetId, projectId: "project", title, state, openedAt: new Date().toISOString() };
}

async function rendered(): Promise<void> {
  await act(async () => {
    root.render(
      withWorkspace(createElement(MemoryRouter, null, createElement(WaitingImports, { projectId: "project" }))),
    );
    await Promise.resolve();
  });
}

it("links each waiting import to its review by title, and says which was sent back", async () => {
  waiting.value = [
    changeSet("change-a", "Import the monastic module 2.0.0", "open"),
    changeSet("change-b", "Import the monastic module 1.9.0", "sent_back"),
  ];

  await rendered();

  const links = [...container.querySelectorAll("a")];
  expect(links.map((link) => link.textContent)).toEqual([
    "Import the monastic module 2.0.0",
    "Import the monastic module 1.9.0",
  ]);
  expect(links[0]?.getAttribute("href")).toBe("/reviews/change-a");
  expect(container.textContent).toContain("Imports waiting for review.");
  expect(container.textContent).toContain("sent back for revision");
});

it("shows nothing while no import waits", async () => {
  waiting.value = [];

  await rendered();

  expect(container.textContent).toBe("");
});
