import { expect, it } from "vitest";
import { statusForViewer } from "./statusForViewer";
import type { ThreadSummary } from "./threadDecoders";

const run = (threadId: string): ThreadSummary =>
  ({
    threadId,
    projection: { revision: 1, through_entry: 1, display_status: "ready", waited_on_status: "input" },
  }) as unknown as ThreadSummary;

// Spec: WEB-1 (the orchestrator, 20 Dec): module C serves both statuses and which Runs wait for the person; the web app
// only joins them. A Run waiting for the person shows them its `waited_on_status`; any other Run its `display_status`.
it("shows a Run's status for the person it waits on, and its own status to anyone else", () => {
  const waiting = new Set(["run-waits"]);
  expect(statusForViewer(run("run-waits"), waiting)).toBe("input");
  expect(statusForViewer(run("run-other"), waiting)).toBe("ready");
});
