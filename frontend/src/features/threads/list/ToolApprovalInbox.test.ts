// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import { readThread } from "../../../api/threads/threadsApi";
import { decodeThreadSummaries } from "../../../api/threads/threadDecoders";
import i18n from "../../../i18n";
import { useApprovalTarget } from "../entries/useApprovalPage";
import ThreadListRow from "./ThreadListRow";

vi.mock("../../../api/threads/threadsApi", () => ({ readThread: vi.fn() }));
vi.mock("../entries/useApprovalPage", () => ({ useApprovalTarget: vi.fn((connectorId: string | null) => connectorId === "pc" ? { pc: "Desk PC" } : null) }));
vi.mock("../data/readMarks", () => ({ useReadUpTo: () => 4 }));

// Spec: PK-11 / Q-61: the row names the listed tool and host PC without a Thread read,
// keeps the open turn's approval status, and drops expiry (including after focus).
it.each([true, false])("renders listing approvals without reading the Thread (parent waits: %s)", async (parentWaits) => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.clearAllMocks();
  vi.useFakeTimers();
  await i18n.changeLanguage("en");
  const [summary] = decodeThreadSummaries([{
    thread_id: "thread", project_id: "project", title: "Fictional preparation", parent: null, state: "live", host: "person", attached_connector: "pc", last_entry_number: 4,
    last_entry_at: "2026-10-29T12:00:00Z", open_turn: { turn_id: "agent", state: "running", awaiting_approval: parentWaits, waiting_for_slot_since: null }, open_human_step_entry: null,
    awaiting_approvals: [{ tool_name: "Expand the entry", request_id: "request" }],
    last_turn_failed: false, workflow_step_failed: false, can_settle_or_snooze: false, created_at: "2026-10-29T12:00:00Z",
    latest_turn_requested_at: null, latest_turn_finished_at: null, latest_person_written_at: null,
  }]);
  if (summary === undefined) throw new Error("the listing must contain the Thread");
  const host = document.createElement("div");
  const root = createRoot(host);
  try {
    act(() => {
      root.render(createElement(MemoryRouter, null, createElement(ThreadListRow, { summary, hostName: null, selected: false, place: "active", snoozedUntil: null, pinned: false, onPlace: () => undefined })));
    });
    expect(host.textContent).toContain("Tool approval · Run Expand the entry on Desk PC");
    expect(host.textContent).toContain("Pending approval");
    expect(useApprovalTarget).toHaveBeenCalledWith("pc");
    expect(host.textContent).not.toContain("Expires");
    await act(async () => {
      window.dispatchEvent(new Event("focus"));
      await vi.advanceTimersByTimeAsync(60_000);
    });
    expect(readThread).not.toHaveBeenCalled();
    expect(host.textContent).toContain("Tool approval · Run Expand the entry on Desk PC");
    act(() => {
      root.render(createElement(MemoryRouter, null, createElement(ThreadListRow, { summary: { ...summary, awaitingApprovals: [] }, hostName: null, selected: false, place: "active", snoozedUntil: null, pinned: false, onPlace: () => undefined })));
    });
    expect(host.textContent).not.toContain("Tool approval");
    expect(host.textContent).toContain("Fictional preparation");
  } finally {
    act(() => { root.unmount(); });
    vi.useRealTimers();
    vi.unstubAllGlobals();
  }
});
