import React from "react";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { ApiClient } from "../../api/client";
import { ThreadBatch } from "../../threads/types";
import ThreadBatchPanel from "./ThreadBatchPanel";

jest.mock("react-i18next", () => {
  const t = (key: string) => key;
  return { useTranslation: () => ({ t }) };
});
jest.mock("./GenerationModelPicker", () => {
  const React = require("react");
  return { __esModule: true, default: ({ onGenerate }: { onGenerate: (selection: { provider: string; model: string }) => void }) =>
    React.createElement("button", { onClick: () => onGenerate({ provider: "test", model: "test" }) }, "mock-start") };
});

function batch(id: string, branch: string): ThreadBatch {
  return { batch_id: id, branch, task: "annotation", created_at: "", total: 1,
    scheduled: 1, finished: 1, items: [{ document_id: id + "-source", thread_id: id + "_000",
      status: "needs_review", draft_item_id: "draft", last_error: null }] };
}

test("late response from a previous branch cannot replace the current batch list", async () => {
  let resolveOld: (value: ThreadBatch[]) => void = () => {};
  const old = new Promise<ThreadBatch[]>(resolve => { resolveOld = resolve; });
  const get = jest.fn((url: string) => url.includes("branch=review") ? old : Promise.resolve([batch("main_batch", "main")]));
  const api = { get, post: jest.fn(), put: jest.fn() } as unknown as ApiClient;
  const view = render(<ThreadBatchPanel api={api} branch="review" ready={false} onOpenThread={jest.fn()} />);
  await act(async () => { screen.getByRole("button", { name: "threads.batchShow" }).click(); });
  view.rerender(<ThreadBatchPanel api={api} branch="main" ready={false} onOpenThread={jest.fn()} />);
  expect(await screen.findByText("main_batch")).toBeTruthy();
  await act(async () => { resolveOld([batch("review_batch", "review")]); });
  expect(get).toHaveBeenCalledWith("/api/thread-batches?branch=main");
  expect(screen.queryByText("review_batch")).toBeNull();
  expect(screen.getByText("main_batch")).toBeTruthy();
});

test("an installed poll interval makes no request while hidden and refreshes when visible", async () => {
  jest.useFakeTimers();
  const original = Object.getOwnPropertyDescriptor(document, "visibilityState");
  let visible = true;
  Object.defineProperty(document, "visibilityState", { configurable: true,
    get: () => visible ? "visible" : "hidden" });
  try {
    const pending = { ...batch("pending_batch", "main"), finished: 0,
      items: [{ ...batch("pending_batch", "main").items[0], status: "queued" as const }] };
    const get = jest.fn().mockResolvedValue([pending]);
    const api = { get, post: jest.fn(), put: jest.fn() } as unknown as ApiClient;
    render(<ThreadBatchPanel api={api} branch="main" ready={false} onOpenThread={jest.fn()} />);
    await act(async () => { screen.getByRole("button", { name: "threads.batchShow" }).click(); });
    expect(screen.getByText("pending_batch")).toBeTruthy();
    const beforeHide = get.mock.calls.length;
    visible = false;
    await act(async () => { jest.advanceTimersByTime(3000); });
    expect(get).toHaveBeenCalledTimes(beforeHide);
    visible = true;
    await act(async () => { document.dispatchEvent(new Event("visibilitychange")); });
    expect(get).toHaveBeenCalledTimes(beforeHide + 1);
  } finally {
    jest.useRealTimers();
    if (original) Object.defineProperty(document, "visibilityState", original);
  }
});

test("late start failure from an old branch does not appear in the new branch", async () => {
  let rejectOld: (reason: Error) => void = () => {};
  const postResult = new Promise<ThreadBatch>((_, reject) => { rejectOld = reject; });
  const api = { get: jest.fn().mockResolvedValue([]), post: jest.fn().mockReturnValue(postResult),
    put: jest.fn() } as unknown as ApiClient;
  const original = Object.getOwnPropertyDescriptor(globalThis, "crypto");
  Object.defineProperty(globalThis, "crypto", { configurable: true, value: { randomUUID: () => "batch-id" } });
  try {
    const view = render(<ThreadBatchPanel api={api} branch="review" ready onOpenThread={jest.fn()} />);
    await act(async () => { screen.getByRole("button", { name: "threads.batchShow" }).click(); });
    fireEvent.change(screen.getByLabelText("threads.batchDocuments"), { target: { value: "source1" } });
    fireEvent.change(screen.getByLabelText("threads.intent"), { target: { value: "Find persons" } });
    fireEvent.click(screen.getByRole("button", { name: "mock-start" }));
    view.rerender(<ThreadBatchPanel api={api} branch="main" ready onOpenThread={jest.fn()} />);
    await act(async () => { rejectOld(new Error("old branch failed")); });
    expect(screen.queryByText("old branch failed")).toBeNull();
    expect(screen.getByRole("button", { name: "mock-start" })).toBeTruthy();
  } finally { if (original) Object.defineProperty(globalThis, "crypto", original); }
});
