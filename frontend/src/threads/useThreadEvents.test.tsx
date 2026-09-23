import { act, renderHook, waitFor } from "@testing-library/react";
import { createThreadApi } from "./api";
import { useThreadEvents } from "./useThreadEvents";
import { ThreadEvents } from "./types";

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(complete => { resolve = complete; });
  return { promise, resolve };
}

test("a late response from a previously selected thread cannot replace the current thread", async () => {
  const first = deferred<ThreadEvents>();
  const second = deferred<ThreadEvents>();
  const api = { events: jest.fn((id: string) => id === "A" ? first.promise : second.promise) } as unknown as ReturnType<typeof createThreadApi>;
  const view = renderHook(({ id }) => useThreadEvents(api, id), { initialProps: { id: "A" } });
  view.rerender({ id: "B" });
  await act(async () => second.resolve({ thread: { _id: "B", status: "needs_input" } as ThreadEvents["thread"], items: [], next_sequence: 0 }));
  await waitFor(() => expect(view.result.current.thread?._id).toBe("B"));
  await act(async () => first.resolve({ thread: { _id: "A", status: "needs_input" } as ThreadEvents["thread"], items: [], next_sequence: 0 }));
  expect(view.result.current.thread?._id).toBe("B");
});

test("an idle conversation refreshes on return to the page without repeated focus requests", async () => {
  const now = jest.spyOn(Date, "now");
  now.mockReturnValue(10000);
  const api = { events: jest.fn(async () => ({
    thread: { _id: "A", status: "needs_input" } as ThreadEvents["thread"], items: [], next_sequence: 0,
  })) } as unknown as ReturnType<typeof createThreadApi>;
  const view = renderHook(() => useThreadEvents(api, "A"));
  await waitFor(() => expect(api.events).toHaveBeenCalledTimes(1));
  now.mockReturnValue(16000);
  await act(async () => window.dispatchEvent(new Event("focus")));
  await waitFor(() => expect(api.events).toHaveBeenCalledTimes(2));
  await act(async () => window.dispatchEvent(new Event("focus")));
  expect(api.events).toHaveBeenCalledTimes(2);
  view.unmount();
  now.mockRestore();
});
