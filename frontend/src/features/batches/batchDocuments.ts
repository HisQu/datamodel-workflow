import type { BatchListing } from "../../api/threads/batchesApi";

/**
 * The batches of several documents, of those listed (Johannes, 12 Nov: "single runs are no batch processes hence no
 * stapelverarbeitung, stapel happens when more than one document is run and all autonomously at a time"). A unit is a
 * document or segment of a scope, or a plan's group of vitae, each its source document's version: a batch of one
 * unit is one document unless its plan's unit groups several, which the listing's document count says. So a Run's own
 * plan step on one document, which the batch runner runs as a batch of one unit, is not listed: that Run shows it.
 */
export function batchesOfSeveralDocuments(listed: readonly BatchListing[]): BatchListing[] {
  return listed.filter((batch) => batch.unitCount > 1 || (batch.documentCount ?? 0) > 1);
}
