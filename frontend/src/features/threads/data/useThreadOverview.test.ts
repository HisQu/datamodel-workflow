import { describe, expect, it } from "vitest";
import type {
  ThreadBindings,
  ThreadFacts,
  ThreadSettings,
  ThreadStateMessage,
} from "../../../api/threads/liveMessages";
import { withFacts, type ThreadIdentity } from "../../../api/threads/threadDecoders";
import { currentOverview } from "./useThreadOverview";

const IDENTITY: ThreadIdentity = {
  threadId: "0192f0c6-0000-7000-8000-00000000000a",
  projectId: "project-1",
  parent: null,
  firstOwnNumber: 1,
  importedExample: null,
};

function facts(
  revision: number,
  through: number,
  state: ThreadFacts["state"],
  status: ThreadFacts["projection"]["display_status"],
): ThreadFacts {
  return {
    state,
    host: "host-1",
    attached_connector: state === "live" ? "connector-1" : null,
    connector_online: state === "live",
    route_unavailable_because: null,
    title: "Sonstwo, first pass",
    settings: {} as ThreadSettings,
    bindings: {} as ThreadBindings,
    serves_participants: false,
    needs: { connector: true, llm: true },
    projection: { revision, through_entry: through, display_status: status, waited_on_status: status },
    detail: {},
  };
}

function liveState(stated: ThreadFacts): ThreadStateMessage {
  return { type: "thread_state", thread_id: IDENTITY.threadId, facts: stated, viewer: { actions: [] } };
}

describe("the Thread's current facts (W-22)", () => {
  it("keeps a newer overview over an older live state the socket still holds (X16)", () => {
    const overview = withFacts(IDENTITY, facts(20, 20, "saved", "done"), { actions: [] });
    const current = currentOverview(overview, liveState(facts(10, 10, "live", "working")));
    expect([current.state, current.projection.display_status, current.lastEntryNumber]).toEqual(["saved", "done", 20]);
  });

  it("takes the live state once it is as new or newer, also for a change with no entry (X15)", () => {
    const overview = withFacts(IDENTITY, facts(20, 20, "live", "working"), { actions: [] });
    const approval = currentOverview(overview, liveState(facts(21, 20, "live", "approval")));
    expect([approval.projection.display_status, approval.lastEntryNumber]).toEqual(["approval", 20]);
    expect(currentOverview(overview, liveState(facts(20, 20, "live", "input"))).projection.display_status).toBe(
      "input",
    );
  });
});
