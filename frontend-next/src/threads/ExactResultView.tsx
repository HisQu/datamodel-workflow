import { internalLinkProps } from "../ui/internalLink";
import type { InternalLinkEvent } from "../ui/internalLink";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, requireData } from "../api/client";
import type { ArtifactRef, OntologyPin, Reference } from "./threadTypes";
import { exactCheckpoint, sameResultReference } from "./exactResult";
import ResultView from "./ResultView";
import { RecordedResults } from "./RecordedResults";
import ReferenceChip from "./ReferenceChip";
import AppButton from "../ui/AppButton";

export default function ExactResultView({ reference, accountId, onOpenReference, onOpenPipeline, onOpenOntology, onReuseResult }: {
  reference: ArtifactRef; accountId: string; onOpenReference: (reference: Reference, event?: InternalLinkEvent) => void; onOpenPipeline: (threadId: string, runId?: string, event?: InternalLinkEvent) => void;
  onOpenOntology?: (pin: OntologyPin, event?: InternalLinkEvent) => void;
  onReuseResult?: (reference: ArtifactRef) => void;
}) {
  const [showHistory, setShowHistory] = useState(false);
  const result = useQuery({
    queryKey: ["thread-result", accountId, reference],
    queryFn: async ({ signal }) => {
      const result = requireData(await api.POST("/api/results/read", { body: { reference }, signal }));
      if (!sameResultReference(result.reference, reference)) throw new Error("The returned result differs from the selected exact reference.");
      return result;
    },
  });
  const history = useQuery({
    queryKey: ["thread-result-history", accountId, reference], enabled: showHistory && Boolean(reference.origin),
    queryFn: async ({ signal }) => {
      const recording = requireData(await api.POST("/api/results/history", { body: reference, signal }));
      return { recording, checkpoint: exactCheckpoint(recording, reference) };
    },
  });
  return <section className="thread-chat" aria-label="Exact recorded result">
    <h2>Recorded result</h2><ReferenceChip reference={reference} onOpen={onOpenReference} />
    {reference.origin && <AppButton {...internalLinkProps(onOpenPipeline, reference.origin!.thread_id, reference.origin!.attempt_id)}>Open recorded pipeline</AppButton>}
    {result.isPending && <p>Loading exact result…</p>}
    {result.error && <p role="alert">{result.error.message}</p>}
    {result.data && <ResultView result={result.data} onOpenReference={onOpenReference} onOpenOntology={onOpenOntology} />}
    {result.data && onReuseResult && <AppButton onClick={() => onReuseResult(result.data.reference)}>Use as pipeline input</AppButton>}
    {reference.origin && <details onToggle={event => setShowHistory(event.currentTarget.open)}><summary>Recorded producer history</summary>
      {showHistory && history.isPending && <p>Loading exact producer history…</p>}
      {history.error && <p role="alert">{history.error.message}</p>}
      {history.data && <>
        {history.data.recording.prepared.documents.map(source => <ReferenceChip key={source.source_id} reference={source.document} onOpen={onOpenReference} />)}
        <RecordedResults recording={history.data.recording} ordinal={history.data.checkpoint.ordinal} onOpenReference={onOpenReference} onOpenOntology={onOpenOntology} />
      </>}
    </details>}
  </section>;
}
