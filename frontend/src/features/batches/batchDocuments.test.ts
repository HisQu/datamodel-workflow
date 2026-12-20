import { describe, expect, it } from "vitest";
import type { BatchListing } from "../../api/threads/batchesApi";
import { batchesOfSeveralDocuments } from "./batchDocuments";

/** A listed batch: its units, and the documents its plan takes (`null` for a scope batch). */
const listing = (batchId: string, unitCount: number, documentCount: number | null): BatchListing => ({
  batchId,
  title: `Fictional ${batchId}`,
  workflow: "fictional-schema@1",
  state: "completed",
  pauseReason: null,
  unitCount,
  documentCount,
  counts: {} as BatchListing["counts"],
  createdAt: "2026-11-13T09:00:00Z",
});

// Spec: #200, #209 6.1 (Johannes, 12 Nov): "single runs are no batch processes hence no stapelverarbeitung,
// stapel happens when more than one document is run and all autonomously at a time".
describe("the Documents page's batches", () => {
  it("lists batches of several documents, never a Run of one", () => {
    const listed = [
      listing("own-plan-step", 1, 1),
      listing("one-scope-document", 1, null),
      listing("grouped-plan", 1, 2),
      listing("corpus-sweep", 3, null),
    ];
    expect(batchesOfSeveralDocuments(listed).map((batch) => batch.batchId)).toEqual(["grouped-plan", "corpus-sweep"]);
  });
});
