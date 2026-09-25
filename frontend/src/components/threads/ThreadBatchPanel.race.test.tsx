import React from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ApiClient } from "../../api/client";
import { ThreadBatch } from "../../threads/types";
import ThreadBatchPanel from "./ThreadBatchPanel";

jest.mock("react-i18next", () => {
  const t = (key: string) => key;
  return { useTranslation: () => ({ t }) };
});
jest.mock("./GenerationModelPicker", () => {
  const React = require("react");
  return { __esModule: true, default: ({ onGenerate, busy, disabled }: {
    onGenerate: (selection: { provider: string; model: string; connection_id: string }) => void;
    busy: boolean; disabled: boolean }) => React.createElement("button", {
      disabled: busy || disabled, onClick: () => onGenerate({ provider: "openai", model: "same",
        connection_id: "personal-a" }),
    }, "mock-start") };
});

function batch(id: string, branch: string): ThreadBatch {
  return { batch_id: id, branch, task: "annotation", created_at: "", total: 1,
    finished: 1,
    items: [{ document_id: id + "-source", thread_id: id + "_000",
      status: "needs_review", draft_item_id: "draft", last_error: null }] };
}

test("ordinary threads view leaves batch controls closed until requested", async () => {
  const api = { get: jest.fn().mockResolvedValue([]), post: jest.fn(), put: jest.fn() } as unknown as ApiClient;
  const onExpandedChange = jest.fn();
  render(<ThreadBatchPanel api={api} branch="main" ready onOpenThread={jest.fn()}
    expanded={false} onExpandedChange={onExpandedChange} />);
  expect(screen.queryByLabelText("threads.batchDocuments")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "threads.batchShow" }));
  expect(onExpandedChange).toHaveBeenCalledWith(true);
  await waitFor(() => expect(api.get).toHaveBeenCalledWith("/api/thread-batches?branch=main"));
});

test("starts a durable annotation batch and reopens its result after remount", async () => {
  const created = batch("batch_fixed", "main");
  let stored: ThreadBatch[] = [];
  const get = jest.fn().mockImplementation(async () => stored);
  const post = jest.fn().mockImplementation(async () => { stored = [created]; return created; });
  const onOpenThread = jest.fn();
  const api = { get, post, put: jest.fn() } as unknown as ApiClient;
  const original = Object.getOwnPropertyDescriptor(globalThis, "crypto");
  Object.defineProperty(globalThis, "crypto", { configurable: true,
    value: { randomUUID: () => "fixed" } });
  try {
    const view = render(<ThreadBatchPanel api={api} branch="main" ready onOpenThread={onOpenThread} expanded={true} onExpandedChange={jest.fn()} />);
    expect(screen.getByLabelText("threads.batchDocuments")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("threads.batchDocuments"), { target: { value: "source1" } });
    fireEvent.change(screen.getByLabelText("threads.intent"), { target: { value: "Find people" } });
    fireEvent.click(screen.getByRole("button", { name: "mock-start" }));
    await waitFor(() => expect(post).toHaveBeenCalledWith("/api/thread-batches", expect.objectContaining({
      batch_id: "batch_fixed", task: "annotation", document_ids: ["source1"], intent: "Find people",
      selection: { provider: "openai", model: "same", connection_id: "personal-a" },
    })));
    expect(await screen.findByText("batch_fixed")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "batch_fixed-source" }));
    expect(onOpenThread).toHaveBeenCalledWith("batch_fixed_000");
    view.unmount();
    render(<ThreadBatchPanel api={api} branch="main" ready onOpenThread={onOpenThread} expanded={true} onExpandedChange={jest.fn()} />);
    expect(await screen.findByText("batch_fixed")).toBeTruthy();
    expect(get).toHaveBeenCalledWith("/api/thread-batches?branch=main");
  } finally { if (original) Object.defineProperty(globalThis, "crypto", original); }
});

test("starts extraction only with the exact saved draft candidate and reopens its draft results", async () => {
  const modelDraft = { model_thread_id: "model-1", draft_item_id: "draft-2", draft_revision: 3 };
  const source = { documentIds: ["RG-1", "RG-2"], intent: "Extract source evidence", modelDraft };
  const result: ThreadBatch = { ...batch("batch_extraction", "main"), task: "extraction",
    authority: "draft", release_authorized: false, model_draft: modelDraft,
    candidate_sha256: "a".repeat(64) };
  const get = jest.fn(async (url: string) => url.startsWith("/api/threads/extraction-candidate?") ? {
    ready: true, authority: "draft", release_authorized: false, model_draft: modelDraft,
    candidate_sha256: "a".repeat(64), snapshot_sha256: "b".repeat(64), prompt_sha256: "c".repeat(64),
    document_scope: "document", has_shapes: true, cq_count: 1,
  } : [result]);
  const post = jest.fn(async () => result);
  const onOpenThread = jest.fn();
  const api = { get, post, put: jest.fn() } as unknown as ApiClient;
  const view = render(<ThreadBatchPanel api={api} branch="main" ready={false} savedExtractionReady
    extractionSource={source} onOpenThread={onOpenThread} expanded onExpandedChange={jest.fn()} />);
  expect((screen.getByLabelText("threads.batchDocuments") as HTMLTextAreaElement).value).toBe("RG-1\nRG-2");
  await waitFor(() => expect(screen.getByRole("button", { name: "mock-start" })).toBeTruthy());
  fireEvent.click(screen.getByRole("button", { name: "mock-start" }));
  await waitFor(() => expect(post).toHaveBeenCalledWith("/api/thread-batches", expect.objectContaining({
    task: "extraction", document_ids: ["RG-1", "RG-2"], intent: "Extract source evidence",
    model_draft: modelDraft, candidate_sha256: "a".repeat(64),
  })));
  view.rerender(<ThreadBatchPanel api={api} branch="main" ready={false} onOpenThread={onOpenThread}
    expanded onExpandedChange={jest.fn()} />);
  expect(await screen.findByText(/threads\.draftBatchReview/)).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "batch_extraction-source" }));
  expect(onOpenThread).toHaveBeenCalledWith("batch_extraction_000");
});

test("does not offer extraction when the saved draft candidate differs", async () => {
  const modelDraft = { model_thread_id: "model-1", draft_item_id: "draft-2", draft_revision: 3 };
  const api = { get: jest.fn(async (url: string) => url.startsWith("/api/threads/extraction-candidate?") ? {
    ready: true, candidate_sha256: "a".repeat(64), model_draft: { ...modelDraft, draft_revision: 4 },
  } : []), post: jest.fn(), put: jest.fn() } as unknown as ApiClient;
  render(<ThreadBatchPanel api={api} branch="main" ready savedExtractionReady
    extractionSource={{ documentIds: ["RG-1"], intent: "Extract", modelDraft }}
    onOpenThread={jest.fn()} expanded onExpandedChange={jest.fn()} />);
  expect(await screen.findByRole("alert")).toBeTruthy();
  expect(screen.queryByRole("button", { name: "mock-start" })).toBeNull();
  expect(api.post).not.toHaveBeenCalled();
});

test("a failed start keeps its idempotency key for retry", async () => {
  const post = jest.fn().mockRejectedValueOnce(new Error("temporary failure"))
    .mockResolvedValue(batch("batch_fixed", "review"));
  const api = { get: jest.fn().mockResolvedValue([]), post, put: jest.fn() } as unknown as ApiClient;
  const original = Object.getOwnPropertyDescriptor(globalThis, "crypto");
  Object.defineProperty(globalThis, "crypto", { configurable: true,
    value: { randomUUID: jest.fn().mockReturnValue("fixed") } });
  try {
    render(<ThreadBatchPanel api={api} branch="review" ready onOpenThread={jest.fn()} expanded={true} onExpandedChange={jest.fn()} />);
    fireEvent.change(screen.getByLabelText("threads.batchDocuments"), { target: { value: "source1" } });
    fireEvent.change(screen.getByLabelText("threads.intent"), { target: { value: "Find people" } });
    fireEvent.click(screen.getByRole("button", { name: "mock-start" }));
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
    await waitFor(() => expect((screen.getByRole("button", { name: "mock-start" }) as HTMLButtonElement).disabled).toBe(false));
    fireEvent.click(screen.getByRole("button", { name: "mock-start" }));
    await waitFor(() => expect(post).toHaveBeenCalledTimes(2));
    expect(post.mock.calls.map(([, body]) => body.batch_id)).toEqual(["batch_fixed", "batch_fixed"]);
  } finally { if (original) Object.defineProperty(globalThis, "crypto", original); }
});

test("late response from a previous branch cannot replace the current batch list", async () => {
  let resolveOld: (value: ThreadBatch[]) => void = () => {};
  const old = new Promise<ThreadBatch[]>(resolve => { resolveOld = resolve; });
  const get = jest.fn((url: string) => url.includes("branch=review") ? old : Promise.resolve([batch("main_batch", "main")]));
  const api = { get, post: jest.fn(), put: jest.fn() } as unknown as ApiClient;
  const view = render(<ThreadBatchPanel api={api} branch="review" ready={false} onOpenThread={jest.fn()} expanded={true} onExpandedChange={jest.fn()} />);
  view.rerender(<ThreadBatchPanel api={api} branch="main" ready={false} onOpenThread={jest.fn()} expanded={true} onExpandedChange={jest.fn()} />);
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
    render(<ThreadBatchPanel api={api} branch="main" ready={false} onOpenThread={jest.fn()} expanded={true} onExpandedChange={jest.fn()} />);
    await act(async () => { await Promise.resolve(); });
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
    const view = render(<ThreadBatchPanel api={api} branch="review" ready onOpenThread={jest.fn()} expanded={true} onExpandedChange={jest.fn()} />);
    fireEvent.change(screen.getByLabelText("threads.batchDocuments"), { target: { value: "source1" } });
    fireEvent.change(screen.getByLabelText("threads.intent"), { target: { value: "Find persons" } });
    fireEvent.click(screen.getByRole("button", { name: "mock-start" }));
    view.rerender(<ThreadBatchPanel api={api} branch="main" ready onOpenThread={jest.fn()} expanded={true} onExpandedChange={jest.fn()} />);
    await act(async () => { rejectOld(new Error("old branch failed")); });
    expect(screen.queryByText("old branch failed")).toBeNull();
    expect(screen.getByRole("button", { name: "mock-start" })).toBeTruthy();
  } finally { if (original) Object.defineProperty(globalThis, "crypto", original); }
});

test("switching owners discards a pending batch ID and old-owner results", async () => {
  let rejectOld: (reason: Error) => void = () => {};
  const oldRequest = new Promise<ThreadBatch>((_, reject) => { rejectOld = reject; });
  const post = jest.fn().mockReturnValueOnce(oldRequest).mockResolvedValue(batch("batch_second", "main"));
  const api = { get: jest.fn().mockResolvedValue([]), post, put: jest.fn() } as unknown as ApiClient;
  const original = Object.getOwnPropertyDescriptor(globalThis, "crypto");
  const uuid = jest.fn().mockReturnValueOnce("first").mockReturnValueOnce("second");
  Object.defineProperty(globalThis, "crypto", { configurable: true, value: { randomUUID: uuid } });
  const panel = (ownerId: string) => <ThreadBatchPanel key={`${ownerId}:main`} api={api} ownerId={ownerId}
    branch="main" ready onOpenThread={jest.fn()} expanded={true} onExpandedChange={jest.fn()} />;
  try {
    const view = render(panel("alice"));
    fireEvent.change(screen.getByLabelText("threads.batchDocuments"), { target: { value: "source1" } });
    fireEvent.change(screen.getByLabelText("threads.intent"), { target: { value: "Find people" } });
    fireEvent.click(screen.getByRole("button", { name: "mock-start" }));
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
    view.rerender(panel("bob"));
    expect((screen.getByLabelText("threads.batchDocuments") as HTMLTextAreaElement).value).toBe("");
    fireEvent.change(screen.getByLabelText("threads.batchDocuments"), { target: { value: "source1" } });
    fireEvent.change(screen.getByLabelText("threads.intent"), { target: { value: "Find people" } });
    fireEvent.click(screen.getByRole("button", { name: "mock-start" }));
    await waitFor(() => expect(post).toHaveBeenCalledTimes(2));
    expect(post.mock.calls.map(([, body]) => body.batch_id)).toEqual(["batch_first", "batch_second"]);
    await act(async () => { rejectOld(new Error("alice-only failure")); });
    expect(screen.queryByText("alice-only failure")).toBeNull();
  } finally { if (original) Object.defineProperty(globalThis, "crypto", original); }
});
