import React from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ApiClient } from "../../api/client";
import { ThreadBatch } from "../../threads/types";
import ThreadBatchPanel from "./ThreadBatchPanel";

jest.mock("../source/SourcePicker", () => ({ __esModule: true, default: ({ onSelect }: {
  onSelect: (record: { document_id: string }) => void;
}) => <button onClick={() => onSelect({ document_id: "RG-2" })}>pick RG-2</button> }));
jest.mock("./RecipeControl", () => ({ __esModule: true, default: ({ onChoiceChange }: {
  onChoiceChange: (choice: { owner_id: string; set_id: string; commit_sha: string }) => void;
}) => <button onClick={() => onChoiceChange({ owner_id: "alice", set_id: "cohort-recipe",
  commit_sha: "c".repeat(40) })}>select saved recipe</button> }));

jest.mock("react-i18next", () => {
  const t = (key: string) => key;
  return { useTranslation: () => ({ t }) };
});
jest.mock("./GenerationModelPicker", () => {
  const React = require("react");
  return { __esModule: true, default: ({ onGenerate, onPreview, busy, disabled, previewDisabled }: {
    onGenerate: (selection: { provider: string; model: string; connection_id: string }) => void;
    onPreview?: (selection: { provider: string; model: string; connection_id: string }) => void;
    busy: boolean; disabled: boolean; previewDisabled?: boolean }) => React.createElement("div", null,
      onPreview && React.createElement("button", { disabled: busy || previewDisabled,
        onClick: () => onPreview({ provider: "openai", model: "same", connection_id: "personal-a" }) }, "mock-preview"),
      React.createElement("button", {
        disabled: busy || disabled, onClick: () => onGenerate({ provider: "openai", model: "same",
          connection_id: "personal-a" }),
      }, "mock-start")) };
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
  render(<ThreadBatchPanel maxBatchDocuments={20} api={api} branch="main" ready onOpenThread={jest.fn()}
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
    const view = render(<ThreadBatchPanel maxBatchDocuments={20} api={api} branch="main" ready onOpenThread={onOpenThread} expanded={true} onExpandedChange={jest.fn()} />);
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
    render(<ThreadBatchPanel maxBatchDocuments={20} api={api} branch="main" ready onOpenThread={onOpenThread} expanded={true} onExpandedChange={jest.fn()} />);
    expect(await screen.findByText("batch_fixed")).toBeTruthy();
    expect(get).toHaveBeenCalledWith("/api/thread-batches?branch=main");
  } finally { if (original) Object.defineProperty(globalThis, "crypto", original); }
});

test("previews ordered data model children with one saved recipe and starts with the aggregate hash", async () => {
  const hash = "d".repeat(64);
  const preview = { task: "datamodel", prepared_input_sha256: "e".repeat(64),
    prompt: { set_id: "cohort-recipe", sha256: "f".repeat(64), source: { commit_sha: "c".repeat(40) } },
    selection: {}, sources: [], examples: [], example_selection_reason: null,
    context: { identity_sha256: null, knowledge_mode: "full", interpretation_allowed: false }, stages: [] };
  const started: ThreadBatch = { ...batch("cohort_1", "main"), task: "datamodel", total: 2,
    items: [{ document_id: "RG-1", thread_id: "cohort_1_000", status: "needs_input",
      draft_item_id: null, last_error: null,
      pending_stage_review: { attempt_id: "attempt-1", stage_id: "questions",
        checkpoint_item_id: "gate-1", checkpoint_sha256: "f".repeat(64) } },
    { document_id: "RG-2", thread_id: "cohort_1_001", status: "needs_review",
      draft_item_id: "draft-2", last_error: null }] };
  const post = jest.fn(async (url: string) => url.endsWith("/preview") ? { task: "datamodel",
    prepared_input_sha256: hash, items: ["RG-1", "RG-2"].map(document_id =>
      ({ document_id, preview })) } : started);
  const onOpenThread = jest.fn();
  const api = { get: jest.fn().mockResolvedValue([started]), post, put: jest.fn() } as unknown as ApiClient;
  render(<ThreadBatchPanel maxBatchDocuments={2} api={api} ownerId="alice" branch="main"
    ready datamodelReady onOpenThread={onOpenThread} expanded onExpandedChange={jest.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "threads.cohortTitle" }));
  fireEvent.change(screen.getByLabelText("threads.batchDocuments"), { target: { value: "RG-1" } });
  fireEvent.click(screen.getByRole("button", { name: "pick RG-2" }));
  expect((screen.getByLabelText("threads.batchDocuments") as HTMLTextAreaElement).value).toBe("RG-1\nRG-2");
  fireEvent.change(screen.getByLabelText("threads.intent"), { target: { value: "Compare records" } });
  fireEvent.click(screen.getByRole("button", { name: "select saved recipe" }));
  expect((screen.getByRole("button", { name: "mock-start" }) as HTMLButtonElement).disabled).toBe(true);
  fireEvent.click(screen.getByRole("button", { name: "mock-preview" }));
  await waitFor(() => expect(post).toHaveBeenCalledWith("/api/thread-batches/preview", expect.objectContaining({
    task: "datamodel", document_ids: ["RG-1", "RG-2"], intent: "Compare records",
    personal_prompt: { owner_id: "alice", set_id: "cohort-recipe", commit_sha: "c".repeat(40) },
  })));
  expect(await screen.findByText("threads.cohortPreview")).toBeTruthy();
  expect((screen.getByRole("button", { name: "mock-start" }) as HTMLButtonElement).disabled).toBe(false);
  fireEvent.click(screen.getByRole("button", { name: "mock-start" }));
  await waitFor(() => expect(post).toHaveBeenCalledWith("/api/thread-batches", expect.objectContaining({
    task: "datamodel", document_ids: ["RG-1", "RG-2"], expected_prepared_sha256: hash,
  })));
  expect(await screen.findByRole("button", { name: /threads\.cohortReviewLink/ })).toBeTruthy();
  expect((screen.getByRole("button", { name: "mock-start" }) as HTMLButtonElement).disabled).toBe(true);
  fireEvent.click(screen.getByRole("button", { name: /threads\.cohortReviewLink/ }));
  expect(onOpenThread).toHaveBeenCalledWith("cohort_1_000");
});

test("changing cohort inputs invalidates a pending preview before start", async () => {
  let resolvePreview!: (value: unknown) => void;
  const pending = new Promise(resolve => { resolvePreview = resolve; });
  const post = jest.fn(async (url: string) => url.endsWith("/preview") ? pending : batch("unexpected", "main"));
  const api = { get: jest.fn().mockResolvedValue([]), post, put: jest.fn() } as unknown as ApiClient;
  render(<ThreadBatchPanel maxBatchDocuments={2} api={api} ownerId="alice" branch="main"
    ready datamodelReady onOpenThread={jest.fn()} expanded onExpandedChange={jest.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "threads.cohortTitle" }));
  fireEvent.change(screen.getByLabelText("threads.batchDocuments"), { target: { value: "RG-1" } });
  fireEvent.change(screen.getByLabelText("threads.intent"), { target: { value: "First intent" } });
  fireEvent.click(screen.getByRole("button", { name: "mock-preview" }));
  fireEvent.change(screen.getByLabelText("threads.intent"), { target: { value: "Changed intent" } });
  await act(async () => resolvePreview({ task: "datamodel", prepared_input_sha256: "d".repeat(64), items: [] }));
  expect((screen.getByRole("button", { name: "mock-start" }) as HTMLButtonElement).disabled).toBe(true);
  expect(post.mock.calls.every(([url]) => url.endsWith("/preview"))).toBe(true);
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
  const view = render(<ThreadBatchPanel maxBatchDocuments={20} api={api} branch="main" ready={false} savedExtractionReady
    extractionSource={source} onOpenThread={onOpenThread} expanded onExpandedChange={jest.fn()} />);
  expect((screen.getByLabelText("threads.batchDocuments") as HTMLTextAreaElement).value).toBe("RG-1\nRG-2");
  await waitFor(() => expect(screen.getByRole("button", { name: "mock-start" })).toBeTruthy());
  fireEvent.click(screen.getByRole("button", { name: "mock-start" }));
  await waitFor(() => expect(post).toHaveBeenCalledWith("/api/thread-batches", expect.objectContaining({
    task: "extraction", document_ids: ["RG-1", "RG-2"], intent: "Extract source evidence",
    model_draft: modelDraft, candidate_sha256: "a".repeat(64),
  })));
  view.rerender(<ThreadBatchPanel maxBatchDocuments={20} api={api} branch="main" ready={false} onOpenThread={onOpenThread}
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
  render(<ThreadBatchPanel maxBatchDocuments={20} api={api} branch="main" ready savedExtractionReady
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
    render(<ThreadBatchPanel maxBatchDocuments={20} api={api} branch="review" ready onOpenThread={jest.fn()} expanded={true} onExpandedChange={jest.fn()} />);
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
  const view = render(<ThreadBatchPanel maxBatchDocuments={20} api={api} branch="review" ready={false} onOpenThread={jest.fn()} expanded={true} onExpandedChange={jest.fn()} />);
  view.rerender(<ThreadBatchPanel maxBatchDocuments={20} api={api} branch="main" ready={false} onOpenThread={jest.fn()} expanded={true} onExpandedChange={jest.fn()} />);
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
    render(<ThreadBatchPanel maxBatchDocuments={20} api={api} branch="main" ready={false} onOpenThread={jest.fn()} expanded={true} onExpandedChange={jest.fn()} />);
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
    const view = render(<ThreadBatchPanel maxBatchDocuments={20} api={api} branch="review" ready onOpenThread={jest.fn()} expanded={true} onExpandedChange={jest.fn()} />);
    fireEvent.change(screen.getByLabelText("threads.batchDocuments"), { target: { value: "source1" } });
    fireEvent.change(screen.getByLabelText("threads.intent"), { target: { value: "Find persons" } });
    fireEvent.click(screen.getByRole("button", { name: "mock-start" }));
    view.rerender(<ThreadBatchPanel maxBatchDocuments={20} api={api} branch="main" ready onOpenThread={jest.fn()} expanded={true} onExpandedChange={jest.fn()} />);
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
  const panel = (ownerId: string) => <ThreadBatchPanel maxBatchDocuments={20} api={api} ownerId={ownerId}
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

test("a late list response from a previous owner cannot replace the current owner's batches", async () => {
  let resolveOld!: (value: ThreadBatch[]) => void;
  const old = new Promise<ThreadBatch[]>(resolve => { resolveOld = resolve; });
  let owner = "alice";
  const get = jest.fn(() => owner === "alice" ? old : Promise.resolve([batch("bob_batch", "main")]));
  const api = { get, post: jest.fn(), put: jest.fn() } as unknown as ApiClient;
  const panel = (ownerId: string) => <ThreadBatchPanel maxBatchDocuments={20} api={api} ownerId={ownerId}
    branch="main" ready onOpenThread={jest.fn()} expanded onExpandedChange={jest.fn()} />;
  const view = render(panel("alice"));
  owner = "bob";
  view.rerender(panel("bob"));
  expect(await screen.findByText("bob_batch")).toBeTruthy();
  await act(async () => resolveOld([batch("alice_batch", "main")]));
  expect(screen.queryByText("alice_batch")).toBeNull();
  expect(screen.getByText("bob_batch")).toBeTruthy();
});
