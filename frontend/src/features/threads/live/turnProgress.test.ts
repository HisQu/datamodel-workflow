import { describe, expect, it } from "vitest";
import type { TurnProgressMessage, TurnSnapshotMessage } from "../../../api/threads/liveMessages";
import {
  applyTurnProgress,
  applyTurnSnapshot,
  NO_PROGRESS,
  retiredTurns,
  withTurnProgress,
  withTurnSnapshot,
} from "./turnProgress";

const TURN = "0192f0c6-2222-7000-8000-000000000001";

function workProgress(sequence: number, done: number, total: number): TurnProgressMessage {
  return {
    type: "turn_progress",
    thread_id: "0192f0c6-3333-7000-8000-000000000001",
    turn_id: TURN,
    progress_sequence: sequence,
    events: [{ kind: "work_progress", done, total }],
  };
}

describe("a tool's count of its work (F67)", () => {
  it("keeps the latest count, and an older update changes nothing", () => {
    const first = applyTurnProgress(null, workProgress(1, 3, 70));
    const later = applyTurnProgress(first, workProgress(2, 41, 70));
    expect(later.work).toEqual({ done: 41, total: 70 });
    expect(applyTurnProgress(later, workProgress(1, 3, 70)).work).toEqual({ done: 41, total: 70 });
  });

  it("comes with the snapshot a browser gets when it joins mid-run", () => {
    const snapshot: TurnSnapshotMessage = {
      type: "turn_snapshot",
      thread_id: "0192f0c6-3333-7000-8000-000000000001",
      turn_id: TURN,
      progress_sequence: 5,
      messages: [],
      tool_calls: [],
      work: { kind: "work_progress", done: 12, total: 70 },
    };
    expect(applyTurnSnapshot(null, snapshot)?.work).toEqual({ done: 12, total: 70 });
    // comes with the snapshot a browser gets when it joins during the download.
    {
      const snapshot: TurnSnapshotMessage = {
        type: "turn_snapshot",
        thread_id: "0192f0c6-3333-7000-8000-000000000001",
        turn_id: TURN,
        progress_sequence: 4,
        messages: [],
        tool_calls: [],
        model_download: { kind: "model_download", received_bytes: 512_000_000, finished: false },
      };
      expect(applyTurnSnapshot(null, snapshot)?.modelBytes).toBe(512_000_000);
    }
  });
});

describe("the embedding model a tool's run fetches before its work (V-4)", () => {
  const download = (sequence: number, receivedBytes: number, finished = false): TurnProgressMessage => ({
    type: "turn_progress",
    thread_id: "0192f0c6-3333-7000-8000-000000000001",
    turn_id: TURN,
    progress_sequence: sequence,
    events: [{ kind: "model_download", received_bytes: receivedBytes, finished }],
  });

  it("keeps the latest byte count while it downloads, and none once the download is over (Sol r1 S4)", () => {
    const fetching = applyTurnProgress(applyTurnProgress(null, download(1, 1_000)), download(2, 230_000_000));
    expect(fetching.modelBytes).toBe(230_000_000);
    expect(applyTurnProgress(fetching, download(3, 230_000_000, true)).modelBytes).toBeNull();
  });
});

// Spec: WD-4 L-2a, R3-2 (b); Sol design review r0, F6: an agent turn and the tool run it asked for report at once, and
// neither wipes the other; a view ends with its turn, by its result entry or by module C's state.
describe("the progress of several open turns", () => {
  const AGENT = "0192f0c6-2222-7000-8000-00000000000a";
  const thread = "0192f0c6-3333-7000-8000-000000000001";
  const said: TurnProgressMessage = {
    type: "turn_progress",
    thread_id: thread,
    turn_id: AGENT,
    progress_sequence: 1,
    events: [{ kind: "message_delta", message_index: 0, text: "Reading the entry" }],
  };
  const fetched: TurnSnapshotMessage = {
    type: "turn_snapshot",
    thread_id: thread,
    turn_id: TURN,
    progress_sequence: 2,
    messages: [],
    tool_calls: [],
    model_download: { kind: "model_download", received_bytes: 512_000_000, finished: false },
  };

  it("keeps each turn's view apart, whichever reports last", () => {
    const both = withTurnProgress(withTurnSnapshot(NO_PROGRESS, fetched), said);
    expect(both.get(AGENT)?.messages).toEqual(["Reading the entry"]);
    expect(both.get(TURN)?.modelBytes).toBe(512_000_000);
    const later = withTurnProgress(both, workProgress(3, 2, 5));
    expect(later.get(AGENT)?.messages).toEqual(["Reading the entry"]);
    expect(later.get(TURN)?.work).toEqual({ done: 2, total: 5 });
  });

  it("drops a turn's view once its result arrives, or once the state no longer names it open", () => {
    const both = withTurnProgress(withTurnSnapshot(NO_PROGRESS, fetched), said);
    expect([...retiredTurns(both, new Set([TURN])).keys()]).toEqual([AGENT]);
    expect([...retiredTurns(both, new Set(), new Set([TURN])).keys()]).toEqual([TURN]);
    expect(retiredTurns(both, new Set(), new Set([TURN, AGENT]))).toBe(both);
  });
});
