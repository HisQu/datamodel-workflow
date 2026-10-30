// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import type { PendingToolApproval } from "../../../api/threads/liveMessages";
import { readThread } from "../../../api/threads/threadsApi";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import i18n from "../../../i18n";
import ThreadListRow from "./ThreadListRow";

const pending: PendingToolApproval = {
  request_id: "request", input_digest: "sha256-jcs:fictional", expires_at: "2026-10-29T12:01:00Z", web_app_answers: "accepted",
  tool: { tool_ref: "tool@version", tool_name: "Expand the entry", description: "Fictional tool", runtime: "node", requires_python: null,
    dependencies: [], author: "Ada", reviewers: [], provenance_known: true, model_use: "none", model: null, limits: null,
    input_kinds: ["text_units"], workspace_files: [], reads_sources: false },
};
vi.mock("../../../api/threads/threadsApi", () => ({ readThread: vi.fn() }));
vi.mock("../entries/useApprovalPage", () => ({ useApprovalTarget: () => ({ pc: "Desk PC" }) }));
vi.mock("../data/useThreadRowFacts", () => ({ useThreadRowFacts: () => ({ status: "input", unread: false, lastActivityAt: "2026-10-29T12:00:00Z" }) }));

// Spec: F108 / 29 Oct inbox: a tool approval names its execution effect and PC; the expired request disappears without navigation.
it.each([[true, false], [false, false], [false, true]])("keeps pending approvals from the overview (parent waits: %s, renewed: %s)", async (parentWaits, renewed) => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.useFakeTimers();
  vi.setSystemTime(new Date("2026-10-29T12:00:00Z"));
  await i18n.changeLanguage("en");
  const snapshot = (approval: PendingToolApproval) => ({ attachedConnector: "pc", awaitingApprovals: [{ turn_id: "unknown", pending_approval: null }, { turn_id: "turn", pending_approval: approval }] }) as unknown as Awaited<ReturnType<typeof readThread>>;
  vi.mocked(readThread).mockResolvedValue(snapshot(pending));
  const host = document.createElement("div");
  const root = createRoot(host);
  const summary: ThreadSummary = {
    threadId: "thread", projectId: "project", title: "Fictional preparation", parent: null, state: "live", host: "person", lastEntryNumber: 4,
    lastEntryAt: "2026-10-29T12:00:00Z", openTurn: { turnId: "turn", state: "running", awaitingApproval: parentWaits, waitingForSlotSince: null }, openHumanStepEntry: null,
    lastTurnFailed: false, workflowStepFailed: false, canSettleOrSnooze: false, createdAt: "2026-10-29T12:00:00Z",
    latestTurnRequestedAt: null, latestTurnFinishedAt: null, latestPersonWrittenAt: null,
  };
  try {
    await act(async () => {
      root.render(createElement(MemoryRouter, null, createElement(ThreadListRow, { summary, hostName: null, selected: false, place: "active", snoozedUntil: null, pinned: false, onPlace: () => undefined })));
      await Promise.resolve();
    });
    expect(host.textContent).toContain("Tool approval · Run Expand the entry on Desk PC");
    expect(host.querySelector('time[datetime="2026-10-29T12:01:00Z"]')).not.toBeNull();
    if (renewed) vi.mocked(readThread).mockResolvedValue(snapshot({ ...pending, expires_at: "2026-10-29T12:03:00Z" }));
    await act(async () => { await vi.advanceTimersByTimeAsync(60_000); });
    if (renewed) {
      expect(host.textContent).toContain("Tool approval");
      expect(host.querySelector('time[datetime="2026-10-29T12:03:00Z"]')).not.toBeNull();
    } else expect(host.textContent).not.toContain("Tool approval");
    expect(host.textContent).toContain("Fictional preparation");
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
    vi.useRealTimers();
    vi.unstubAllGlobals();
  }
});
