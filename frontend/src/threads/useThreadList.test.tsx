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
