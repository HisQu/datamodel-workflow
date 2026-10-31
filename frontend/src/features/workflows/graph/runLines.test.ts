import type { TFunction } from "i18next";
import { describe, expect, it } from "vitest";
import type { GraphRun } from "../model/graphRun";
import { runCardLines } from "./runLines";

const t = ((key: string, values?: Record<string, unknown>) => (values === undefined ? key : `${key}${JSON.stringify(values)}`)) as TFunction;

// Spec: WD-4 (Johannes, 30 Oct 11:35, "showing the inputs/outputs of each step"); Sol design review findings 2 and 3.
describe("what a run graph card says of its attempt", () => {
  const run: GraphRun = new Map([
    ["write", { state: "done", attempt: { request_entry: 3, outputs: [{ name: "answer", kind: "text", entry: 4, text: "A fictional answer." }] }, group: null }],
    ["annotate", { state: "done", attempt: { request_entry: 5, outputs: [{ name: "result", kind: "annotations", entry: 6, count: 3 }] }, group: null }],
    ["propose", { state: "done", attempt: { request_entry: 7, outputs: [{ name: "result", kind: "change_set", entry: 8 }] }, group: null }],
    ["review", { state: "running", attempt: { request_entry: 9, outputs: [] }, group: null }],
    ["model", { state: "upcoming", attempt: null, group: { settled: 2, steps: 3 } }],
    ["prepare", { state: "done", attempt: null, group: { settled: 2, steps: 2 } }],
  ]);
  const lines = runCardLines(run, t);

  it("names how a text begins, how many a set holds, or else its kind", () => {
    expect(lines.get("write")).toBe("A fictional answer.");
    expect(lines.get("annotate")).toBe('threads.runGraph.count.annotations{"count":3}');
    expect(lines.get("propose")).toBe("threads.toolTurn.valueKinds.change_set");
  });

  it("says nothing for a step whose attempt made nothing yet", () => {
    expect(lines.has("review")).toBe(false);
  });

  it("says how far a group that stopped part way got, and nothing for one done", () => {
    expect(lines.get("model")).toBe('threads.runGraph.groupSettled{"settled":2,"steps":3}');
    expect(lines.has("prepare")).toBe(false);
  });
});
