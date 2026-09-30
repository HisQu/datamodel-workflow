import { attemptItem, draftItem, extractionReviewItem, fixtureDocument, threadFixture, userMessageItem } from "../../threads/testFixtures";
import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ApiClient } from "../../api/client";
import { ThreadItem } from "../../threads/types";
import ExtractionRunPanel from "./ExtractionRunPanel";

const mockT = (key: string) => key;
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: mockT }) }));
jest.mock("../../hooks/useModelCatalog", () => {
  const reload = jest.fn(async () => {});
  return { useModelCatalog: () => ({ models: [{ provider: "test", provider_model_id: "model", display_name: "Test" }],
    selectedModel: "test:model", selectedEntry: { provider: "test", provider_model_id: "model", connection_id: "installation" },
    setSelectedModel: jest.fn(), loading: false, error: null, unavailableProviders: [], reload }) };
});

const thread = threadFixture({ _id: "t1", task: "extraction", branch: "main", status: "needs_input", revision: 4,
  documents: [{ ...fixtureDocument, document_id: "RG-1" }, { ...fixtureDocument, document_id: "RG-2" }], current_draft: null });
const message: ThreadItem = userMessageItem({ item_id: "intent-1", sequence: 1, type: "user_message", created_at: "", body: { text: "Extract claims" } });
const candidate = { ready: true, authority: "draft", release_authorized: false, candidate_sha256: "a".repeat(64),
  snapshot_sha256: "b".repeat(64), prompt_sha256: "c".repeat(64), document_scope: "document", has_shapes: true, cq_count: 2 };
const api = (get: jest.Mock) => ({ get, post: jest.fn(), put: jest.fn() }) as unknown as ApiClient;

test("a draft run binds one selected linked record, latest saved intent and candidate hash", async () => {
  const onRun = jest.fn(async () => {});
  render(<ExtractionRunPanel api={api(jest.fn().mockResolvedValue(candidate))} thread={thread} items={[message]}
    ready reasons={[]} busy={false} onRun={onRun} />);
  await waitFor(() => expect((screen.getByRole("button", { name: "threads.startExtraction" }) as HTMLButtonElement).disabled).toBe(false));
  fireEvent.change(screen.getByLabelText("threads.extractionSource"), { target: { value: "RG-2" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.startExtraction" }));
  expect(onRun).toHaveBeenCalledWith({ provider: "test", model: "model", connection_id: "installation" }, "RG-2", "intent-1", "a".repeat(64));
});

test("a new draft requires a saved correction after the last attempt", async () => {
  const onRun = jest.fn(async () => {});
  const attempt: ThreadItem = attemptItem({ item_id: "attempt-1", sequence: 2, type: "attempt", created_at: "", body: {} });
  render(<ExtractionRunPanel api={api(jest.fn().mockResolvedValue(candidate))} thread={thread} items={[message, attempt]}
    ready reasons={[]} busy={false} onRun={onRun} />);
  await screen.findByText("threads.saveCorrectionFirst");
  expect((screen.getByRole("button", { name: "threads.startExtraction" }) as HTMLButtonElement).disabled).toBe(true);
  expect(onRun).not.toHaveBeenCalled();
});

test("changes requested require a message newer than the review receipt", async () => {
  const onRun = jest.fn(async () => {});
  const draft: ThreadItem = draftItem({ item_id: "draft-1", sequence: 2, type: "draft", created_at: "", body: {} });
  const premature: ThreadItem = userMessageItem({ item_id: "premature", sequence: 3, type: "user_message", created_at: "", body: { text: "Before review" } });
  const review: ThreadItem = extractionReviewItem({ item_id: "review-1", sequence: 4, type: "extraction_review", created_at: "",
    body: { decision: "changes_requested" } });
  const view = render(<ExtractionRunPanel api={api(jest.fn().mockResolvedValue(candidate))} thread={thread}
    items={[message, draft, premature, review]} ready reasons={[]} busy={false} onRun={onRun} />);
  await screen.findByText("threads.saveCorrectionFirst");
  expect((screen.getByRole("button", { name: "threads.startExtraction" }) as HTMLButtonElement).disabled).toBe(true);
  view.rerender(<ExtractionRunPanel api={api(jest.fn().mockResolvedValue(candidate))} thread={thread}
    items={[message, draft, premature, review, userMessageItem({ item_id: "correction", sequence: 5, type: "user_message", created_at: "",
      body: { text: "After review" } })]} ready reasons={[]} busy={false} onRun={onRun} />);
  await waitFor(() => expect((screen.getByRole("button", { name: "threads.startExtraction" }) as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(screen.getByRole("button", { name: "threads.startExtraction" }));
  expect(onRun).toHaveBeenCalledWith({ provider: "test", model: "model", connection_id: "installation" }, "RG-1", "correction", "a".repeat(64));
});

test("missing configuration or candidate verification blocks provider calls", async () => {
  const onRun = jest.fn(async () => {});
  const view = render(<ExtractionRunPanel api={api(jest.fn())} thread={thread} items={[message]}
    ready={false} reasons={["extraction_unconfigured"]} busy={false} onRun={onRun} />);
  expect(screen.getByText("threads.extractionReason.extraction_unconfigured")).toBeTruthy();
  expect((screen.getByRole("button", { name: "threads.startExtraction" }) as HTMLButtonElement).disabled).toBe(true);
  view.unmount();
  render(<ExtractionRunPanel api={api(jest.fn().mockRejectedValue(new Error("source changed")))} thread={thread}
    items={[message]} ready reasons={[]} busy={false} onRun={onRun} />);
  expect(await screen.findByText("source changed")).toBeTruthy();
  expect((screen.getByRole("button", { name: "threads.startExtraction" }) as HTMLButtonElement).disabled).toBe(true);
});

test("refresh recovers a failed candidate read and replaces a stale hash without resetting the source", async () => {
  const onRun = jest.fn(async () => {});
  const next = { ...candidate, candidate_sha256: "d".repeat(64) };
  const get = jest.fn().mockRejectedValueOnce(new Error("contract unavailable"))
    .mockResolvedValueOnce(candidate).mockResolvedValueOnce(next);
  render(<ExtractionRunPanel api={api(get)} thread={thread} items={[message]}
    ready reasons={[]} busy={false} onRun={onRun} />);
  fireEvent.change(screen.getByLabelText("threads.extractionSource"), { target: { value: "RG-2" } });
  expect(await screen.findByText("contract unavailable")).toBeTruthy();
  expect((screen.getByRole("button", { name: "threads.startExtraction" }) as HTMLButtonElement).disabled).toBe(true);
  fireEvent.click(screen.getByRole("button", { name: "threads.refreshCandidate" }));
  await waitFor(() => expect((screen.getByRole("button", { name: "threads.startExtraction" }) as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(screen.getByRole("button", { name: "threads.refreshCandidate" }));
  await waitFor(() => expect((screen.getByRole("button", { name: "threads.startExtraction" }) as HTMLButtonElement).disabled).toBe(false));
  expect(get).toHaveBeenCalledTimes(3);
  fireEvent.click(screen.getByRole("button", { name: "threads.startExtraction" }));
  expect(onRun).toHaveBeenCalledWith({ provider: "test", model: "model", connection_id: "installation" }, "RG-2", "intent-1", "d".repeat(64));
});

test("saved draft can preview despite an unavailable configured catalog and switching drafts discards an old preview", async () => {
  const oldRef = { model_thread_id: "model-a", draft_item_id: "draft-a", draft_revision: 1 };
  const newRef = { model_thread_id: "model-b", draft_item_id: "draft-b", draft_revision: 2 };
  let finishOld: ((value: typeof candidate) => void) | undefined;
  const oldResponse = new Promise<typeof candidate>(resolve => { finishOld = resolve; });
  const get = jest.fn((path: string) => path.includes("model-a") ? oldResponse : Promise.resolve(candidate));
  const onRun = jest.fn(async () => {});
  const view = render(<ExtractionRunPanel api={api(get)} thread={{ ...thread, model_draft: oldRef }}
    items={[message]} ready={false} reasons={["catalog_unconfigured"]} busy={false} onRun={onRun} />);
  view.rerender(<ExtractionRunPanel api={api(get)} thread={{ ...thread, model_draft: newRef }}
    items={[message]} ready={false} reasons={["catalog_unconfigured"]} busy={false} onRun={onRun} />);
  finishOld?.({ ...candidate, candidate_sha256: "0".repeat(64) });
  await waitFor(() => expect((screen.getByRole("button", { name: "threads.startExtraction" }) as HTMLButtonElement).disabled).toBe(false));
  expect(screen.queryByText("threads.extractionReason.catalog_unconfigured")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "threads.startExtraction" }));
  expect(onRun).toHaveBeenCalledWith({ provider: "test", model: "model", connection_id: "installation" },
    "RG-1", "intent-1", "a".repeat(64));
  expect(get.mock.calls[1][0]).toContain("model_thread_id=model-b");
});

test("saved draft readiness reports its own missing prompt instead of configured catalog reasons", () => {
  const get = jest.fn();
  const onRun = jest.fn(async () => {});
  render(<ExtractionRunPanel api={api(get)} thread={{ ...thread, model_draft: {
    model_thread_id: "model-a", draft_item_id: "draft-a", draft_revision: 1,
  } }} items={[message]} ready={false} reasons={["catalog_unconfigured"]}
    savedReady={false} savedReasons={["extraction_prompt_unconfigured"]} busy={false} onRun={onRun} />);
  expect(screen.getByText("threads.extractionReason.extraction_prompt_unconfigured")).toBeTruthy();
  expect(screen.queryByText("threads.extractionReason.catalog_unconfigured")).toBeNull();
  expect(get).not.toHaveBeenCalled();
  expect((screen.getByRole("button", { name: "threads.startExtraction" }) as HTMLButtonElement).disabled).toBe(true);
});
