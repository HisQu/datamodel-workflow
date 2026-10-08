import React from "react";
import "@testing-library/jest-dom";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import useBackendClient from "../api/useBackendClient";
import ThreadActions from "./ThreadActions";
import SendToDesign, { designFeedbackAvailable } from "./SendToDesign";
import type { Recording, Result } from "./contracts";
import { owner, run, thread, continuation, recording, result, recipes, checkpoint } from "./fixtures.testSupport";

jest.mock("openapi-fetch", () => ({ __esModule: true, default: jest.fn() }));
jest.mock("../api/useBackendClient", () => ({ __esModule: true, default: jest.fn(), requireData: jest.requireActual("../api/useBackendClient").requireData }));
const response = (data: unknown) => ({ data, response: { ok: true, status: 200 } });
let queries: QueryClient;
let get: jest.Mock;
let post: jest.Mock;
beforeEach(() => {
  Object.defineProperty(globalThis, "crypto", { configurable: true, value: { randomUUID: () => "fictional-operation" } });
  queries = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  get = jest.fn(async () => response(continuation));
  post = jest.fn(async () => response(thread("fictional-operation")));
  (useBackendClient as jest.Mock).mockReturnValue({ GET: get, POST: post });
});
afterEach(() => queries.clear());

test("cancellation uses the current revision and reason", async () => {
  post.mockResolvedValue(response({ ...run, status: "cancelled" }));
  const onSaved = jest.fn();
  render(<QueryClientProvider client={queries}><ThreadActions run={run} ownerId={owner} onSaved={onSaved}
    onSelectThread={jest.fn()} onOpenPipeline={jest.fn()} onOpenDocument={jest.fn()} /></QueryClientProvider>);
  fireEvent.click(screen.getByText("Cancel run"));
  await waitFor(() => expect(post).toHaveBeenCalledWith("/api/runs/{thread_id}/cancel", {
    params: { path: { thread_id: run.thread_id } }, body: { expected_revision: run.revision, reason: "Owner cancelled this run" },
  }));
  await waitFor(() => expect(onSaved).toHaveBeenCalled());
});

test("new-thread continuation loads carried state and hands preparation to the pipeline", async () => {
  const onSelect = jest.fn(), onPipeline = jest.fn();
  render(<QueryClientProvider client={queries}><ThreadActions run={{ ...run, status: "complete" }} ownerId={owner} onSaved={jest.fn()}
    onSelectThread={onSelect} onOpenPipeline={onPipeline} onOpenDocument={jest.fn()} /></QueryClientProvider>);
  const summary = screen.getByText("Continue with recorded state");
  fireEvent.click(summary);
  await screen.findByText("Review the remaining fixture issue");
  fireEvent.click(screen.getByText("Continue in a new thread"));
  await waitFor(() => expect(post).toHaveBeenCalledWith("/api/threads/{thread_id}/continue-in-new-thread", {
    params: { path: { thread_id: run.thread_id } }, body: { expected_revision: run.revision, new_thread_id: "fictional-operation" },
  }));
  await waitFor(() => expect(onSelect).toHaveBeenCalledWith("fictional-operation"));
  expect(onPipeline).toHaveBeenCalledWith("fictional-operation");
});

test("Send to design carries the exact checkpoint and recipe source", async () => {
  const extraction: Result = { ...result, reference: { ...result.reference, kind: "extraction" },
    payload: { summary: "Fictional extraction", assertions: [], unresolved: [] } };
  const selected = checkpoint(extraction);
  const captured: Recording = { ...recording, checkpoints: [selected] };
  const choices = recipes.map(choice => ({ ...choice, source: { ...choice.source, scope: "default" as const, owner_id: null } }));
  get.mockResolvedValue(response({ items: choices, omitted: [] }));
  const onSelect = jest.fn();
  render(<QueryClientProvider client={queries}><SendToDesign run={run} recording={captured} checkpoint={selected} ownerId={owner}
    onSaved={jest.fn()} onSelectThread={onSelect} onOpenPipeline={jest.fn()} /></QueryClientProvider>);
  const option = await screen.findByRole("option", { name: "Review fixture" });
  fireEvent.change(screen.getByLabelText("Design recipe"), { target: { value: option.getAttribute("value") } });
  fireEvent.change(screen.getByLabelText("Design reason"), { target: { value: "Correct fictional evidence" } });
  fireEvent.click(screen.getByText("Create design thread"));
  await waitFor(() => expect(post).toHaveBeenCalledWith("/api/threads/{thread_id}/send-to-design", {
    params: { path: { thread_id: run.thread_id } }, body: { expected_revision: run.revision, draft_item_id: extraction.reference.origin!.item_id,
      draft_revision: selected.ordinal + 1, new_thread_id: "fictional-operation", reason: "Correct fictional evidence",
      recipe_id: "review", recipe_source: choices[0].source },
  }));
  expect(designFeedbackAvailable(run, captured, { ...selected, run_id: "foreign-run" })).toBe(false);
  await waitFor(() => expect(onSelect).toHaveBeenCalledWith("fictional-operation"));
});
