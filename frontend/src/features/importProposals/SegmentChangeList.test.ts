// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import SegmentChangeList from "./SegmentChangeList";
import { getSegmentPage, getTextDiff, type SegmentPage } from "./segmentChangesApi";

vi.mock("./segmentChangesApi", () => ({ getSegmentPage: vi.fn(), getTextDiff: vi.fn() }));
vi.mock("react-i18next", () => ({
  useTranslation: () => ({
    t: (key: string, values?: Record<string, unknown>) =>
      values === undefined ? key : `${key} ${JSON.stringify(values)}`,
  }),
}));

const snapshot = { reference: "fictional@old#subentry.1", start: 10, end: 20, sha256: "sha256:fictional" };
const page: SegmentPage = {
  head: "reviewed-head",
  offset: 0,
  limit: 2,
  nextOffset: 2,
  documentText: { path: "", change: "modified", old: snapshot, new: snapshot },
  counts: { added: 0, modified: 1, removed: 0, unchanged: 2, total: 3 },
  segments: [
    {
      path: "subentry.1",
      change: "modified",
      old: snapshot,
      new: { ...snapshot, reference: "fictional@new#subentry.1" },
    },
    { path: "subentry.2", change: "unchanged", old: snapshot, new: snapshot },
  ],
};
let container: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.clearAllMocks();
  vi.mocked(getSegmentPage).mockResolvedValue(page);
  vi.mocked(getTextDiff).mockResolvedValue({
    prefix: 3,
    suffix: 2,
    removedCharacters: 8,
    addedCharacters: 6,
    removed: "Granted",
    added: "Refused",
    offset: 0,
    limit: 500,
    nextOffset: null,
  });
  container = document.createElement("div");
  root = createRoot(container);
  await act(async () => {
    await Promise.resolve();
    root.render(
      createElement(SegmentChangeList, { target: { id: "proposal", itemId: "document", head: "reviewed-head" } }),
    );
  });
});

afterEach(async () => {
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  vi.unstubAllGlobals();
});

it("shows changed and unchanged segments, loads the exact diff only when opened", async () => {
  expect(container.textContent).toContain("subentry.1");
  expect(container.textContent).toContain("subentry.2");
  expect(container.textContent).toContain("importProposals.changes.unchanged");
  expect(getTextDiff).not.toHaveBeenCalled();
  const details = container.querySelectorAll("details")[1];
  expect(details).toBeDefined();
  await act(async () => {
    await Promise.resolve();
    if (details !== undefined) {
      details.open = true;
      details.dispatchEvent(new Event("toggle"));
    }
  });
  expect(getTextDiff).toHaveBeenCalledWith(
    "proposal",
    "document",
    "reviewed-head",
    "subentry.1",
    0,
    expect.any(AbortSignal),
  );
  expect(container.textContent).toContain("Granted");
  expect(container.textContent).toContain("Refused");
  expect(container.textContent).toContain("fictional@old#subentry.1");
  expect(container.textContent).toContain("sha256:fictional");
});

it("pages segments using the review head and keeps complete counts", async () => {
  vi.mocked(getSegmentPage).mockResolvedValue({
    ...page,
    offset: 2,
    nextOffset: null,
    segments: [{ path: "subentry.2", change: "unchanged", old: snapshot, new: snapshot }],
  });
  const next = [...container.querySelectorAll("button")].find(
    (button) => button.textContent === "importProposals.page.next",
  );
  await act(async () => {
    await Promise.resolve();
    next?.click();
  });
  expect(getSegmentPage).toHaveBeenLastCalledWith("proposal", "document", "reviewed-head", 2, expect.any(AbortSignal));
  expect(container.textContent).toContain('"total":3');
  expect(container.textContent).not.toContain("subentry.1 ·");
});
