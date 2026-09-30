import { act, renderHook, waitFor } from "@testing-library/react";
import { createThreadApi } from "./api";
import { useThreadList } from "./useThreadList";
import { Thread } from "./types";

test("switching branches hides the previous branch's rows before the new request resolves", async () => {
  let resolveReview!: (value: Thread[]) => void;
  const review = new Promise<Thread[]>(resolve => { resolveReview = resolve; });
  const api = { list: jest.fn(({ branch }: { branch?: string }) =>
    branch === "main" ? Promise.resolve([{ _id: "main-thread", branch: "main" } as Thread]) : review,
  ) } as unknown as ReturnType<typeof createThreadApi>;
  const view = renderHook(({ branch }) => useThreadList(api, undefined, branch), { initialProps: { branch: "main" } });
  await waitFor(() => expect(view.result.current.threads.map(thread => thread._id)).toEqual(["main-thread"]));
  view.rerender({ branch: "review" });
  expect(view.result.current.threads).toEqual([]);
  await act(async () => resolveReview([{ _id: "review-thread", branch: "review" } as Thread]));
  await waitFor(() => expect(view.result.current.threads.map(thread => thread._id)).toEqual(["review-thread"]));
});

test("a task-filtered list hides old-task rows and excludes wrong-task live updates", async () => {
  let resolveAnnotation!: (rows: Thread[]) => void;
  const annotation = new Promise<Thread[]>(resolve => { resolveAnnotation = resolve; });
  const model: Thread = { current_attempt_id: null, lane: "interactive", owner_id: "owner", project_id: "rg", _id: "model", task: "datamodel", branch: "main", documents: [],
    status: "needs_review", revision: 1, current_draft: null,
    created_at: "2026-09-28T10:00:00Z", updated_at: "2026-09-28T10:00:00Z" };
  const annotated = { ...model, _id: "annotation", task: "annotation" as const };
  const list = jest.fn(({ task }: { task?: string }) => task === "datamodel" ? Promise.resolve([model]) : annotation);
  const api = { list } as unknown as ReturnType<typeof createThreadApi>;
  const view = renderHook(({ task }) => useThreadList(api, undefined, "main", task), {
    initialProps: { task: "datamodel" as "datamodel" | "annotation" },
  });
  await waitFor(() => expect(view.result.current.threads.map(thread => thread._id)).toEqual(["model"]));
  view.rerender({ task: "annotation" });
  expect(view.result.current.threads).toEqual([]);
  await act(async () => resolveAnnotation([annotated]));
  await waitFor(() => expect(view.result.current.threads.map(thread => thread._id)).toEqual(["annotation"]));
  act(() => view.result.current.upsert({ ...model, _id: "wrong-task" }));
  expect(view.result.current.threads.map(thread => thread._id)).toEqual(["annotation"]);
  expect(list).toHaveBeenCalledWith(expect.objectContaining({ task: "datamodel" }));
  expect(list).toHaveBeenCalledWith(expect.objectContaining({ task: "annotation" }));
});

test("changing API clients hides private rows immediately and ignores the old client's late page", async () => {
  let resolveOld!: (rows: Thread[]) => void;
  let resolveNew!: (rows: Thread[]) => void;
  const oldPage = new Promise<Thread[]>(resolve => { resolveOld = resolve; });
  const newPage = new Promise<Thread[]>(resolve => { resolveNew = resolve; });
  const oldRow: Thread = { current_attempt_id: null, lane: "interactive", owner_id: "owner", project_id: "rg", _id: "old-private", branch: "main", task: "datamodel",
    documents: [], status: "needs_review", revision: 1, current_draft: null,
    created_at: "2026-09-28T10:00:00Z", updated_at: "2026-09-28T10:00:00Z" };
  const newRow = { ...oldRow, _id: "new-private" };
  const oldClient = { list: jest.fn().mockResolvedValueOnce([oldRow]).mockReturnValueOnce(oldPage) } as
    unknown as ReturnType<typeof createThreadApi>;
  const newClient = { list: jest.fn().mockReturnValue(newPage) } as
    unknown as ReturnType<typeof createThreadApi>;
  const view = renderHook(({ api }) => useThreadList(api, undefined, "main", "datamodel"), {
    initialProps: { api: oldClient },
  });
  await waitFor(() => expect(view.result.current.threads.map(thread => thread._id)).toEqual(["old-private"]));
  act(() => { void view.result.current.reload(); });
  await waitFor(() => expect(oldClient.list).toHaveBeenCalledTimes(2));
  view.rerender({ api: newClient });
  expect(view.result.current.threads).toEqual([]);
  expect(view.result.current.loading).toBe(true);
  await act(async () => resolveOld([oldRow]));
  expect(view.result.current.threads).toEqual([]);
  await act(async () => resolveNew([newRow]));
  await waitFor(() => expect(view.result.current.threads.map(thread => thread._id)).toEqual(["new-private"]));
});

test("pagination keeps the server cursor when a live update reorders the last row", async () => {
  const firstPage = Array.from({ length: 50 }, (_, index) => ({
    _id: `thread-${index}`, branch: "main",
    updated_at: new Date(Date.UTC(2026, 8, 23, 0, 0, 50 - index)).toISOString(),
    documents: [],
  } as unknown as Thread));
  const list = jest.fn(({ after }: { after?: string }) => Promise.resolve(
    after ? [{ _id: "thread-50", branch: "main", updated_at: "2026-09-22T00:00:00Z", documents: [] } as unknown as Thread] : firstPage
  ));
  const api = { list } as unknown as ReturnType<typeof createThreadApi>;
  const view = renderHook(() => useThreadList(api, undefined, "main"));
  await waitFor(() => expect(view.result.current.threads).toHaveLength(50));
  act(() => view.result.current.upsert({
    ...firstPage[49], updated_at: "2026-09-24T00:00:00Z",
  }));
  expect(view.result.current.threads[0]._id).toBe("thread-49");
  await act(async () => view.result.current.loadMore());
  expect(list).toHaveBeenLastCalledWith({ branch: "main", documentId: undefined, after: "thread-49", limit: 50 });
  expect(view.result.current.threads).toHaveLength(51);
});

test("search reaches the server and a late old query cannot replace newer results", async () => {
  let finishOld!: (rows: Thread[]) => void;
  const oldResult = new Promise<Thread[]>(resolve => { finishOld = resolve; });
  const list = jest.fn(({ query }: { query?: string }) =>
    query === "old" ? oldResult : Promise.resolve(query === "new" ?
      [{ _id: "new-match", branch: "main", documents: [], updated_at: "2026-09-24T00:00:00Z" } as unknown as Thread] : []),
  );
  const api = { list } as unknown as ReturnType<typeof createThreadApi>;
  const view = renderHook(() => useThreadList(api, undefined, "main"));
  await waitFor(() => expect(view.result.current.loading).toBe(false));
  act(() => view.result.current.setQueryInput("old"));
  await act(async () => { await new Promise(resolve => setTimeout(resolve, 330)); });
  await waitFor(() => expect(list).toHaveBeenCalledWith(expect.objectContaining({ query: "old" })));
  act(() => view.result.current.setQueryInput("new"));
  expect(view.result.current.threads).toEqual([]);
  await act(async () => { await new Promise(resolve => setTimeout(resolve, 330)); });
  await waitFor(() => expect(view.result.current.threads.map(thread => thread._id)).toEqual(["new-match"]));
  await act(async () => finishOld([{ _id: "stale", branch: "main" } as Thread]));
  expect(view.result.current.threads.map(thread => thread._id)).toEqual(["new-match"]);
  expect(list).toHaveBeenCalledWith(expect.objectContaining({ query: "new" }));
});

test("a mutation's old reload callback cannot displace a newer search", async () => {
  const list = jest.fn(async ({ query }: { query?: string }) => query === "new" ?
    [{ _id: "new-match", branch: "main", documents: [], updated_at: "2026-09-24T00:00:00Z" } as unknown as Thread] : []);
  const api = { list } as unknown as ReturnType<typeof createThreadApi>;
  const view = renderHook(() => useThreadList(api, undefined, "main"));
  await waitFor(() => expect(view.result.current.loading).toBe(false));
  const staleReload = view.result.current.reload;
  act(() => view.result.current.setQueryInput("new"));
  await act(async () => { await new Promise(resolve => setTimeout(resolve, 330)); });
  await waitFor(() => expect(view.result.current.threads.map(thread => thread._id)).toEqual(["new-match"]));
  const count = list.mock.calls.length;
  await act(async () => staleReload());
  expect(list).toHaveBeenCalledTimes(count);
  expect(view.result.current.threads.map(thread => thread._id)).toEqual(["new-match"]);
});

test("a mutation without a server preview cannot invent a match in search results", async () => {
  const api = { list: jest.fn(({ query }: { query?: string }) => Promise.resolve(query ? [] : [])) } as unknown as ReturnType<typeof createThreadApi>;
  const view = renderHook(() => useThreadList(api, undefined, "main"));
  act(() => view.result.current.setQueryInput("record-42"));
  await act(async () => { await new Promise(resolve => setTimeout(resolve, 330)); });
  await waitFor(() => expect(view.result.current.loading).toBe(false));
  act(() => view.result.current.upsert({ _id: "unverified", branch: "main", documents: [], updated_at: "2026-09-24T00:00:00Z" } as unknown as Thread));
  expect(view.result.current.threads).toEqual([]);
});

test("a mutation keeps the known preview until the server returns its newer saved message", async () => {
  const row = { _id: "thread-a", branch: "main", documents: [], updated_at: "2026-09-24T00:00:00Z",
    message_preview: "Original request" } as unknown as Thread;
  const list = jest.fn().mockResolvedValueOnce([row]).mockResolvedValueOnce([{ ...row,
    updated_at: "2026-09-24T01:00:00Z", message_preview: "Later saved message" }]);
  const api = { list } as unknown as ReturnType<typeof createThreadApi>;
  const view = renderHook(() => useThreadList(api, undefined, "main"));
  await waitFor(() => expect(view.result.current.threads[0]?.message_preview).toBe("Original request"));
  act(() => view.result.current.upsert({ ...row, revision: 2, message_preview: undefined }));
  expect(view.result.current.threads[0]?.message_preview).toBe("Original request");
  await act(async () => view.result.current.reload());
  expect(view.result.current.threads[0]?.message_preview).toBe("Later saved message");
});
