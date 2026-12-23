// @vitest-environment happy-dom
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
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
vi.mock("../entries/useApprovalPage", () => ({
  useApprovalTarget: vi.fn((connectorId: string | null) => (connectorId === "pc" ? { pc: "Desk PC" } : null)),
}));
vi.mock("../data/readMarks", () => ({ useReadUpTo: () => 4 }));

const PENDING = {
  request_id: "0192f0d0-6666-7000-8000-000000000060",
  input_digest: `sha256-jcs:${"64".repeat(32)}`,
  expires_at: "2026-10-29T14:12:00.000Z",
  tool: {
    tool_ref: "01a15806-d722-75c5-a78e-28c1322e487b@7099b7a0df9a8e294f77fe395cda63ef20cc8585",
    tool_name: "expand_entry",
    description: "Expands the abbreviations of a fictional entry.",
    runtime: "node",
    requires_python: null,
    dependencies: [],
    author: "Fictional author",
    reviewers: [],
    provenance_known: true,
    model_use: "none",
    model: null,
    limits: null,
    input_kinds: ["text_units"],
    workspace_files: [],
    reads_sources: false,
  },
};

// Spec: PK-11 / Q-61: the row names the listed tool and host PC without a Thread read,
// keeps the open turn's approval status, and drops expiry (including after focus).
it.each([true, false])(
  "renders listing approvals without reading the Thread (parent waits: %s)",
  async (parentWaits) => {
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
    vi.clearAllMocks();
    vi.useFakeTimers();
    await i18n.changeLanguage("en");
    const [summary] = decodeThreadSummaries([
      {
        thread_id: "thread",
        project_id: "project",
        title: "Fictional preparation",
        parent: null,
        state: "live",
        host: "person",
        attached_connector: "pc",
        last_entry_number: 4,
        last_entry_at: "2026-10-29T12:00:00Z",
        // Module C's projection (W-22): the parent's own wait, or its agent's tool run's.
        projection: {
          revision: 5,
          through_entry: 4,
          display_status: "approval",
          waited_on_status: "approval",
          waits: [
            {
              kind: "approval",
              turn_id: parentWaits ? "agent" : "run",
              request_entry: 3,
              step_key: null,
              approval: PENDING,
            },
          ],
        },
        can_settle: false,
        can_snooze: false,
        created_at: "2026-10-29T12:00:00Z",
        latest_turn_requested_at: null,
        latest_turn_finished_at: null,
        latest_person_written_at: null,
      },
    ]);
    if (summary === undefined) throw new Error("the listing must contain the Thread");
    const host = document.createElement("div");
    const root = createRoot(host);
    try {
      act(() => {
        root.render(
          withWorkspace(
            createElement(
              MemoryRouter,
              null,
              createElement(ThreadListRow, {
                summary,
                hostName: null,
                selected: false,
                place: "active",
                snoozedUntil: null,
                pinned: false,
                canSettle: true,
                shown: { clock: "started", at: "2026-10-01T09:00:00Z" },
                onPlace: () => undefined,
              }),
            ),
          ),
        );
      });
      expect(host.textContent).toContain("Tool approval · Run expand_entry on Desk PC");
      // T3 Code's labels (the orchestrator, 23:36): a pending approval is its own label, Approval.
      expect(host.textContent).toContain("Approval");
      expect(useApprovalTarget).toHaveBeenCalledWith("pc");
      expect(host.textContent).not.toContain("Expires");
      await act(async () => {
        window.dispatchEvent(new Event("focus"));
        await vi.advanceTimersByTimeAsync(60_000);
      });
      expect(readThread).not.toHaveBeenCalled();
      expect(host.textContent).toContain("Tool approval · Run expand_entry on Desk PC");
      act(() => {
        root.render(
          withWorkspace(
            createElement(
              MemoryRouter,
              null,
              createElement(ThreadListRow, {
                summary: { ...summary, projection: { ...summary.projection, display_status: "working", waits: [] } },
                hostName: null,
                selected: false,
                place: "active",
                snoozedUntil: null,
                pinned: false,
                canSettle: true,
                shown: { clock: "started", at: "2026-10-01T09:00:00Z" },
                onPlace: () => undefined,
              }),
            ),
          ),
        );
      });
      expect(host.textContent).not.toContain("Tool approval");
      expect(host.textContent).toContain("Fictional preparation");
    } finally {
      act(() => {
        root.unmount();
      });
      vi.useRealTimers();
      vi.unstubAllGlobals();
    }
  },
);
