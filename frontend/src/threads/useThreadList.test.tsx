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
