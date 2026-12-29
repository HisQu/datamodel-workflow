import { describe, expect, it } from "vitest";
import { connectionStatus, latestUpdateRequest, mayRequestUpdate } from "./connectionState";
import type { SourceConnection } from "./sourceConnectionsApi";

const connection: SourceConnection = {
  connectionId: "connection",
  sourceId: "source",
  sourceName: "Fictional source",
  sourceRemote: null,
  corpusId: "corpus",
  branch: "main",
  host: "fictional-host",
  policy: "on_demand",
  upstream: "B",
  imported: "A",
  upstreamAt: null,
  importedAt: null,
  requests: [],
  state: "update_available",
};

describe("source connection state", () => {
  // Spec: seed-format: a sample at the current head still needs a full import.
  it("keeps a partial baseline available for a full update at the same commit", () => {
    expect(connectionStatus({ ...connection, upstream: "A", importedSelection: ["one"] }, null)).toBe(
      "update_available",
    );
    expect(
      connectionStatus({ ...connection, upstream: "A", policy: "automatic", importedSelection: ["one"] }, null),
    ).toBe("update_available");
  });
  it("shows a manual update only for an unrequested on-demand head", () => {
    expect(connectionStatus(connection, null)).toBe("update_available");
    expect(connectionStatus({ ...connection, policy: "automatic" }, null)).toBe("pending");
  });
  it("treats equal or absent upstream as up to date, even with old requests", () => {
    const requests = [{ newCommit: "B", state: "failed", thread: "thread" }] as const;
    expect(connectionStatus({ ...connection, upstream: "A", requests, state: "up_to_date" }, null)).toBe("up_to_date");
    expect(connectionStatus({ ...connection, upstream: null, requests, state: "up_to_date" }, null)).toBe("up_to_date");
  });
  it("does not use an older running request for a newer upstream", () => {
    const older = { ...connection, requests: [{ newCommit: "A", state: "started", thread: "old" }] } as const;
    expect(latestUpdateRequest(older)).toBeNull();
    expect(connectionStatus(older, { status: "ready", threadState: "saved", connectorOnline: false })).toBe(
      "update_available",
    );
    // keeps the current Thread link when historical requests precede it.
    {
      const current = { newCommit: "B", state: "started", thread: "current" } as const;
      expect(
        latestUpdateRequest({ ...connection, requests: [{ ...current, newCommit: "A", thread: "old" }, current] }),
      ).toBe(current);
    }
  });
  it.each([
    ["pending", "update_pending"],
    ["proposed", "update_running"],
    ["failed", "update_failed"],
  ] as const)("preserves %s instead of claiming the Thread is running", (state, served) => {
    expect(
      connectionStatus({ ...connection, state: served, requests: [{ newCommit: "B", state, thread: null }] }, null),
    ).toBe(state);
  });
  it("shows waiting only for an offline saved update Thread", () => {
    const running = {
      ...connection,
      state: "update_running",
      requests: [{ newCommit: "B", state: "started", thread: "thread" }],
    } as const;
    expect(connectionStatus(running, { status: "ready", threadState: "saved", connectorOnline: false })).toBe(
      "waiting_for_host",
    );
    expect(connectionStatus(running, { status: "ready", threadState: "saved", connectorOnline: true })).toBe("pending");
    expect(connectionStatus(running, { status: "working", threadState: "live", connectorOnline: true })).toBe(
      "running",
    );
    // Its connection, not its status, says whether an idle update Thread runs (Johannes, 4 Nov 09:28).
    expect(connectionStatus(running, { status: "done", threadState: "live", connectorOnline: true })).toBe("running");
    expect(connectionStatus(running, { status: "offline", threadState: "saved", connectorOnline: false })).toBe(
      "waiting_for_host",
    );
    expect(connectionStatus(running, { status: "closed", threadState: "closed", connectorOnline: false })).toBe(
      "failed",
    );
  });
  // Spec: a connection says what was recorded: a started update whose Run says no more, such as to someone who can't
  // open it, is started, not queued; one not started yet stays queued.
  it("says a started update is started where its Run can't be read", () => {
    const requests = [{ newCommit: "B", state: "started", thread: "thread" }] as const;
    expect(connectionStatus({ ...connection, state: "update_running", requests }, null)).toBe("started");
    const asked = [{ newCommit: "B", state: "pending", thread: null }] as const;
    expect(connectionStatus({ ...connection, state: "update_pending", requests: asked }, null)).toBe("pending");
  });
  // Spec: the card shows the update Thread's real state from the server, not "running" for any live Thread.
  it("shows a failed step and a waiting human step of a live update Thread as such", () => {
    const running = {
      ...connection,
      state: "update_running",
      requests: [{ newCommit: "B", state: "started", thread: "thread" }],
    } as const;
    expect(connectionStatus(running, { status: "failed", threadState: "live", connectorOnline: true })).toBe("failed");
    expect(connectionStatus(running, { status: "input", threadState: "live", connectorOnline: true })).toBe(
      "waiting_for_you",
    );
  });
  // Spec: removing an update's Run withdraws its request; the commit waits for "Update now", also on an automatic connection.
  it("offers a withdrawn commit for an update again instead of claiming it is queued", () => {
    const withdrawn = { ...connection, policy: "automatic", available: "B" } as const;
    expect(connectionStatus(withdrawn, null)).toBe("update_available");
    expect(mayRequestUpdate(withdrawn, "update_available")).toBe(true);
  });
  // Spec: a failed request can be asked for again; a Run whose step failed is rerun in the Run, not from here.
  it("lets a person ask a failed request again, but not a running update whose step failed", () => {
    const failed = {
      ...connection,
      state: "update_failed",
      requests: [{ newCommit: "B", state: "failed", thread: "thread", failure: "workflow_unavailable" }],
    } as const;
    expect(mayRequestUpdate(failed, connectionStatus(failed, null))).toBe(true);
    const running = {
      ...connection,
      state: "update_running",
      requests: [{ newCommit: "B", state: "started", thread: "thread" }],
    } as const;
    const status = connectionStatus(running, { status: "failed", threadState: "live", connectorOnline: true });
    expect(status).toBe("failed");
    expect(mayRequestUpdate(running, status)).toBe(false);
  });

  // Spec: the server's state says when the source's fetch speaks for the connection; a failed fetch can be asked again.
  it("shows the server's fetch states and offers a failed fetch again", () => {
    expect(connectionStatus({ ...connection, state: "fetching" }, null)).toBe("fetching");
    expect(mayRequestUpdate({ ...connection, state: "fetching" }, "fetching")).toBe(false);
    const failed = { ...connection, state: "fetch_failed", fetchFailure: "stalled" } as const;
    expect(connectionStatus(failed, null)).toBe("fetch_failed");
    expect(mayRequestUpdate(failed, "fetch_failed")).toBe(true);
  });
});
