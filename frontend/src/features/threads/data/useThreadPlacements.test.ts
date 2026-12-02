import { expect, it } from "vitest";
import { settleEach } from "./useThreadPlacements";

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
