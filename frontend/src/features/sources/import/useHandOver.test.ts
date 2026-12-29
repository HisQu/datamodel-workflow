// @vitest-environment happy-dom
import { act, createElement, StrictMode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { readUpdateRun, type RunCheck } from "../connections/sourceConnectionsApi";
import { useHandOver } from "./useHandOver";

/**
 * Spec: an import's receipt turns into the Run it started by itself, once, on the first word on that Run (WA-12): one
 * the person reads opens; any other first word leaves them on the receipt for good, which still says how the Run
 * stands. An answer counts only for the request it was asked for.
 */
vi.mock("../connections/sourceConnectionsApi", () => ({ readUpdateRun: vi.fn() }));

type Asked = Parameters<typeof useHandOver>[0];
const onStarted = vi.fn();
const upload = (threadId: string | null, more: Partial<Asked> = {}): Asked => ({
  request: threadId ?? "commit-1",
  threadId,
  isStart: true,
  onStarted,
  ...more,
});

let root: Root;
let container: HTMLDivElement;
const Receipt = (asked: Asked) => useHandOver(asked);
const said = () => container.textContent;
async function show(asked: Asked) {
  await act(async () => {
    // As the development build runs it: every effect twice.
    root.render(createElement(StrictMode, null, createElement(Receipt, asked)));
    await Promise.resolve();
  });
}
/** The read of each Run, answered when the test says so. */
const answers = new Map<string, (check: RunCheck) => Promise<void>>();

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.clearAllMocks();
  answers.clear();
  vi.mocked(readUpdateRun).mockImplementation(
    (threadId) =>
      new Promise((resolve) => {
        answers.set(threadId, (check) =>
          act(async () => {
            resolve({ threadId, thread: null, check });
            await Promise.resolve();
          }),
        );
      }),
  );
  container = document.createElement("div");
  root = createRoot(container);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  vi.unstubAllGlobals();
});

it("opens a Run the person reads, once, after reading it once", async () => {
  await show(upload("run-1"));
  expect([said(), onStarted.mock.calls]).toEqual(["waiting", []]);
  await answers.get("run-1")?.("readable");
  await show(upload("run-1", { onStarted: (threadId) => void onStarted(threadId) }));
  expect([said(), onStarted.mock.calls]).toEqual(["readable", [["run-1"]]]);
  expect(readUpdateRun).toHaveBeenCalledTimes(1);
});

it.each(["unavailable", "failed"] as const)("stays after a first word of %s, whatever comes later", async (first) => {
  await show(upload("run-1"));
  await answers.get("run-1")?.(first);
  expect(said()).toBe(first);
  await show(upload("run-1", { check: "readable" }));
  expect([said(), onStarted.mock.calls]).toEqual(["readable", []]);
});

it("stays when the wait ended before any Run started, also for the Run that starts later", async () => {
  await show(upload(null));
  await show(upload(null, { check: "ended" }));
  await show(upload("run-2", { request: "commit-1", check: "readable" }));
  expect(onStarted).not.toHaveBeenCalled();
});

it("reads, but never opens, a Run that is no start, also once its request starts again", async () => {
  await show(upload("run-1", { request: "commit-1", isStart: false }));
  await answers.get("run-1")?.("readable");
  expect([said(), onStarted.mock.calls]).toEqual(["readable", []]);
  await show(upload("run-2", { request: "commit-1", check: "readable" }));
  expect(onStarted).not.toHaveBeenCalled();
});

it("takes the caller's word on the Run, reading nothing itself", async () => {
  await show(upload("run-1", { check: "readable" }));
  expect(onStarted.mock.calls).toEqual([["run-1"]]);
  expect(readUpdateRun).not.toHaveBeenCalled();
});

it("ignores the late answer for an earlier request, and opens the next one's Run", async () => {
  await show(upload("run-1"));
  await show(upload("run-2"));
  await answers.get("run-1")?.("readable");
  expect([said(), onStarted.mock.calls]).toEqual(["waiting", []]);
  await answers.get("run-2")?.("readable");
  expect(onStarted.mock.calls).toEqual([["run-2"]]);
});

it("hands a new request over after one that stayed on the receipt", async () => {
  await show(upload("run-1"));
  await answers.get("run-1")?.("unavailable");
  await show(upload("run-2"));
  expect(said()).toBe("waiting");
  await answers.get("run-2")?.("readable");
  expect(onStarted.mock.calls).toEqual([["run-2"]]);
});

it("reads and opens nothing for an upload that started nothing", async () => {
  await show(upload("run-1", { onStarted: undefined }));
  expect(said()).toBe("");
  expect(readUpdateRun).not.toHaveBeenCalled();
});
