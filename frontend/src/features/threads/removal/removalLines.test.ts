import { describe, expect, it } from "vitest";
import type { RunRemovalPreview } from "../../../api/threads/runRemovalApi";
import { removalLines } from "./removalLines";

const preview = (over: Partial<RunRemovalPreview>): RunRemovalPreview => ({
  digest: "fictional-digest",
  removable: true,
  runs: 1,
  batches: 0,
  results: 0,
  proposals: 0,
  kept: {},
  ...over,
});

// Johannes, 3 Nov 23:45: he removes a broken Run himself; the dialog shows what goes, counted by kind, and asks once.
describe("what the Remove dialog lists", () => {
  it("counts what goes by kind, the Run and its sub-Runs first, and leaves out a kind with none", () => {
    expect(removalLines(preview({ runs: 3, batches: 1, results: 14 })).goes).toEqual([
      { kind: "runs", count: 3 },
      { kind: "results", count: 14 },
    ]);
    expect(removalLines(preview({ runs: 1 })).goes).toEqual([{ kind: "runs", count: 1 }]);
  });

  it("counts the scrapped change sets the Run proposed among what goes", () => {
    expect(removalLines(preview({ runs: 1, proposals: 2 })).goes).toEqual([
      { kind: "runs", count: 1 },
      { kind: "proposals", count: 2 },
    ]);
  });

  it("names what keeps the Run, in one order, and nothing when nothing keeps it", () => {
    const kept = removalLines(preview({ removable: false, kept: { change_sets: 2, forks: 1, memories: 0 } })).keeps;
    expect(kept).toEqual([
      { kind: "forks", count: 1 },
      { kind: "change_sets", count: 2 },
    ]);
    expect(removalLines(preview({})).keeps).toEqual([]);
  });
});
