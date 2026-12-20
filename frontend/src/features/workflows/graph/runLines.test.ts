import type { TFunction } from "i18next";
import { describe, expect, it } from "vitest";
import type { GraphRun } from "../model/graphRun";
import { runCardLines, type RunWaits } from "./runLines";

const t = ((key: string, values?: Record<string, unknown>) =>
  values === undefined ? key : `${key}${JSON.stringify(values)}`) as TFunction;
const WAITS: RunWaits = {
  slot: "Waiting for a free slot on the host's PC",
  approval: "Waiting for its tool's approval",
  offline: "Waiting for the host's PC to reconnect",
  input: "Waits for your answer.",
};

// Spec: U-3 and PK-2 taste T5, WD-4 taste r1 T1-1: a waiting step's card says what it waits for, in the Run's own
// words, in place of what it made earlier; never Running. L-2a walk: the host offline too (T1-2).
describe("what a waiting step's card says", () => {
  const made = {
    request_entry: 3,
    outputs: [{ name: "answer", kind: "text" as const, entry: 4, text: "An earlier answer." }],
  };

  it("names the wait C shows: a free slot, its tool's approval, the host's PC, or whom a person step waits for", () => {
    const run: GraphRun = new Map([
      ["annotate", { state: "slot", attempt: made, group: null }],
      ["expand", { state: "approval", attempt: made, group: null }],
      ["check", { state: "offline", attempt: made, group: null }],
      ["confirm", { state: "input", attempt: made, group: null }],
    ]);
    const lines = runCardLines(run, WAITS, t);
    expect(lines.get("annotate")).toBe(WAITS.slot);
    expect(lines.get("expand")).toBe(WAITS.approval);
    expect(lines.get("check")).toBe(WAITS.offline);
    expect(lines.get("confirm")).toBe(WAITS.input);
  });

  it("keeps the step's output once nothing waits", () => {
    const lines = runCardLines(
      new Map([["confirm", { state: "input", attempt: made, group: null }]]),
      { ...WAITS, input: null },
      t,
    );
    expect(lines.get("confirm")).toBe("An earlier answer.");
  });
});

// Spec: WD-4 (Johannes, 30 Oct 11:35, "showing the inputs/outputs of each step"); Sol design review findings 2 and 3.
describe("what a run graph card says of its attempt", () => {
  const run: GraphRun = new Map([
    [
      "write",
      {
        state: "done",
        attempt: {
          request_entry: 3,
          outputs: [{ name: "answer", kind: "text", entry: 4, text: "A fictional answer." }],
        },
        group: null,
      },
    ],
    [
      "annotate",
      {
        state: "done",
        attempt: { request_entry: 5, outputs: [{ name: "result", kind: "annotations", entry: 6, count: 3 }] },
        group: null,
      },
    ],
    [
      "propose",
      {
        state: "done",
        attempt: { request_entry: 7, outputs: [{ name: "result", kind: "change_set", entry: 8 }] },
        group: null,
      },
    ],
    ["review", { state: "running", attempt: { request_entry: 9, outputs: [] }, group: null }],
    ["model", { state: "upcoming", attempt: null, group: { settled: 2, steps: 3 } }],
    ["prepare", { state: "done", attempt: null, group: { settled: 2, steps: 2 } }],
  ]);
  const lines = runCardLines(run, WAITS, t);

  it("names how a text begins, how many a set holds, or else its kind", () => {
    expect(lines.get("write")).toBe("A fictional answer.");
    expect(lines.get("annotate")).toBe('threads.runGraph.count.annotations{"count":3}');
    expect(lines.get("propose")).toBe("threads.toolTurn.valueKinds.change_set");
    // says nothing for a step whose attempt made nothing yet.
    expect(lines.has("review")).toBe(false);
  });

  it("says how far a group that stopped part way got, and nothing for one done", () => {
    expect(lines.get("model")).toBe('threads.runGraph.groupSettled{"settled":2,"steps":3}');
    expect(lines.has("prepare")).toBe(false);
  });
});
