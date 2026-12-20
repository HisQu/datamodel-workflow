import { describe, expect, it } from "vitest";
import { batchPlanOf, NEW_BATCH } from "./batchForm";

const PER_RUN = { concurrency: null, human_steps: "queue", change_sets: { mode: "per_item" } };

// Spec: SB-21, V-1 and FR-WF-5: a batch started from the Run's preparation names one source scope of B's grammar.
describe("a batch from the Run's preparation", () => {
  it("runs on the chosen documents once each, the whole corpus or a metadata value", () => {
    expect(batchPlanOf(NEW_BATCH, ["1/1", "1/2", "1/1"])).toEqual({
      scope: { documents: ["1/1", "1/2"] },
      settings: PER_RUN,
    });
    expect(batchPlanOf({ ...NEW_BATCH, documents: "corpus" }, [])).toEqual({
      scope: { corpus: "bound" },
      settings: PER_RUN,
    });
    expect(batchPlanOf({ ...NEW_BATCH, documents: "metadata", field: "volume", value: " 3 " }, [])).toMatchObject({
      scope: { metadata: { volume: "3" } },
    });
  });

  it("runs once per unit of the chosen type inside those documents", () => {
    expect(batchPlanOf({ ...NEW_BATCH, documents: "corpus", unitType: "regest" }, [])).toMatchObject({
      scope: { segments: { type: "regest", within: { corpus: "bound" } } },
    });
  });

  it("groups Runs into change sets of the chosen size and limits how many run at once", () => {
    expect(batchPlanOf({ ...NEW_BATCH, concurrency: "4", grouping: "chunked", chunkSize: "5" }, ["1/1"])).toMatchObject(
      {
        settings: { concurrency: 4, change_sets: { mode: "chunked", items_per_change_set: 5 } },
      },
    );
  });

  it("says what is missing instead of guessing", () => {
    expect(batchPlanOf(NEW_BATCH, [])).toEqual({ problem: "noDocuments" });
    expect(batchPlanOf({ ...NEW_BATCH, documents: "metadata", field: "volume" }, [])).toEqual({
      problem: "noMetadata",
    });
    expect(batchPlanOf({ ...NEW_BATCH, concurrency: "0" }, ["1/1"])).toEqual({ problem: "settings" });
    expect(batchPlanOf({ ...NEW_BATCH, grouping: "chunked", chunkSize: "2.5" }, ["1/1"])).toEqual({
      problem: "settings",
    });
  });
});
