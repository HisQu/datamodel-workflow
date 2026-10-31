import { describe, expect, it } from "vitest";
import type { TurnProgressMessage, TurnSnapshotMessage } from "../../../api/threads/liveMessages";
import { applyTurnProgress, applyTurnSnapshot } from "./turnProgress";

const TURN = "0192f0c6-2222-7000-8000-000000000001";

function workProgress(sequence: number, done: number, total: number): TurnProgressMessage {
  return { type: "turn_progress", thread_id: "0192f0c6-3333-7000-8000-000000000001", turn_id: TURN, progress_sequence: sequence, events: [{ kind: "work_progress", done, total }] };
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
  });
});

describe("the embedding model a tool's run fetches before its work (V-4)", () => {
  const download = (sequence: number, receivedBytes: number): TurnProgressMessage => ({
    type: "turn_progress",
    thread_id: "0192f0c6-3333-7000-8000-000000000001",
    turn_id: TURN,
    progress_sequence: sequence,
    events: [{ kind: "model_download", received_bytes: receivedBytes }],
  });

  it("keeps the latest byte count beside the work, which starts after it", () => {
    const fetched = applyTurnProgress(applyTurnProgress(null, download(1, 1_000)), download(2, 230_000_000));
    expect(fetched.modelBytes).toBe(230_000_000);
    expect(fetched.work).toBeNull();
    expect(applyTurnProgress(fetched, workProgress(3, 1, 70))).toMatchObject({ modelBytes: 230_000_000, work: { done: 1, total: 70 } });
  });

  it("comes with the snapshot a browser gets when it joins during the download", () => {
    const snapshot: TurnSnapshotMessage = {
      type: "turn_snapshot",
      thread_id: "0192f0c6-3333-7000-8000-000000000001",
      turn_id: TURN,
      progress_sequence: 4,
      messages: [],
      tool_calls: [],
      model_download: { kind: "model_download", received_bytes: 512_000_000 },
    };
    expect(applyTurnSnapshot(null, snapshot)?.modelBytes).toBe(512_000_000);
  });
});
