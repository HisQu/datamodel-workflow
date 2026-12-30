// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { batchLine, batchListing, heldListingReads } from "../../../api/threads/batchListingFixture";
import "../../../i18n";
import { inNewWindow } from "../../../projects/projectContextFixture";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { BatchList } from "../../batches";
import { startBatch } from "./startCommands";

/** Spec: `docs/components/workflows.md`, As built: batch runs: a start is followed by one read of the list. */
const writes = vi.hoisted((): ((answer: Promise<unknown>) => void)[] => []);
vi.mock("../../../api/threads/batchesApi", async (original) => ({
  ...(await original<object>()),
  planBatch: () => Promise.resolve({ batchId: "charters", state: "planned" }),
  controlBatch: () => new Promise((resolve) => writes.push(resolve)),
}));
afterEach(() => {
  vi.unstubAllGlobals();
});

it.each([
  ["succeeds", () => Promise.resolve(), "charters"],
  ["is refused after its plan, which left the batch planned", () => Promise.reject(new Error("refused")), "refused"],
])("reads the list again once, after the start's answer, when it %s", async (_, answer, outcome) => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const reads = heldListingReads();
  const host = document.createElement("div");
  const root = createRoot(host);
  const lists = (["runs", "documents"] as const).map((place) =>
    createElement(BatchList, { key: place, projectId: "chronicle", place, currentUserId: "ada", nameOf: String }),
  );
  act(() => {
    root.render(inNewWindow(withWorkspace(createElement(MemoryRouter, null, lists))));
  });
  await reads[0]?.answer(batchListing([]));
  const routes = { connectorId: "fictional-pc", route: {}, stepRoutes: {} };
  const started = startBatch({ projectId: "chronicle", requestKey: "key", routes } as never).catch(() => "refused");
  await vi.waitFor(() => {
    expect(writes).toHaveLength(1);
  });
  expect(reads).toHaveLength(1);
  writes.pop()?.(answer());
  expect(await started).toBe(outcome);
  expect(reads).toHaveLength(2);
  await reads[1]?.answer(batchListing([batchLine("charters", { state: "planned" })]));
  const titles = [...host.querySelectorAll("button")].map(({ textContent }) => textContent);
  expect(titles).toEqual(["Batches (1)", "Batches (1)"]);
  act(() => {
    root.unmount();
  });
});
