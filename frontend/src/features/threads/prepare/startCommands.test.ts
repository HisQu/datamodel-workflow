import { beforeEach, expect, it, vi } from "vitest";
import { requestTurn, startThread } from "../../../api/threads/threadsApi";
import { startEdit, startKeepMemory, startRun } from "./startCommands";

vi.mock("../../../api/threads/threadsApi", async () => ({
  startThread: vi.fn().mockResolvedValue({
    threadId: "thread-2",
    projection: { open_human_step: null },
    detail: {
      steps: [
        { step_key: "edit", progress: "due", display_state: "ready" },
        { step_key: "review", progress: "due", display_state: "ready" },
        { step_key: "merge", progress: "due", display_state: "ready" },
      ],
    },
  }),
  requestTurn: vi.fn().mockResolvedValue({ number: 2 }),
  prepareStart: vi.fn().mockResolvedValue((await import("./preparedFixtures")).preparedWorkflow("repair.edit")),
  postMessage: vi.fn(),
  forkThread: vi.fn(),
}));
vi.mock("../data/threadListEvents", () => ({ notifyThreadListChanged: vi.fn() }));

beforeEach(() => {
  vi.clearAllMocks();
});

it("starts an edit Thread naming the item, and asks its first step with it, both under the edit's key (ADR-0031 D2, V21)", async () => {
  expect(
    await startEdit({
      projectId: "p",
      title: "Edit Fictional step",
      workflow: "edit-item@1",
      contentVersion: "c1",
      item: "step-1@v3",
      requestKey: "key-1",
    }),
  ).toEqual({ threadId: "thread-2", entry: 2 });
  // The first step as the server flattens it: here inside a sub-workflow.
  expect(startThread).toHaveBeenCalledWith(
    expect.objectContaining({
      workflow: "edit-item@1",
      clientRequestId: "key-1",
      bindings: expect.objectContaining({ content_version: "c1" }) as unknown,
      inputValues: { "repair.edit.item": "step-1@v3" },
    }),
  );
  expect(requestTurn).toHaveBeenCalledExactlyOnceWith("thread-2", {
    kind: "step",
    stepKey: "repair.edit",
    clientRequestId: "key-1-edit",
    inputValues: { item: "step-1@v3" },
  });
});

it("answers the request the start asked with the item, asking nothing again (F33: a step waiting refuses another ask)", async () => {
  vi.mocked(startThread).mockResolvedValueOnce({
    threadId: "thread-3",
    projection: { open_human_step: { request_entry: 2, step_key: "repair.edit" } },
    detail: { steps: [{ step_key: "edit", progress: "due", display_state: "ready" }] },
  } as never);
  expect(
    await startEdit({
      projectId: "p",
      title: "Edit Fictional step",
      workflow: "edit-item@1",
      contentVersion: "c1",
      item: "step-1@v3",
      requestKey: "key-2",
    }),
  ).toEqual({ threadId: "thread-3", entry: 2 });
  expect(requestTurn).not.toHaveBeenCalled();
});

// Spec: review of E3 round 3 (2): a save answers only its edit request. A second tab of the same edit finds the Run waiting
// on its review: the edit was saved before, and the review's request is never taken for the edit's.
it("finds the edit saved before where its Run waits on a later step, asking and answering nothing", async () => {
  vi.mocked(startThread).mockResolvedValueOnce({
    threadId: "thread-3",
    projection: { open_human_step: { request_entry: 5, step_key: "repair.review" } },
    detail: { steps: [] },
  } as never);
  expect(
    await startEdit({
      projectId: "p",
      title: "Edit Fictional step",
      workflow: "edit-item@1",
      contentVersion: "c1",
      item: "step-1@v3",
      requestKey: "key-2",
    }),
  ).toEqual({ savedBefore: true, threadId: "thread-3" });
  expect(requestTurn).not.toHaveBeenCalled();
});

it("starts a memory's own Thread and asks its keep step with the passages and the origin (ADR-0031 D5)", async () => {
  await startKeepMemory({
    projectId: "p",
    title: "Keep a memory: x",
    workflow: "keep@1",
    contentVersion: "c1",
    originThreadId: "thread-1",
    passages: [{ entry: "thread-1#4", quote: "x", occurrence: 1 }],
    requestKey: "key-2",
  });
  expect(requestTurn).toHaveBeenCalledExactlyOnceWith("thread-2", {
    kind: "step",
    stepKey: "edit",
    clientRequestId: "key-2-keep",
    inputValues: { passages: JSON.stringify([{ entry: "thread-1#4", quote: "x", occurrence: 1 }]), origin: "thread-1" },
  });
});

// Spec: F106 with TR-A2-04: the LLMs chosen before Start go with the start, so the first agent step runs on them,
// with the Run's permission mode, Auto unless chosen otherwise (TA-3).
it("sends the LLMs the start chose with the start", async () => {
  const route = { kind: "agent", agent_id: "codex", model_id: "fictional-large", reasoning_effort: "high" } as const;
  const own = { kind: "agent", agent_id: "codex", model_id: "fictional-small" } as const;
  await startRun({
    projectId: "p",
    title: "Tag places",
    workflow: "tag@1",
    contentVersion: "c1",
    corpusVersion: null,
    entries: [],
    routes: { connectorId: "pc-a", route, stepRoutes: { tag: own } },
    requestKey: "key-3",
  });
  expect(startThread).toHaveBeenCalledWith(
    expect.objectContaining({
      workflow: "tag@1",
      routes: { route, step_routes: { tag: own }, permission_mode: "auto_review" },
    }),
  );
});
