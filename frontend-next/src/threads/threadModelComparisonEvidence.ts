import type { components } from "../api/schema.generated";
import { api, requireData } from "../api/client";
import { sameResultReference } from "./exactResult";
import { artifactReference } from "./threadPublicationEvidence";
import type { DocumentRef, RecordedRun, StepResult, Thread } from "./threadTypes";

type AcceptedModel = components["schemas"]["AcceptedDocumentResult"];

function sameDocumentIdentity(left: DocumentRef, right: DocumentRef) {
  return left.project_id === right.project_id && left.corpus_id === right.corpus_id && left.document_id === right.document_id;
}

/** Current accepted slots are discovered by the neutral document resource; never inferred from a draft or a thread status. */
export async function currentAcceptedModels(documents: DocumentRef[], branch: string, accountId: string, signal: AbortSignal): Promise<AcceptedModel[]> {
  const groups = await Promise.all(documents.map(async requested => {
    const view = requireData(await api.GET("/api/corpus/documents", { params: { query: {
      corpus_id: requested.corpus_id, document_id: requested.document_id, branch,
    } }, signal }));
    const current = view.source.revision.document;
    if (!sameDocumentIdentity(current, requested)) throw new Error("The accepted comparison source differs from the requested document.");
    const items: AcceptedModel[] = [];
    const cursors = new Set<string>();
    let after: string | undefined;
    do {
      const page = requireData(await api.GET("/api/corpus/documents/{document_key}/results", { params: {
        path: { document_key: view.source.document_key }, query: { type: "model", branch, limit: 25, after },
      }, signal }));
      if (page.document_key !== view.source.document_key || !sameDocumentIdentity(page.selected, current)
        || page.selected.revision !== current.revision || page.selected.text_sha256 !== current.text_sha256)
        throw new Error("The accepted comparison page differs from its selected source revision.");
      for (const item of page.items) {
        if (!item.current_acceptance || item.result_type !== "model" || item.result.reference.kind !== "model") continue;
        if (item.branch !== branch || item.receipt.actor_id !== accountId || !item.result.report.valid
          || !artifactReference(item.result.reference) || !sameResultReference(item.receipt.target, item.result.reference)
          || !item.documents.some(document => sameDocumentIdentity(document, requested)))
          throw new Error("The accepted comparison differs from its exact acceptance receipt.");
        items.push(item);
      }
      after = page.next_after ?? undefined;
      if (after && cursors.has(after)) throw new Error("The accepted comparison cursor repeated.");
      if (after) cursors.add(after);
    } while (after);
    return items;
  }));
  return groups.flat().filter((item, index, items) => items.findIndex(candidate => sameResultReference(candidate.result.reference, item.result.reference)) === index);
}

/** Invalid drafts remain reviewable; publication uses the stricter acceptedModels selector. */
export function recordedModelDrafts(thread: Thread, recording: RecordedRun): StepResult[] {
  return recording.checkpoints.flatMap(checkpoint => checkpoint.result?.reference.kind === "model"
    && artifactReference(checkpoint.result.reference) && checkpoint.run_id === recording.prepared.run_id
    && checkpoint.result.reference.origin?.attempt_id === checkpoint.run_id && checkpoint.result.reference.origin.thread_id === thread.thread_id
    && checkpoint.result.reference.origin.stage_id === checkpoint.step_id ? [checkpoint.result] : []);
}

