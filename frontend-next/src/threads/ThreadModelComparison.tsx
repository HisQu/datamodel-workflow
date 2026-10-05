import type { InternalLinkEvent } from "../ui/internalLink";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import ModelReview from "../ontology/ModelReview";
import ReferenceChip from "./ReferenceChip";
import { currentAcceptedModels, recordedModelDrafts } from "./threadModelComparisonEvidence";
import type { ArtifactRef, DocumentRef, OntologyPin, RecordedRun, Reference, Thread } from "./threadTypes";

/** Review a recorded draft against an explicitly chosen current accepted result. */
export default function ThreadModelComparison({ thread, recording, accountId, onOpenReference, onOpenOntology }: {
  thread: Thread; recording: RecordedRun; accountId: string; onOpenReference: (reference: Reference, event?: InternalLinkEvent) => void;
  onOpenOntology?: (pin: OntologyPin, event?: InternalLinkEvent) => void;
}) {
  const [open, setOpen] = useState(false);
  const [selection, setSelection] = useState("");
  const models = recordedModelDrafts(thread, recording);
  const model = models.find(model => JSON.stringify(model.reference) === selection);
  if (!models.length || recording.prepared.run_id !== thread.prepared?.run_id) return null;
  const documents = recording.prepared.documents.map(source => source.document);
  return <details className="app-card p-4" aria-label="Compare with accepted model" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>Compare with a current accepted model</summary>
    {open && <div className="space-y-3">
      <label>Recorded model to compare<select className="app-input" value={model ? selection : ""} onChange={event => setSelection(event.target.value)}>
        <option value="">Select an exact recorded model</option>{models.map(model => <option key={JSON.stringify(model.reference)} value={JSON.stringify(model.reference)}>
          {typeof model.payload.summary === "string" ? model.payload.summary : model.reference.producer_id} · {model.reference.origin?.draft_revision ?? model.reference.sha256}
        </option>)}
      </select></label>
      {model && <ComparisonSelection key={JSON.stringify([accountId, thread.project_id, thread.branch, model.reference])}
        accountId={accountId} branch={thread.branch} documents={documents} model={model.reference} onOpenReference={onOpenReference} onOpenOntology={onOpenOntology} />}
    </div>}
  </details>;
}

function ComparisonSelection({ accountId, branch, documents, model, onOpenReference, onOpenOntology }: {
  accountId: string; branch: string; documents: DocumentRef[]; model: ArtifactRef; onOpenReference: (reference: Reference, event?: InternalLinkEvent) => void;
  onOpenOntology?: (pin: OntologyPin, event?: InternalLinkEvent) => void;
}) {
  const [selected, setSelected] = useState("");
  const current = useQuery({ queryKey: ["current-accepted-model-comparisons", accountId, branch, documents, model],
    queryFn: ({ signal }) => currentAcceptedModels(documents, branch, accountId, signal) });
  const comparison = current.data?.find(item => JSON.stringify(item.result.reference) === selected);
  return <>
    {current.isPending && <p>Loading current accepted models…</p>}
    {current.error && <p role="alert">{current.error.message}</p>}
    {current.data?.length === 0 && <p>No current accepted model is available for these documents on this branch.</p>}
    {Boolean(current.data?.length) && <label>Current accepted model<select className="app-input" value={comparison ? selected : ""} onChange={event => setSelected(event.target.value)}>
      <option value="">Choose the exact accepted comparison</option>{current.data?.map(item => <option key={JSON.stringify(item.result.reference)} value={JSON.stringify(item.result.reference)}>
        {typeof item.result.payload.summary === "string" ? item.result.payload.summary : item.result.reference.producer_id} · accepted revision {item.accepted_revision} · {item.documents.map(document => `${document.document_id} (${document.revision})`).join(", ")}
      </option>)}
    </select></label>}
    {comparison && <><ReferenceChip reference={comparison.result.reference} onOpen={onOpenReference} />
      <p>Acceptance operation: {comparison.receipt.operation_id} · {comparison.receipt.actor_id}</p>
      <ModelReview reference={model} accountId={accountId} comparison={comparison.result.reference} onOpenOntology={onOpenOntology} />
    </>}
  </>;
}
