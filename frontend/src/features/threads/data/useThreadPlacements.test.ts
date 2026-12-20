import { expect, it, vi } from "vitest";
import { settleEach, settleRun } from "./useThreadPlacements";

const { calls } = vi.hoisted(() => ({ calls: [] as string[] }));
vi.mock("../../../api/threads/threadHostingApi", () => ({
  closeThread: (threadId: string) => {
    calls.push(`close ${threadId}`);
    return threadId === "busy" ? Promise.reject(new Error("fictional refusal: a turn is open")) : Promise.resolve();
  },
}));
vi.mock("../../../api/threads/placementsApi", () => ({
  placeThread: (threadId: string, event: string) => {
    calls.push(`${event} ${threadId}`);
    return Promise.resolve();
  },
}));

// Spec: Johannes, 1 Dec 13:07 and 13:15, and the orchestrator: Settle all goes on past a Run the server refuses, and
// names each refused one; the rest are settled.
it("settles every Thread in turn and returns only those the server refused", async () => {
  const settled: string[] = [];
  const refusal = new Error("fictional refusal");
  const failures = await settleEach(["run-a", "run-b", "run-c"], async (threadId) => {
    if (threadId === "run-b") throw refusal;
    settled.push(threadId);
    return Promise.resolve();
  });
  expect(settled).toEqual(["run-a", "run-c"]);
  expect(failures).toEqual([{ threadId: "run-b", error: { kind: "unexpected", cause: refusal } }]);
});

// Spec: Johannes, 1 Dec 13:07 and 15 Dec, and the orchestrator, 15 Dec: a settle that ends a Run closes it first, then
// settles it; a Close the server refuses leaves today's Settle; a settle that doesn't end it closes nothing.
it("ends a Run before settling it only when asked, and still settles one whose Close is refused", async () => {
  calls.length = 0;
  await settleRun("asks", true);
  await settleRun("busy", true);
  await settleRun("quiet", false);
  expect(calls).toEqual(["close asks", "settle asks", "close busy", "settle busy", "settle quiet"]);
});
