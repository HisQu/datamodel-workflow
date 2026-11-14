import { describe, expect, it } from "vitest";
import type { Batch, BatchListing } from "../../api/threads/batchesApi";
import { batchesOfSeveralDocuments } from "./batchDocuments";

const listing = (batchId: string, unitCount: number): BatchListing => ({
  batchId, title: `Fictional ${batchId}`, workflow: "fictional-schema@1", state: "completed", pauseReason: null, unitCount,
  counts: {} as BatchListing["counts"], createdAt: "2026-11-13T09:00:00Z",
});
/** A batch's own record, as far as this reads it: its plan's units, each with the documents its vitae come from. */
const record = (...units: (readonly string[])[]) => ({ units: units.map((documents, index) => ({ unit: `u${String(index)}`, dependsOn: [], documents })) }) as unknown as Batch;

// Spec: #200, #209 6.1 (Johannes, 12 Nov): "single runs are no batch processes hence no stapelverarbeitung,
// stapel happens when more than one document is run and all autonomously at a time".
describe("the Documents page's batches", () => {
  const records: Record<string, Batch> = {
    "own-plan-step": record(["fictional-entry@v1"]),
    "one-scope-document": record(),
    "grouped-plan": record(["fictional-entry-a@v1", "fictional-entry-b@v1"]),
  };
  const read = (batchId: string) => Promise.resolve(records[batchId] as Batch);

  it("lists batches of several documents, never a Run of one", async () => {
    const listed = [listing("own-plan-step", 1), listing("one-scope-document", 1), listing("grouped-plan", 1), listing("corpus-sweep", 3)];
    const shown = await batchesOfSeveralDocuments(listed, read);
    expect(shown.map((batch) => batch.batchId)).toEqual(["grouped-plan", "corpus-sweep"]);
  });
});
